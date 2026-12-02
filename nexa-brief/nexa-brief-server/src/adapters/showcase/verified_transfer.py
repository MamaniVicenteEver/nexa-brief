"""Verified, recoverable promotion between bind mounts on one filesystem."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from pathlib import Path

from src.adapters.showcase.filesystem import _write
from src.adapters.showcase.owner_access import retain_source_owner
from src.core.design_production import ProductionConflict

_MARKER = '.nexa-promotion-transfer.json'
_TRANSACTION = re.compile(r'^[0-9a-f]{32}$')


def _paths(source: Path, target: Path, transaction: str):
    if not _TRANSACTION.fullmatch(transaction):
        raise ProductionConflict('Identidad de traslado inválida')
    return (target.parent / ('.nexa-stage-' + transaction),
            source.parent / ('.nexa-hold-' + transaction),
            source.parent / ('.nexa-hold-' + transaction + '.json'))


def _owns(marker: Path, transaction: str) -> bool:
    if marker.is_symlink() or not marker.is_file():
        return False
    try:
        return json.loads(marker.read_text()).get('id') == transaction
    except (OSError, ValueError, AttributeError):
        return False


def _tree_digest(root: Path, *, staged: bool = False) -> str:
    """Hash every file and directory without following links or reading whole media into RAM."""
    digest = hashlib.sha256()
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root).as_posix()
        if staged and rel == _MARKER:
            continue
        info = path.lstat()
        digest.update(rel.encode('utf-8') + b'\0')
        if stat.S_ISDIR(info.st_mode):
            digest.update(b'D\0')
        elif stat.S_ISREG(info.st_mode):
            digest.update(b'F\0' + str(info.st_size).encode() + b'\0')
            with path.open('rb') as stream:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
        else:
            raise ProductionConflict(f'Archivo no admitido en el traslado: {rel}')
    return digest.hexdigest()


def _retain_service_access(source: Path, target: Path) -> None:
    # copy2 preserves mode bits but not the owner. Once the service owns the
    # new inode, reproduce its former effective rights as owner permissions.
    rights = sum(bit for flag, bit in ((os.R_OK, 4), (os.W_OK, 2), (os.X_OK, 1))
                 if os.access(source, flag))
    mode = stat.S_IMODE(target.stat().st_mode)
    if (mode >> 6) & 7 != rights:
        os.chmod(target, (mode & ~0o700) | (rights << 6))


def prepare_copy(source: Path, target: Path, transaction: str) -> str:
    """Stage and verify a copy, then hold the original with a same-mount rename."""
    stage, hold, owner = _paths(source, target, transaction)
    if any(path.exists() or path.is_symlink() for path in (stage, hold, owner, target)):
        raise ProductionConflict('Ya existe una ruta del traslado; no se sobrescribe')
    if (source / _MARKER).exists() or (source / _MARKER).is_symlink():
        raise ProductionConflict('El proyecto contiene un marcador reservado')
    # The original can only be removed after the copy is committed. Check
    # every directory now so cleanup cannot predictably fail halfway through.
    for directory in (source, *(p for p in source.rglob('*') if p.is_dir() and not p.is_symlink())):
        if not os.access(directory, os.R_OK | os.W_OK | os.X_OK):
            raise ProductionConflict(f'La aplicación no puede limpiar el directorio original: {directory.relative_to(source)}')
    stage.mkdir(mode=0o700)
    _write(stage / _MARKER, {'id': transaction})
    hardlinks: dict[tuple[int, int], str] = {}

    def copy_file(src, dst):
        info = os.lstat(src)
        if not stat.S_ISREG(info.st_mode):
            raise ProductionConflict('No se copian enlaces ni archivos especiales')
        key = (info.st_dev, info.st_ino)
        if info.st_nlink > 1 and key in hardlinks:
            os.link(hardlinks[key], dst)
        else:
            shutil.copy2(src, dst, follow_symlinks=False)
            _retain_service_access(Path(src), Path(dst))
            retain_source_owner(Path(src), Path(dst))
            hardlinks[key] = dst
            with open(dst, 'rb') as stream:
                os.fsync(stream.fileno())
        return dst

    def reject_links(directory, names):
        for name in names:
            if (Path(directory) / name).is_symlink():
                raise ProductionConflict('No se copian enlaces simbólicos')
        return []

    shutil.copytree(source, stage, dirs_exist_ok=True, copy_function=copy_file,
                    ignore=reject_links)
    # copytree applies directory metadata after copying its children. Restore
    # each original owner's access only after that step has finished.
    directories = [source, *(p for p in source.rglob('*') if p.is_dir())]
    for original in reversed(directories):
        copied = stage / original.relative_to(source)
        _retain_service_access(original, copied)
        retain_source_owner(original, copied)
        fd = os.open(copied, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    before = _tree_digest(source)
    if _tree_digest(stage, staged=True) != before:
        raise ProductionConflict('La copia no coincide con el proyecto original')
    _write(owner, {'id': transaction})
    os.rename(source, hold)
    if _tree_digest(hold) != before:
        raise ProductionConflict('El proyecto cambió durante la copia; vuelve a verificar')
    if target.exists() or target.is_symlink():
        raise ProductionConflict('El destino ya existe; no se sobrescribe')
    os.rename(stage, target)
    return before


def rollback_copy(source: Path, target: Path, transaction: str) -> None:
    """Restore the original before removing any copy created by this transfer."""
    stage, hold, owner = _paths(source, target, transaction)
    if hold.exists() or hold.is_symlink():
        if hold.is_symlink() or not _owns(owner, transaction) or source.exists() or source.is_symlink():
            raise ProductionConflict('No se puede restaurar el origen automáticamente')
        os.rename(hold, source)
    if not source.is_dir() or source.is_symlink():
        raise ProductionConflict('No se encontró el origen para recuperar el traslado')
    for path in (target, stage):
        if path.exists() and not path.is_symlink() and _owns(path / _MARKER, transaction):
            shutil.rmtree(path)
    if _owns(owner, transaction):
        owner.unlink()


def verify_held_copy(source: Path, target: Path, transaction: str, expected: str) -> None:
    _, hold, owner = _paths(source, target, transaction)
    if (source.exists() or source.is_symlink() or hold.is_symlink() or not hold.is_dir()
            or not _owns(owner, transaction) or not _owns(target / _MARKER, transaction)):
        raise ProductionConflict('No se puede verificar el original retenido')
    if _tree_digest(hold) != expected:
        raise ProductionConflict('El original cambió durante el traslado; se conservará')


def sync_tree(root: Path) -> None:
    """Persist the final registered copy before the retained original is removed."""
    directories = [root]
    for path in root.rglob('*'):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            directories.append(path)
        elif stat.S_ISREG(info.st_mode):
            fd = os.open(path, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        else:
            raise ProductionConflict('El destino contiene un archivo no admitido')
    for directory in reversed(directories):
        fd = os.open(directory, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def finish_copy(source: Path, target: Path, transaction: str) -> None:
    """Finish only a committed transfer; safe to retry after partial cleanup."""
    _, hold, owner = _paths(source, target, transaction)
    if (source.exists() or source.is_symlink() or target.is_symlink()
            or not _owns(target / 'work/production/transaction.json', transaction)):
        raise ProductionConflict('No se puede confirmar el destino para terminar el traslado')
    if hold.exists() or hold.is_symlink():
        if (hold.is_symlink() or not _owns(owner, transaction)
                or not _owns(target / _MARKER, transaction)):
            raise ProductionConflict('No se puede identificar el original retenido')
        if not shutil.rmtree.avoids_symlink_attacks:
            raise ProductionConflict('La limpieza segura no está disponible')
        shutil.rmtree(hold)
    if _owns(owner, transaction):
        owner.unlink()
    marker = target / _MARKER
    if marker.exists() or marker.is_symlink():
        if not _owns(marker, transaction):
            raise ProductionConflict('El marcador de traslado no coincide')
        marker.unlink()

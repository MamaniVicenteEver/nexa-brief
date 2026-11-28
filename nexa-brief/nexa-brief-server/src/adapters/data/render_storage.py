"""Atomic transfer of completed render files to their configured store."""
from __future__ import annotations

import os
import stat
import shutil
import tempfile
from pathlib import Path


def move_completed_render(source: Path, destination: Path) -> Path:
    """Move a finished video atomically without replacing an existing master."""
    source = Path(source)
    destination = Path(destination)
    if source.is_symlink() or not source.is_file() or not stat.S_ISREG(source.stat().st_mode):
        raise ValueError("El render temporal no es un archivo regular")
    if destination.is_symlink() or destination.exists():
        raise FileExistsError("El destino del render ya existe")
    destination.parent.mkdir(parents=True, exist_ok=True)

    def sync_dir(path: Path) -> None:
        directory_fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    if source.stat().st_dev == destination.parent.stat().st_dev:
        # A hard link is atomic and fails if another worker created the target.
        os.link(source, destination, follow_symlinks=False)
        sync_dir(destination.parent)
        source.unlink()
        sync_dir(source.parent)
        return destination

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".partial", dir=destination.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "wb") as target_stream:
            with source.open("rb") as source_stream:
                shutil.copyfileobj(source_stream, target_stream, length=8 * 1024 * 1024)
            target_stream.flush()
            os.fsync(target_stream.fileno())
        shutil.copystat(source, temporary, follow_symlinks=False)
        if temporary.stat().st_size != source.stat().st_size:
            raise OSError("El tamaño del video copiado no coincide con el original")
        os.link(temporary, destination, follow_symlinks=False)
        sync_dir(destination.parent)
        temporary.unlink()
        source.unlink()
        sync_dir(source.parent)
        return destination
    finally:
        temporary.unlink(missing_ok=True)

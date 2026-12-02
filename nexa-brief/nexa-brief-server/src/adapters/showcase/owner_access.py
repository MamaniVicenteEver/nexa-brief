"""Keep the original owner's effective access when a container creates a copy."""
from __future__ import annotations

import ctypes
import os
import stat
from functools import lru_cache
from pathlib import Path

ACL_ACCESS = 0x8000
ACL_DEFAULT = 0x4000
NUMERIC_IDS = 0x08


@lru_cache(maxsize=1)
def _library():
    lib = ctypes.CDLL('libacl.so.1', use_errno=True)
    lib.acl_get_file.argtypes = [ctypes.c_char_p, ctypes.c_int]
    lib.acl_get_file.restype = ctypes.c_void_p
    lib.acl_to_any_text.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char, ctypes.c_int]
    lib.acl_to_any_text.restype = ctypes.c_void_p
    lib.acl_from_text.argtypes = [ctypes.c_char_p]
    lib.acl_from_text.restype = ctypes.c_void_p
    lib.acl_valid.argtypes = [ctypes.c_void_p]
    lib.acl_set_file.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p]
    lib.acl_free.argtypes = [ctypes.c_void_p]
    return lib


def _error(action, path):
    number = ctypes.get_errno()
    raise OSError(number, f'{action}: {path}')


def _read(path: Path, kind: int) -> str:
    lib = _library()
    acl = lib.acl_get_file(os.fsencode(path), kind)
    if not acl:
        _error('No se pudieron leer los permisos', path)
    try:
        value = lib.acl_to_any_text(acl, None, b'\n', NUMERIC_IDS)
        if not value:
            _error('No se pudieron interpretar los permisos', path)
        try:
            return ctypes.string_at(value).decode('utf-8')
        finally:
            lib.acl_free(value)
    finally:
        lib.acl_free(acl)


def _bits(text: str) -> int:
    return sum(bit for char, bit in zip(text, (4, 2, 1)) if char != '-')


def _rights(bits: int) -> str:
    return ''.join(char if bits & bit else '-' for char, bit in zip('rwx', (4, 2, 1)))


def _add_user(text: str, uid: int, rights: int) -> str:
    entries = {}
    for line in text.splitlines():
        tag, qualifier, mode = line.split(':', 2)
        entries[(tag, qualifier)] = _bits(mode[:3])
    if not all(key in entries for key in (('user', ''), ('group', ''), ('other', ''))):
        raise ValueError('Lista de permisos incompleta')
    old_mask = entries.get(('mask', ''), entries[('group', '')])
    # Increasing the mask for the original owner must not grant latent rights
    # to another user or group that were previously masked off.
    for key in list(entries):
        tag, qualifier = key
        if (tag == 'user' and qualifier) or tag == 'group':
            entries[key] &= old_mask
    entries[('user', str(uid))] = rights
    new_mask = 0
    for (tag, qualifier), mode in entries.items():
        if (tag == 'user' and qualifier) or tag == 'group':
            new_mask |= mode
    entries[('mask', '')] = new_mask
    keys = [('user', '')]
    keys += sorted((key for key in entries if key[0] == 'user' and key[1]), key=lambda x: int(x[1]))
    keys += [('group', '')]
    keys += sorted((key for key in entries if key[0] == 'group' and key[1]), key=lambda x: int(x[1]))
    keys += [('mask', ''), ('other', '')]
    return '\n'.join(f'{tag}:{qualifier}:{_rights(entries[(tag, qualifier)])}' for tag, qualifier in keys)


def _write(path: Path, kind: int, text: str) -> None:
    lib = _library()
    acl = lib.acl_from_text(text.encode('utf-8'))
    if not acl:
        _error('No se pudieron preparar los permisos', path)
    try:
        if lib.acl_valid(acl) != 0 or lib.acl_set_file(os.fsencode(path), kind, acl) != 0:
            _error('No se pudieron conservar los permisos', path)
    finally:
        lib.acl_free(acl)


def retain_owner(path: Path, uid: int, owner_mode: int, *, directory: bool = False) -> None:
    """Add only the original owner's prior permissions to the copied object."""
    if uid == os.geteuid():
        return
    access = _add_user(_read(path, ACL_ACCESS), uid, owner_mode & 7)
    _write(path, ACL_ACCESS, access)
    if directory:
        default = _read(path, ACL_DEFAULT) or access
        default_owner = next(_bits(line.split(':', 2)[2][:3]) for line in default.splitlines()
                             if line.startswith('user::'))
        _write(path, ACL_DEFAULT, _add_user(default, uid, default_owner))


def retain_source_owner(source: Path, target: Path) -> None:
    info = source.stat()
    retain_owner(target, info.st_uid, stat.S_IMODE(info.st_mode) >> 6,
                 directory=stat.S_ISDIR(info.st_mode))


def copy_access(source: Path, target: Path) -> None:
    """Retain an existing ACL when atomically replacing its inode."""
    rights = sum(bit for flag, bit in ((os.R_OK, 4), (os.W_OK, 2), (os.X_OK, 1))
                 if os.access(source, flag))
    lines = _read(source, ACL_ACCESS).splitlines()
    lines = [('user::' + _rights(rights)) if line.startswith('user::') else line
             for line in lines]
    _write(target, ACL_ACCESS, '\n'.join(lines))

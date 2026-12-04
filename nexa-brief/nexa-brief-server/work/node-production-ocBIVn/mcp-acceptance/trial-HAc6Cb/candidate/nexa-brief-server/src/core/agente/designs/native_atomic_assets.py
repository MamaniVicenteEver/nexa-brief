"""Transactional materialization of an already-authorized asset plan.

Caller supplies a newly created, private revision directory. This module never
chooses a production path, overwrites existing files or publishes a revision.
"""
from __future__ import annotations
import os
import re
import stat
from pathlib import Path
from PIL import Image

_FILENAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.(?:png|jpg|jpeg|webp)$')
_MAX_ONE = 32 * 1024 * 1024
_MAX_TOTAL = 128 * 1024 * 1024


def materialize(revision: Path, copies: list[tuple[Path, str]]) -> None:
    if revision.is_symlink() or not revision.is_dir():
        raise ValueError('Invalid private revision')
    if len(copies) > 200:
        raise ValueError('Too many assets')
    media = revision / 'media'
    media.mkdir(mode=0o700, exist_ok=False)
    total = 0
    for source, destination in copies:
        parts = Path(destination).parts
        if len(parts) != 2 or parts[0] != 'media' or not _FILENAME.fullmatch(parts[1]):
            raise ValueError('Invalid destination')
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            meta = os.fstat(fd)
            if not stat.S_ISREG(meta.st_mode) or meta.st_size <= 0 or meta.st_size > _MAX_ONE:
                raise ValueError('Invalid source')
            total += meta.st_size
            if total > _MAX_TOTAL:
                raise ValueError('Assets exceed size limit')
            target = media / parts[1]
            outfd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(outfd, 'wb') as out:
                with os.fdopen(fd, 'rb', closefd=False) as src:
                    while chunk := src.read(1024 * 1024):
                        out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
            # Reject arbitrary files renamed to image extensions.
            with Image.open(target) as im:
                expected = {'.png':'PNG','.jpg':'JPEG','.jpeg':'JPEG','.webp':'WEBP'}[target.suffix]
                if im.format != expected:
                    raise ValueError('Asset type does not match extension')
                im.verify()
        finally:
            os.close(fd)

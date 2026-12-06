"""Keep alpha for new Sovereign compositions while retaining the legacy JPEG."""
from __future__ import annotations

import asyncio
import io
import os
import shutil
import tempfile
from pathlib import Path


def _stage(data: bytes, directory: Path) -> bool:
    from PIL import Image

    image = Image.open(io.BytesIO(data))
    image.load()
    rgb = image.convert('RGB')
    rgb.thumbnail((2400, 2400))
    if min(rgb.size) < 400:
        raise ValueError('imagen muy pequena (minimo 400 px de lado)')
    rgb.save(directory / 'image.jpg', 'JPEG', quality=88)
    rgba = image.convert('RGBA')
    alpha = rgba.getchannel('A').getextrema()[0] < 255
    if alpha:
        rgba.thumbnail((2400, 2400))
        rgba.save(directory / 'image.png', 'PNG', optimize=True)
    return alpha


def _commit(dest: Path, stage: Path, has_alpha: bool) -> None:
    alpha_dest = dest.with_suffix('.rgba.png')
    targets = (dest, alpha_dest)
    if dest.parent.is_symlink() or any(path.is_symlink() for path in targets):
        raise ValueError('invalid media path')
    backups = {}
    for i, path in enumerate(targets):
        if path.exists():
            if not path.is_file():
                raise ValueError('invalid media path')
            backup = stage / f'backup-{i}'
            os.link(path, backup)
            backups[path] = backup
    try:
        os.replace(stage / 'image.jpg', dest)
        if has_alpha:
            os.replace(stage / 'image.png', alpha_dest)
        else:
            alpha_dest.unlink(missing_ok=True)
    except BaseException:
        for path in targets:
            if path in backups:
                os.replace(backups[path], path)
            else:
                path.unlink(missing_ok=True)
        raise


async def save(data: bytes, dest: Path) -> None:
    """Stage both formats off-thread; commit only after successful completion."""
    directory = Path(tempfile.mkdtemp(prefix='.sovereign-image-', dir=dest.parent))
    task = asyncio.create_task(asyncio.to_thread(_stage, data, directory))
    try:
        try:
            has_alpha = await asyncio.shield(task)
        except asyncio.CancelledError:
            def cleanup(done):
                shutil.rmtree(directory, ignore_errors=True)
                if not done.cancelled():
                    done.exception()
            task.add_done_callback(cleanup)
            raise
        _commit(dest, directory, has_alpha)
    finally:
        if task.done():
            shutil.rmtree(directory, ignore_errors=True)

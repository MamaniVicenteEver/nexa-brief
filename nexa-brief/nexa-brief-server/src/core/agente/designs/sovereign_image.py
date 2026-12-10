"""Keep alpha for new Sovereign compositions while retaining the legacy JPEG."""
from __future__ import annotations

import asyncio
import io
import os
import shutil
import tempfile
from pathlib import Path


CHROMA_LO, CHROMA_HI = 28, 96  # dominancia verde g - max(r, b): opaco por debajo, transparente por encima


def _green_dominance(image):
    from PIL import ImageChops
    r, g, b = image.convert('RGB').split()
    return g, ImageChops.subtract(g, ImageChops.lighter(r, b))


def is_chroma(image, share=0.5):
    """Imagen generada sobre verde croma #00FF00: la mayor parte del borde es verde puro."""
    if image.mode in ('RGBA', 'LA') or 'transparency' in image.info:
        return False
    w, h = image.size
    strips = [image.crop(box) for box in ((0, 0, w, 2), (0, h - 2, w, h), (0, 0, 2, h), (w - 2, 0, w, h))]
    green = total = 0
    for strip in strips:
        hist = _green_dominance(strip)[1].histogram()
        green += sum(hist[CHROMA_HI:]); total += sum(hist)
    return total > 0 and green / total >= share


def chroma_key(image):
    """Verde croma → alfa con borde suave; el halo verde del contorno se neutraliza (despill). Solo Pillow."""
    from PIL import Image, ImageChops, ImageFilter
    rgb = image.convert('RGB')
    r, g, b = rgb.split()
    _g, d = _green_dominance(rgb)
    alpha = d.point(lambda v: 255 - max(0, min(255, round((v - CHROMA_LO) * 255 / (CHROMA_HI - CHROMA_LO)))))
    spill = d.point(lambda v: min(v, round(v * v / CHROMA_LO)))
    out = Image.merge('RGBA', (r, ImageChops.subtract(g, spill), b, alpha))
    out.putalpha(alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.6)))
    return out


def _stage(data: bytes, directory: Path) -> bool:
    from PIL import Image

    image = Image.open(io.BytesIO(data))
    image.load()
    if is_chroma(image):
        # Los generadores de imágenes no entregan alfa: las piezas recortables llegan sobre #00FF00.
        image = chroma_key(image)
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

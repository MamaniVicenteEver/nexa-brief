"""Sovereign · hojas de revisión: un cuadro por plano en 16:9 y 9:16, numerado, para que la IA mire su video.

La IA no puede aprobar sin haber pedido todas las hojas de la última escena entregada. Las hojas se rehacen en cada
entrega de escenas. Los cuadros salen del mismo reproductor que se graba (una carga por formato, búsqueda por tiempo).
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat

FORMATS = ('16x9', '9x16')
LAYOUT = {'16x9': {'cols': 4, 'tile': (480, 270), 'per_page': 12},
          '9x16': {'cols': 6, 'tile': (216, 384), 'per_page': 12}}
STRIP = 40


def review_dir(root: Path) -> Path:
    return root / 'work' / 'revision'


def frame_times(scene: dict) -> list[tuple[str, float, float, float]]:
    """(id, t0, t1, instante) por plano: el 62 % del tramo que no comparte con transiciones."""
    rows = []
    for shot in scene['shots']:
        lo, hi = shot['t0'], shot['t1']
        for tr in scene.get('transitions', []):
            if tr.get('to') == shot['id']:
                lo = max(lo, tr['t1'])
            if tr.get('from') == shot['id']:
                hi = min(hi, tr['t0'])
        if hi <= lo:
            lo, hi = shot['t0'], shot['t1']
        rows.append((shot['id'], shot['t0'], shot['t1'], round(lo + (hi - lo) * 0.62, 3)))
    return rows


async def capture(video_url: str, scene: dict, out: Path, *, chromium: str | None = None) -> dict:
    """Captura los cuadros de cada plano en ambos formatos y arma las hojas. Devuelve el índice."""
    from playwright.async_api import async_playwright

    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob('*.jpg'):
        old.unlink()
    times = frame_times(scene)
    labels = {s['id']: s.get('label', '') for s in scene['shots']}
    index = {'formats': {}, 'shots': [{'id': i, 't0': a, 't1': b, 'instante': t, 'titulo': labels[i]} for i, a, b, t in times],
             'empty': []}
    options = {'args': ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']}
    if chromium:
        options['executable_path'] = chromium
    async with async_playwright() as p:
        browser = await p.chromium.launch(**options)
        try:
            for fmt in FORMATS:
                w, h = (960, 540) if fmt == '16x9' else (540, 960)
                page = await browser.new_page(viewport={'width': w, 'height': h})
                errors = []
                page.on('pageerror', lambda exc: errors.append(str(exc)))
                await page.goto(f'{video_url}?paused&aspect={fmt}&res=960', wait_until='load', timeout=180000)
                await page.wait_for_function("document.documentElement.dataset.ready === 'true' && !!window.__promo", timeout=300000)
                frames = []
                for shot_id, _a, _b, t in times:
                    await page.evaluate('t => window.__promo.seek(t)', t)
                    await page.wait_for_timeout(40)
                    data = await page.locator('canvas').first.screenshot(type='jpeg', quality=80)
                    path = out / f'{fmt}-{shot_id}.jpg'
                    path.write_bytes(data)
                    frames.append(path)
                await page.close()
                if errors:
                    raise RuntimeError('player error: ' + errors[0][:200])
                index['formats'][fmt] = _sheets(fmt, frames, index['shots'], out)
                for path, shot in zip(frames, index['shots']):
                    with Image.open(path) as im:
                        if max(ImageStat.Stat(im.convert('RGB')).stddev) < 6:
                            index['empty'].append({'formato': fmt, 'plano': shot['id']})
        finally:
            await browser.close()
    (out / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return index


def _font(size: int, bold=False):
    for path in (f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf",
                 f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _sheets(fmt: str, frames: list[Path], shots: list[dict], out: Path) -> int:
    lay = LAYOUT[fmt]
    tw, th = lay['tile']
    per, cols = lay['per_page'], lay['cols']
    pages = (len(frames) + per - 1) // per
    bold, small = _font(15, True), _font(12)
    for page in range(pages):
        chunk = list(zip(frames, shots))[page * per:(page + 1) * per]
        rows = (len(chunk) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * tw, rows * (th + STRIP)), (18, 18, 18))
        draw = ImageDraw.Draw(sheet)
        for i, (path, shot) in enumerate(chunk):
            x, y = (i % cols) * tw, (i // cols) * (th + STRIP)
            with Image.open(path) as im:
                sheet.paste(im.convert('RGB').resize((tw, th)), (x, y))
            number = page * per + i + 1
            draw.text((x + 5, y + th + 3), f"#{number} {shot['id']}  {shot['t0']:.1f}-{shot['t1']:.1f}s", fill=(255, 214, 90), font=bold)
            draw.text((x + 5, y + th + 22), shot['titulo'][:40 if fmt == '16x9' else 24], fill=(220, 220, 220), font=small)
        sheet.save(out / f'hoja-{fmt}-{page + 1}.jpg', quality=82)
    return pages


def load_index(root: Path) -> dict | None:
    path = review_dir(root) / 'index.json'
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def sheet_path(root: Path, fmt: str, page: int) -> Path | None:
    if fmt not in FORMATS:
        return None
    path = review_dir(root) / f'hoja-{fmt}-{page}.jpg'
    return path if path.is_file() and not path.is_symlink() else None


def all_pages(index: dict) -> set[str]:
    return {f'{fmt}:{n}' for fmt, pages in index['formats'].items() for n in range(1, pages + 1)}

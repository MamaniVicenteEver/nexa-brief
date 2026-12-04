#!/usr/bin/env python3
"""PNG de Codex → WebP para el motor (conserva alfa). Uso: prep_art.py <carpeta_raw> <carpeta_salida> [--max 1920] [--q 86]
Solo convierte y reduce: no recorta ni retoca. Escribe <salida>/_art.json con medidas y si hay alfa real."""
import sys, json, argparse
from pathlib import Path
from PIL import Image
ap = argparse.ArgumentParser(); ap.add_argument('raw'); ap.add_argument('out'); ap.add_argument('--max', type=int, default=1920); ap.add_argument('--q', type=int, default=86)
a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); info = {}
for p in sorted(Path(a.raw).glob('*.png')):
    im = Image.open(p); alpha = im.mode in ('RGBA', 'LA') and im.getchannel('A').getextrema()[0] < 250
    im = im.convert('RGBA' if alpha else 'RGB')
    k = a.max / max(im.size)
    if k < 1: im = im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS)
    dst = out / (p.stem + '.webp'); im.save(dst, 'WEBP', quality=a.q, method=5)
    info[p.stem] = {'file': dst.name, 'size': im.size, 'alpha': bool(alpha)}
    print(f'{dst.name:28s} {im.size} alfa={alpha}')
json.dump(info, open(out / '_art.json', 'w'), indent=1)

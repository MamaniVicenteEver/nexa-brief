#!/usr/bin/env python3
"""Hoja de control de cuadros capturados con capture.cjs.
Uso: contact_sheet.py <carpeta> <salida.jpg> [--cols 4] [--w 360] [--ref <carpeta de referencia con NNN.jpg por segundo>]
Con --ref pone a la izquierda de cada cuadro el de la referencia del mismo segundo (NNN = segundo + 1)."""
import argparse, os
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('dir'); ap.add_argument('out')
ap.add_argument('--cols', type=int, default=4); ap.add_argument('--w', type=int, default=360); ap.add_argument('--ref')
a = ap.parse_args()
files = sorted(f for f in os.listdir(a.dir) if f.endswith('.jpg'))
if not files: raise SystemExit('sin cuadros')
first = Image.open(os.path.join(a.dir, files[0])); tw = a.w; th = round(tw * first.size[1] / first.size[0])
pair = 2 if a.ref else 1; cw = tw * pair + 10; ch = th + 22
rows = (len(files) + a.cols - 1) // a.cols
sheet = Image.new('RGB', (a.cols * cw, rows * ch), (24, 24, 24)); d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    t = float(f[:-4]); x = (i % a.cols) * cw; y = (i // a.cols) * ch
    if a.ref:
        rp = os.path.join(a.ref, f'{int(t) + 1:03d}.jpg')
        if os.path.exists(rp): sheet.paste(Image.open(rp).convert('RGB').resize((tw, th)), (x, y + 20))
    sheet.paste(Image.open(os.path.join(a.dir, f)).convert('RGB').resize((tw, th)), (x + tw * (pair - 1), y + 20))
    d.text((x + 4, y + 4), f't={t:.2f}' + ('   referencia | video' if a.ref else ''), fill=(255, 220, 120))
sheet.save(a.out, quality=84)
print(a.out)

#!/usr/bin/env python3
"""Sovereign · hoja de contactos para revisar láminas antes de usarlas (alfa sobre cuadros magenta/verde).

Uso: python3 contact_sheet.py salida.png <carpeta> [<carpeta> ...] [--cols 3]
Muestra nombre, tamaño y modo (RGB/RGBA) de cada PNG/WebP. Lo transparente se ve a cuadros: si una capa RGBA
sale sin cuadros, no tiene alfa real.
"""
import argparse, glob, os
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('dirs', nargs='+'); ap.add_argument('--cols', type=int, default=3)
a = ap.parse_args()
files = sorted(f for d in a.dirs for f in glob.glob(os.path.join(d, '*')) if f.lower().endswith(('.png', '.webp')) and '.orig.' not in f)
TW = 560; TH = int(TW * 9 / 16); th = TH + 24; rows = (len(files) + a.cols - 1) // a.cols
sheet = Image.new('RGB', (TW * a.cols, th * max(1, rows)), (40, 40, 40)); d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    src = Image.open(f); im = src.convert('RGBA'); im.thumbnail((TW, TH))
    bg = Image.new('RGBA', im.size, (255, 0, 255, 255)); bd = ImageDraw.Draw(bg)
    for y in range(0, im.size[1], 16):
        for x in range(0, im.size[0], 16):
            if (x // 16 + y // 16) % 2: bd.rectangle((x, y, x + 15, y + 15), fill=(0, 200, 0, 255))
    bg.alpha_composite(im)
    x, y = (i % a.cols) * TW, (i // a.cols) * th
    sheet.paste(bg.convert('RGB'), (x, y + 24)); d.text((x + 4, y + 4), f'{os.path.basename(f)} {src.size} {src.mode}', fill=(255, 255, 255))
sheet.save(a.out); print(a.out, len(files), 'imágenes')

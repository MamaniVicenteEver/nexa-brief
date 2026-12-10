#!/usr/bin/env python3
"""Sovereign · cuadros de revisión sin grabar: abre la página del video en Chromium sin ventana, salta a cada
instante con window.__promo.seek(t) y guarda una hoja de contactos con el tiempo y el plano de cada cuadro.

Uso (con el Python del proyecto, que trae Playwright):
  .venv/bin/python frames.py <url-index.html> <salida.jpg> [--times 1,2.5,...|--shots] [--aspect 16x9|9x16]
                             [--res 960] [--cols 5] [--dir carpeta-png]
--shots: un cuadro en el centro de cada plano (lee assets/scene.json junto a la página).
Escribe también los errores de la consola de la página; sale con código 1 si hubo alguno.
"""
import argparse, io, json, sys, urllib.request
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument('url'); ap.add_argument('out')
ap.add_argument('--times', default=''); ap.add_argument('--shots', action='store_true')
ap.add_argument('--aspect', default='16x9'); ap.add_argument('--res', type=int, default=960)
ap.add_argument('--cols', type=int, default=5); ap.add_argument('--dir', default='')
a = ap.parse_args()

base = a.url.rsplit('/', 1)[0] + '/'
labels = {}
times = [float(t) for t in a.times.split(',') if t.strip()]
if a.shots or not times:
    scene = json.load(urllib.request.urlopen(base + 'assets/scene.json'))
    for s in scene['shots']:
        t = round((s['t0'] + s['t1']) / 2, 2); times.append(t); labels[t] = s['id']
times = sorted(set(times))

errors = []
frames = []
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'])
    W, H = (a.res, round(a.res * 9 / 16)) if a.aspect == '16x9' else (round(a.res * 9 / 16), a.res)
    pg = b.new_page(viewport={'width': W, 'height': H})
    pg.on('console', lambda m: errors.append(f'{m.type}: {m.text}') if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
    sep = '&' if '?' in a.url else '?'
    pg.goto(f'{a.url}{sep}paused&aspect={a.aspect}&res={a.res}', wait_until='load')
    pg.wait_for_function('document.documentElement.dataset.ready === "true" && !!window.__promo', timeout=180000)
    for t in times:
        pg.evaluate('t => window.__promo.seek(t)', t)
        pg.wait_for_timeout(60)
        png = pg.locator('canvas').screenshot()
        im = Image.open(io.BytesIO(png)).convert('RGB')
        if a.dir:
            import os; os.makedirs(a.dir, exist_ok=True); im.save(f'{a.dir}/t{t:06.2f}.png')
        frames.append((t, im))
    b.close()

tw = 384 if a.aspect == '16x9' else 216
th = round(tw * frames[0][1].height / frames[0][1].width)
rows = (len(frames) + a.cols - 1) // a.cols
sheet = Image.new('RGB', (tw * a.cols, (th + 18) * rows), (30, 30, 30)); d = ImageDraw.Draw(sheet)
for i, (t, im) in enumerate(frames):
    x, y = (i % a.cols) * tw, (i // a.cols) * (th + 18)
    sheet.paste(im.resize((tw, th)), (x, y + 18)); d.text((x + 4, y + 3), f'{t:.2f}s {labels.get(t, "")}', fill=(255, 255, 255))
sheet.save(a.out, quality=82)
print(a.out, len(frames), 'cuadros')
for e in errors[:30]: print('ERROR', e)
sys.exit(1 if errors else 0)

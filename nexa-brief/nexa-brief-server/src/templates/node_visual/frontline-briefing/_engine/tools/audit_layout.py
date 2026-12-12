#!/usr/bin/env python3
"""Frontline · auditoría de rótulos: solapes entre textos y textos cortados por el borde.

Uso (con playwright y Chromium):
    python3 audit_layout.py <url index.html> [--step 0.25] [--aspect 16x9|9x16] [--from 0] [--to fin] [--margin 6]
Recorre el video, pide al motor las cajas en pantalla de cada rótulo visible (__frontline.layout(t)) y lista
los pares que se tocan (con margin px de holgura) y los que salen del cuadro. Sale con código 1 si hay problemas.
"""
import argparse, asyncio, os, sys
from playwright.async_api import async_playwright


def overlap(a, b, m):
    return a[0] < b[2] + m and b[0] < a[2] + m and a[1] < b[3] + m and b[1] < a[3] + m


async def main(o):
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH'),
                                    args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        w, h = (540, 960) if o.aspect == '9x16' else (960, 540)
        pg = await b.new_page(viewport={'width': w, 'height': h})
        await pg.goto(f'{o.url}?paused&mute&aspect={o.aspect}&res=960', wait_until='load')
        await pg.wait_for_function('document.documentElement.dataset.ready === "true"', timeout=300000)
        total = await pg.evaluate('window.__promo.total')
        t, end, seen = o.start, o.end if o.end is not None else total, set()
        while t <= end:
            boxes = await pg.evaluate('t => window.__frontline.layout(t)', t)
            for i, a in enumerate(boxes):
                if a['offscreen'] and ('off', a['shot'], a['text']) not in seen:
                    seen.add(('off', a['shot'], a['text'])); print(f'{t:6.2f} {a["shot"]}: CORTADO «{a["text"]}» {a["box"]}')
                for c in boxes[i + 1:]:
                    key = ('ov', a['shot'], a['text'], c['text'])
                    if a['shot'] == c['shot'] and overlap(a['box'], c['box'], o.margin) and key not in seen:
                        seen.add(key); print(f'{t:6.2f} {a["shot"]}: SOLAPE «{a["text"]}» {a["box"]} con «{c["text"]}» {c["box"]}')
            t = round(t + o.step, 4)
        await b.close()
        print(f'{len(seen)} problemas')
        return 1 if seen else 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('url'); ap.add_argument('--step', type=float, default=0.25)
    ap.add_argument('--aspect', default='16x9'); ap.add_argument('--from', dest='start', type=float, default=0.0)
    ap.add_argument('--to', dest='end', type=float); ap.add_argument('--margin', type=float, default=6)
    sys.exit(asyncio.run(main(ap.parse_args())))

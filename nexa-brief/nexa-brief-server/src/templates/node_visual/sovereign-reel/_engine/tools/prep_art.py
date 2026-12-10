#!/usr/bin/env python3
"""Sovereign · prepara el arte de un video: PNG → WebP (con alfa), recorte opcional al contenido y medidas.

Uso:
  python3 prep_art.py <origen> <destino> [--key sprite-*,ship-*] [--crop prop-*,token-*] [--quality 88] [--holes room-bg]

- Copia cada PNG de <origen> a <destino> como .webp (mismo nombre).
- --crop: patrones de archivos que se recortan a su caja de alfa (objetos sueltos: radio, marco, fichas).
  Las capas de una misma escena (fondo + figuras) NO se recortan: comparten lienzo y quedan alineadas.
- --key: piezas generadas sobre verde croma #00FF00 (Codex no da alfa): el verde pasa a transparente con
  borde suave y se quita el reflejo verde de los bordes (despill). Despues se pueden recortar con --crop.
- --holes: imágenes con un hueco transparente interior (ventana, marco); informa su caja en unidades del
  escenario (16 x 9 con fit cover) para usarla en scene.json (portal, quad).
- Escribe <destino>/art-report.json con tamaño, alfa y cajas.
Sin dependencias fuera de Pillow y numpy.
"""
import argparse, fnmatch, json, sys
from pathlib import Path
import numpy as np
from PIL import Image


def chroma_key(im, lo=28.0, hi=96.0):
    """Verde croma → alfa. Dominancia verde d = g - max(r, b): d <= lo opaco, d >= hi transparente.
    Despill: el verde de los pixeles que conservan algo de verde se limita a max(r, b)."""
    from PIL import ImageFilter
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = np.maximum(r, b)
    d = g - mx
    alpha = 1.0 - np.clip((d - lo) / (hi - lo), 0.0, 1.0)
    alpha[(g > 150) & (mx < 90)] = 0.0  # verde casi puro aunque tenga sombra
    k = np.clip(d / lo, 0.0, 1.0)  # verdes leves del sujeto casi intactos; el halo verde se neutraliza
    g2 = g - k * np.maximum(d, 0)
    out = np.dstack([r, g2, b, alpha * 255.0]).clip(0, 255).astype(np.uint8)
    res = Image.fromarray(out, "RGBA")
    al = res.getchannel("A").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.6))
    res.putalpha(al)
    return res


def alpha_box(a, thr=8):
    ys, xs = np.where(a > thr)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def inner_hole(a, thr=8):
    """Caja del hueco transparente rodeado de opaco (componente transparente que no toca el borde)."""
    from collections import deque
    h, w = a.shape
    clear = a <= thr
    seen = np.zeros_like(clear)
    best = None
    for y0 in range(0, h, 4):
        for x0 in range(0, w, 4):
            if not clear[y0, x0] or seen[y0, x0]:
                continue
            q = deque([(y0, x0)]); seen[y0, x0] = True
            xs = []; ys = []; edge = False
            while q:
                y, x = q.popleft(); xs.append(x); ys.append(y)
                if x == 0 or y == 0 or x == w - 1 or y == h - 1:
                    edge = True
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and clear[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True; q.append((ny, nx))
            box = (min(xs), min(ys), max(xs) + 1, max(ys) + 1, len(xs), edge)
            if best is None or box[4] > best[4]:
                best = box
    return best


def stage_box(box, w, h):
    """Píxeles → escenario (16x9, fit cover, origen al centro)."""
    ar = w / h
    sw, sh = (16, 16 / ar) if 16 / ar >= 9 else (9 * ar, 9)
    k = sw / w
    x0, y0, x1, y1 = box[:4]
    return {"x": round((x0 + x1) / 2 * k - sw / 2, 3), "y": round((y0 + y1) / 2 * k - sh / 2, 3),
            "w": round((x1 - x0) * k, 3), "h": round((y1 - y0) * k, 3), "stage_w": round(sw, 3), "stage_h": round(sh, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--crop", default=""); ap.add_argument("--key", default=""); ap.add_argument("--holes", default=""); ap.add_argument("--quality", type=int, default=88)
    a = ap.parse_args()
    src, dst = Path(a.src), Path(a.dst); dst.mkdir(parents=True, exist_ok=True)
    keys = [p for p in a.key.split(",") if p]
    crops = [p for p in a.crop.split(",") if p]; holes = [p for p in a.holes.split(",") if p]
    report = {}
    for f in sorted(src.rglob("*.png")):
        im = Image.open(f); has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
        im = im.convert("RGBA" if has_alpha else "RGB")
        keyed = any(fnmatch.fnmatch(f.stem, p) for p in keys)
        if keyed:
            im = chroma_key(im); has_alpha = True
        entry = {"source": str(f.relative_to(src)), "size": list(im.size), "alpha": has_alpha}
        if keyed:
            entry["chroma_key"] = True
        if has_alpha:
            al = np.array(im)[:, :, 3]
            if any(fnmatch.fnmatch(f.stem, p) for p in holes):
                hb = inner_hole(al)
                if hb and not hb[5]:
                    entry["hole_px"] = list(hb[:4]); entry["hole_stage"] = stage_box(hb, *im.size)
            if any(fnmatch.fnmatch(f.stem, p) for p in crops):
                b = alpha_box(al)
                if b:
                    pad = 6; b = (max(0, b[0] - pad), max(0, b[1] - pad), min(im.width, b[2] + pad), min(im.height, b[3] + pad))
                    im = im.crop(b); entry["cropped_from"] = list(b); entry["size"] = list(im.size)
        out = dst / (f.stem + ".webp")
        im.save(out, "WEBP", quality=a.quality, method=5, exact=True) if has_alpha else im.save(out, "WEBP", quality=a.quality, method=5)
        entry["bytes"] = out.stat().st_size
        report[f.stem] = entry
        print(f"{f.stem:18s} {entry['size']} alfa={has_alpha} {entry['bytes']//1024} KB" + (f" hueco={entry.get('hole_stage')}" if 'hole_stage' in entry else ""))
    (dst / "art-report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())

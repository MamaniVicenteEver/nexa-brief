#!/usr/bin/env python3
"""Convierte siluetas generadas (negro sobre blanco) en PNG transparentes y arma el catálogo.

Uso: process.py <carpeta_raw> <carpeta_biblioteca> <specs.json>

- Alfa = cuánto se aleja el píxel del blanco (rampa suave, conserva el antialias).
- Color: negro puro. El motor lo pinta con el color del tema usando el alfa como máscara.
- Recorte al contorno con 6 px de aire; lado mayor como máximo 1400 px.
- Ancla: centro de los apoyos (filas más bajas) para personas; centro para el resto.
- Huecos: zonas transparentes encerradas (turbinas, ventanas), en fracciones de la imagen.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

LO, HI = 60, 200  # oscuridad 0..255: < LO transparente, > HI opaco
MAX_SIDE = 1400
PAD = 6


def to_alpha(img: Image.Image) -> np.ndarray:
    g = np.asarray(img.convert("L"), dtype=np.float32)
    dark = 255.0 - g
    a = np.clip((dark - LO) / (HI - LO), 0, 1)
    # quitar motas sueltas: conservar componentes con al menos 0,2 % del área mayor
    lab, n = ndimage.label(a > 0.5)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
        keep = np.zeros(n + 1, bool)
        keep[1:] = sizes >= sizes.max() * 0.002
        solid = keep[lab]
        grown = ndimage.binary_dilation(solid, iterations=3)
        a = np.where(grown, a, 0)
    return a


def crop(a: np.ndarray, grounded: bool):
    """Recorte al contorno. Lo que se apoya (personas, bustos, objetos) queda al ras abajo: el ancla es el suelo."""
    ys, xs = np.nonzero(a > 0.03)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    H, W = a.shape
    y0, x0 = max(0, y0 - PAD), max(0, x0 - PAD)
    x1 = min(W, x1 + PAD)
    y1 = y1 if grounded else min(H, y1 + PAD)
    return a[y0:y1, x0:x1]


def holes(a: np.ndarray):
    """Huecos transparentes encerrados y casi circulares."""
    empty = a < 0.5
    lab, n = ndimage.label(empty)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
    H, W = a.shape
    out = []
    for i in range(1, n + 1):
        if i in border:
            continue
        m = lab == i
        area = m.sum()
        if area < (H * W) * 0.002:
            continue
        ys, xs = np.nonzero(m)
        h, w = int(np.ptp(ys)) + 1, int(np.ptp(xs)) + 1
        r = (h + w) / 4
        fill = area / (np.pi * r * r)
        out.append({"x": round(xs.mean() / W, 4), "y": round(ys.mean() / H, 4), "r": round(r / H, 4),
                    "round": round(float(fill), 2)})
    out.sort(key=lambda o: (o["y"], o["x"]))
    return out


def anchor(a: np.ndarray, kind: str, mode: str | None = None):
    """Punto que el motor coloca en (x, y).
    - por defecto (personas, bustos, objetos apoyados): centro de masa horizontal, abajo (el suelo);
    - "center": centro de la imagen (vehículos, figuras en vuelo);
    - "top": punto más alto (figura colgada de la mano)."""
    H, W = a.shape
    if mode == "center" or (mode is None and kind not in ("person", "bust", "object-ground")):
        return [0.5, 0.5]
    if mode == "top":
        xs = np.nonzero(a[: max(1, int(H * 0.02))] > 0.5)[1]
        return [round(float(xs.mean() / W), 4) if len(xs) else 0.5, 0.0]
    cols = a.sum(axis=0)
    cx = float((cols * np.arange(W)).sum() / max(cols.sum(), 1e-6)) / W
    return [round(cx, 4), 1.0]


def main():
    raw, lib, specs_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    specs = json.loads(specs_path.read_text())
    (lib / "png").mkdir(parents=True, exist_ok=True)
    cat_path = lib / "catalogo.json"
    cat = json.loads(cat_path.read_text()) if cat_path.exists() else {"items": {}}
    for sid, sp in specs.items():
        src = raw / f"{sid}.png"
        if not src.exists():
            print("falta", sid)
            continue
        a = to_alpha(Image.open(src))
        a = crop(a, sp["kind"] in ("person", "bust", "object-ground"))
        h, w = a.shape
        k = min(1.0, MAX_SIDE / max(h, w))
        img = Image.new("L", (w, h), 0)
        img.putdata((a * 255).astype(np.uint8).ravel().tolist())
        rgba = Image.merge("RGBA", (Image.new("L", (w, h), 0),) * 3 + (img,))
        if k < 1:
            rgba = rgba.resize((round(w * k), round(h * k)), Image.LANCZOS)
        out = lib / "png" / f"{sid}.png"
        rgba.save(out, optimize=True)
        A = np.asarray(rgba)[:, :, 3].astype(np.float32) / 255
        cat["items"][sid] = {
            "file": f"png/{sid}.png",
            "kind": sp["kind"],
            "label": sp["label"],
            "tags": sp.get("tags", []),
            "facing": sp.get("facing", "none"),
            "width": rgba.width,
            "height": rgba.height,
            "aspect": round(rgba.width / rgba.height, 4),
            "anchor": anchor(A, sp["kind"], sp.get("anchor")),
            "holes": holes(A),
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            "origin": sp.get("origin", "generada con Codex CLI (modelo gpt-6-luna, esfuerzo xhigh, herramienta nativa image_gen) y procesada con process.py"),
            "license": "propia (imagen generada para Nexa Brief, sin terceros)",
        }
        print(sid, rgba.size, cat["items"][sid]["anchor"], len(cat["items"][sid]["holes"]), "huecos")
    cat["version"] = 1
    cat["color"] = "negro puro con alfa; el motor aplica el color del tema"
    cat_path.write_text(json.dumps(cat, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()

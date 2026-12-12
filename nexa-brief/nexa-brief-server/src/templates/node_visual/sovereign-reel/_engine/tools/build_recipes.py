"""Sovereign · catálogo de recetas de plano a partir de los tres videos terminados (reel, usa, oriente).

Corre dentro del contenedor del API (PIL + Playwright). Escribe en OUT:
  recipes.json            recetas con huecos de imagen, texto, bandera y plano, y el plano nativo original
  previews/<id>.jpg       cuadro representativo de cada receta (16:9)
  sheets/page-N.jpg       hojas de 12 recetas numeradas
Uso: python build_recipes.py OUT
"""
from __future__ import annotations

import asyncio
import copy
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(sys.argv[1])
API = "http://127.0.0.1:8000/api/v1/explainer/files/"
TPL = Path("/home/alfred/Projects/Git-Projects/nexa-brief/nexa-brief/nexa-brief-server/src/templates/node_visual/sovereign-reel")
PROD = Path("/home/alfred/.local/share/nexa-brief/profiles/profesional/productions/node_visual")
DEFS = TPL.parent.parent / "_tools/design-definitions/sovereign-reel/catalog.json"
SOURCES = {
    "reel": {"root": TPL, "url": "bundled/node_visual/sovereign-reel/index.html",
             "scene_url": "/api/v1/explainer/files/bundled/node_visual/sovereign-reel/assets/scene.json"},
    "usa": {"root": PROD / "sovereign-usa", "url": "productions/node_visual/sovereign-usa/index.html",
            "scene_url": "sovereign-usa"},
    "oriente": {"root": PROD / "sovereign-oriente", "url": "productions/node_visual/sovereign-oriente/index.html",
                "scene_url": "sovereign-oriente"},
}
PER_PAGE = 12
TEXT_TYPES = {"text", "text-title", "extrude"}


def walk_assets(node, found: list, path=()):
    """Claves de imagen usadas por un plano: `asset` en capas, grupos y fichas; `image` dentro de texturas."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "asset" and isinstance(value, str):
                found.append(value)
            else:
                walk_assets(value, found, path + (key,))
    elif isinstance(node, list):
        for item in node:
            walk_assets(item, found, path)
    return found


def texture_refs(shot) -> list[str]:
    refs = []
    for layer in shot["layers"]:
        for key in ("texture", "poster"):
            if isinstance(layer.get(key), str):
                refs.append(layer[key])
    return refs


def descriptions() -> dict[str, str]:
    out = {}
    specs = json.loads((PROD / "sovereign-oriente/work/arte/specs.json").read_text())
    for key, item in specs["items"].items():
        out[key] = item["subject"]
    for lote in sorted((PROD / "sovereign-usa/work/arte").glob("lote-*.md")):
        text = lote.read_text()
        for match in re.finditer(r"`([a-z0-9-]+)\.png`[^—:\n]*[—:]\s*(.+?)(?=\n\s*(?:\d+\.|-)\s*`|\n\n|\Z)", text, re.S):
            key, desc = match.group(1), " ".join(match.group(2).split())
            out.setdefault(key, desc)
    return out


def best_description(key: str, table: dict[str, str]) -> str:
    if key in table:
        return table[key]
    tokens = set(key.replace("usa", "").replace("or", "").split("-")) - {""}
    best, score = "", 0
    for other, desc in table.items():
        common = len(tokens & set(other.split("-")))
        if common > score:
            best, score = desc, common
    return best


def image_info(root: Path, rel: str) -> dict:
    path = root / "assets" / rel
    with Image.open(path) as im:
        w, h = im.size
        alpha = False
        if im.mode in ("RGBA", "LA") or "transparency" in im.info:
            a = im.convert("RGBA").getchannel("A")
            alpha = a.getextrema()[0] < 250
    if not alpha:
        kind = "fondo"
    elif w >= 1500 and abs(w / h - 16 / 9) < 0.05:
        kind = "capa"
    else:
        kind = "objeto"
    return {"kind": kind, "size": [w, h]}


def representative_time(scene: dict, shot: dict) -> float:
    lo, hi = shot["t0"], shot["t1"]
    for tr in scene.get("transitions", []):
        if tr.get("to") == shot["id"]:
            lo = max(lo, tr["t1"])
        if tr.get("from") == shot["id"]:
            hi = min(hi, tr["t0"])
    if hi <= lo:
        lo, hi = shot["t0"], shot["t1"]
    return round(lo + (hi - lo) * 0.62, 3)


def labels() -> dict[tuple[str, str], str]:
    data = json.loads(DEFS.read_text())
    out = {}
    for entry in data["entries"]:
        example = entry.get("example") or {}
        if entry.get("kind") != "set" or "shot" not in example:
            continue
        scene = example.get("scene", "")
        source = "usa" if "sovereign-usa" in scene else "oriente" if "sovereign-oriente" in scene else "reel"
        out[(source, example["shot"])] = entry.get("label") or example["shot"]
    return out


def build() -> tuple[list[dict], dict, dict]:
    table = descriptions()
    names = labels()
    recipes, transitions, looks = [], {}, {}
    for source, cfg in SOURCES.items():
        scene = json.loads((cfg["root"] / "assets/scene.json").read_text())
        looks[source] = {"palette": scene.get("palette", "default"), "finish": scene.get("finish", {}),
                         "paletteOverrides": scene.get("paletteOverrides", {})}
        for tr in scene.get("transitions", []):
            template = {k: v for k, v in tr.items() if k not in {"t0", "t1", "from", "to"}}
            entry = transitions.setdefault(tr["type"], {"durations": [], "template": template})
            entry["durations"].append(round(tr["t1"] - tr["t0"], 3))
        for shot in scene["shots"]:
            native = copy.deepcopy(shot)
            native.pop("t0", None)
            native.pop("t1", None)
            keys = list(dict.fromkeys(walk_assets(shot["layers"], [])))
            textures = {}
            for ref in texture_refs(shot):
                spec = scene.get("textures", {}).get(ref)
                if spec:
                    textures[ref] = spec
                    for layer in spec.get("layers", []):
                        if isinstance(layer.get("image"), str):
                            keys.append(layer["image"])
            keys = list(dict.fromkeys(keys))
            images = []
            for key in keys:
                info = image_info(cfg["root"], scene["assets"][key])
                images.append({"slot": key, **info, "subject": best_description(key, table)[:900]})
            texts = []
            for index, layer in enumerate(shot["layers"]):
                if layer["type"] in TEXT_TYPES and isinstance(layer.get("text"), str):
                    texts.append({"slot": f"t{len(texts) + 1}", "layer": index, "type": layer["type"],
                                  "original": layer["text"], "font": layer.get("font", "SovereignDisplay"),
                                  "max_chars": max(12, int(len(layer["text"]) * 1.6))})
            for name, spec in textures.items():
                if isinstance(spec.get("headline"), dict) and spec["headline"].get("text"):
                    texts.append({"slot": f"t{len(texts) + 1}", "texture": name, "type": "poster-headline",
                                  "original": spec["headline"]["text"], "font": "SovereignDisplay",
                                  "max_chars": max(12, int(len(spec["headline"]["text"]) * 1.6))})
            flags = [{"slot": f"f{n + 1}", "layer": i, "original": layer.get("cloth", {})}
                     for n, (i, layer) in enumerate((i, l) for i, l in enumerate(shot["layers"]) if l["type"] == "flag")]
            shot_refs = sorted({l["shot"] for l in shot["layers"] if isinstance(l.get("shot"), str)})
            rid = f"{source}.{shot['id']}"
            types = sorted({l["type"] for l in shot["layers"]})
            recipes.append({
                "id": rid, "source": source, "label": names.get((source, shot["id"]), shot.get("label") or shot["id"]),
                "duration": round(shot["t1"] - shot["t0"], 3), "components": types,
                "images": images, "texts": texts, "flags": flags,
                "shot_refs": [{"slot": ref, "note": "plano del video que se ve dentro de esta capa (portal o lente)"} for ref in shot_refs],
                "textures": textures, "shot": native,
                "preview_time": representative_time(scene, shot),
                "preview": f"previews/{rid}.jpg",
            })
    for entry in transitions.values():
        values = sorted(entry["durations"])
        entry["duration"] = values[len(values) // 2]
        del entry["durations"]
    return recipes, transitions, looks


async def capture(recipes: list[dict]) -> None:
    from playwright.async_api import async_playwright
    (OUT / "previews").mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path="/usr/bin/chromium",
                                          args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        for source, cfg in SOURCES.items():
            page = await browser.new_page(viewport={"width": 960, "height": 540})
            await page.goto(f"{API}{cfg['url']}?paused&aspect=16x9&res=960", wait_until="load")
            await page.wait_for_function("document.documentElement.dataset.ready === 'true' && !!window.__promo", timeout=300000)
            for recipe in [r for r in recipes if r["source"] == source]:
                await page.evaluate("t => window.__promo.seek(t)", recipe["preview_time"])
                await page.wait_for_timeout(60)
                await page.locator("canvas").first.screenshot(path=str(OUT / recipe["preview"]), type="jpeg", quality=82)
            await page.close()
        await browser.close()


def sheets(recipes: list[dict]) -> int:
    (OUT / "sheets").mkdir(parents=True, exist_ok=True)
    tw, th, strip, cols = 480, 270, 44, 4
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
        small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    except OSError:
        font = small = ImageFont.load_default()
    pages = (len(recipes) + PER_PAGE - 1) // PER_PAGE
    for page in range(pages):
        chunk = recipes[page * PER_PAGE:(page + 1) * PER_PAGE]
        rows = (len(chunk) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw, rows * (th + strip)), (18, 18, 18))
        draw = ImageDraw.Draw(sheet)
        for i, recipe in enumerate(chunk):
            x, y = (i % cols) * tw, (i // cols) * (th + strip)
            with Image.open(OUT / recipe["preview"]) as im:
                sheet.paste(im.convert("RGB").resize((tw, th)), (x, y))
            draw.text((x + 6, y + th + 4), recipe["id"], fill=(255, 214, 90), font=font)
            info = f"{recipe['duration']:.1f}s · {len(recipe['images'])} img · " + ", ".join(recipe["components"])[:58]
            draw.text((x + 6, y + th + 24), info, fill=(220, 220, 220), font=small)
        sheet.save(OUT / "sheets" / f"page-{page + 1}.jpg", quality=80)
    return pages


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    recipes, transitions, looks = build()
    asyncio.run(capture(recipes))
    pages = sheets(recipes)
    for index, recipe in enumerate(recipes):
        recipe["sheet"] = {"page": index // PER_PAGE + 1, "position": index % PER_PAGE + 1}
    data = {"version": 1, "per_page": PER_PAGE, "pages": pages, "recipes": recipes,
            "transitions": transitions, "looks": looks}
    (OUT / "recipes.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print(len(recipes), "recetas,", pages, "hojas,", len(transitions), "transiciones")


main()

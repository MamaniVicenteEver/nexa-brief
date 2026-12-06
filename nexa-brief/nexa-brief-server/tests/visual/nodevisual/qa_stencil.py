import os
import io
import json
import sys
from pathlib import Path
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path.cwd()))
from src.core.agente.designs.stencil_components import materialize, SCHEMA_ID, THEMES

OUT = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa"))
OUT.mkdir(parents=True, exist_ok=True)
ROOT = (
    os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/promo-silhouette/index.html"
)
config = json.loads(Path("src/templates/node_visual/promo-silhouette/data/config.json").read_text())
config["library"] = {}
options = {
    "cut": {},
    "fade": {"dur": 1},
    "wipe": {"dur": 1, "angle": 45},
    "iris": {"dur": 1, "shape": "star", "mode": "open", "reach": 0.8, "cx": 0.4, "cy": 0.6},
    "bars": {"dur": 1, "count": 7},
}
report = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    for theme in THEMES:
        for kind, data in options.items():
            comp = {
                "component_schema": SCHEMA_ID,
                "engine": "stencil",
                "duration": 8,
                "theme": {"component": "promo-silhouette.themes." + theme, "data": {}},
                "scenes": [
                    {
                        "id": "one",
                        "start": 0,
                        "end": 4.5,
                        "bg": "paper",
                        "visual": {"component": "promo-silhouette.scenes.plain", "data": {}},
                    },
                    {
                        "id": "two",
                        "start": 3.5,
                        "end": 8,
                        "bg": "accent",
                        "visual": {"component": "promo-silhouette.scenes.plain", "data": {}},
                        "in": {"component": "promo-silhouette.transitions." + kind, "data": data},
                    },
                ],
                "credits": [
                    {"start": 1, "end": 3, "lines": [{"text": "Proyecto nuevo / 2026"}]},
                    {"start": 5, "end": 7, "lines": [{"text": "Otro mensaje"}]},
                ],
            }
            scene = materialize(comp)
            ctx = browser.new_context(viewport={"width": 480, "height": 270}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/data/config.json", lambda r: r.fulfill(json=config))
            page.route("**/data/timeline.json", lambda r: r.fulfill(json=scene))
            page.goto(ROOT + "?autoplay=0&format=16x9", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("document.documentElement.dataset.ready === '1'", timeout=60000)
            imgs = []
            for t in [3.4, 4.0, 4.6]:
                page.evaluate("(t)=>window.__promo.seek(t)", t)
                imgs.append(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))

            def different(a, b):
                return ImageChops.difference(a, b).getbbox() is not None

            ok = different(imgs[0], imgs[2]) and (
                kind == "cut" or (different(imgs[0], imgs[1]) and different(imgs[1], imgs[2]))
            )
            svg = page.evaluate("window.__promo.render(1.5)")
            text_ok = "PROYECTO NUEVO / 2026" in svg
            report.append(
                {"theme": theme, "transition": kind, "before_during_after": ok, "new_text": text_ok, "errors": errors}
            )
            ctx.close()
    browser.close()
(OUT / "stencil-effects-visual.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps(report, ensure_ascii=False, indent=2))
if not all(r["before_during_after"] and r["new_text"] and not r["errors"] for r in report):
    raise SystemExit("Stencil visual check failed")

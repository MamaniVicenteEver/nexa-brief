import os
import base64
import io
import json
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path.cwd()))
from src.core.agente.designs.sovereign_components import materialize, SCHEMA_ID

OUT = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa"))
OUT.mkdir(parents=True, exist_ok=True)
image = Image.new("RGBA", (400, 400), (20, 100, 180, 255))
d = ImageDraw.Draw(image)
d.rectangle((50, 50, 350, 350), fill=(230, 80, 30, 255))
d.ellipse((130, 80, 270, 320), fill=(240, 220, 120, 255))
b = io.BytesIO()
image.save(b, format="PNG")
uri = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def scene(component):
    data = {"asset": "picture", "fit": "rect", "h": 6}
    if component == "layers.image-ink":
        data.update(reveal_duration=0.8, ink={"color": "#cc2020"})
    if component == "layers.text-title":
        data = {"stagger": 0.4, "lines": [{"text": "NUEVO PROYECTO"}, {"text": "Otra historia", "color": "#ffcc00"}]}
    comp = {
        "component_schema": SCHEMA_ID,
        "engine": "sovereign",
        "duration": 3,
        "assets": {} if component == "layers.text-title" else {"picture": "new-image"},
        "finish": {"component": "sovereign-reel.finish.clean", "data": {}},
        "shots": [
            {
                "id": "a",
                "t0": 0,
                "t1": 3,
                "layers": [
                    {"component": "sovereign-reel.layers.solid", "data": {"color": "#ddd8c0"}},
                    {"component": "sovereign-reel." + component, "data": data},
                ],
            }
        ],
    }
    native = materialize(comp)
    if native.get("assets"):
        native["assets"]["picture"] = uri
    return native


scenes = {k: scene(k) for k in ("layers.image", "layers.image-portrait", "layers.image-ink", "layers.text-title")}
url = (
    os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/sovereign-reel/index.html"
)
report = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--enable-webgl", "--use-angle=swiftshader"])
    for fmt, (w, h) in [("16x9", (480, 270)), ("9x16", (270, 480))]:
        images = {}
        errors = []
        for name, native in scenes.items():
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/assets/config.json", lambda r: r.fulfill(json={"scene": "assets/scene.json", "audio": None}))
            page.route("**/assets/scene.json", lambda r: r.fulfill(json=native))
            page.goto(url + "?aspect=" + fmt + "&headless=1&res=640", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("document.documentElement.dataset.ready === 'true'", timeout=60000)
            for label, t in [("early", 0.1), ("late", 1.5)]:
                page.evaluate("async t=>await window.__promo.seek(t)", t)
                images[name, label] = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
            ctx.close()

        def diff(a, b):
            return ImageChops.difference(a, b).getbbox() is not None

        result = {
            "format": fmt,
            "portrait_mask": diff(images["layers.image", "late"], images["layers.image-portrait", "late"]),
            "ink_reveal": diff(images["layers.image-ink", "early"], images["layers.image-ink", "late"]),
            "title_appears": diff(images["layers.text-title", "early"], images["layers.text-title", "late"]),
            "errors": errors,
        }
        images["layers.text-title", "late"].save(OUT / f"variant-title-{fmt}.png")
        report.append(result)
    browser.close()
(OUT / "variants-visual.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
if not all(r["portrait_mask"] and r["ink_reveal"] and r["title_appears"] and not r["errors"] for r in report):
    raise SystemExit("variant check failed")

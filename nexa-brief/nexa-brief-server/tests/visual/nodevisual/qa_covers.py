import os
import base64
import io
import json
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageStat
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path.cwd()))
from src.core.agente.designs.sovereign_components import materialize, SCHEMA_ID

OUT = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa"))
OUT.mkdir(parents=True, exist_ok=True)


def uri(bg, fg):
    im = Image.new("RGB", (400, 400), bg)
    d = ImageDraw.Draw(im)
    d.ellipse((30, 40, 360, 370), fill=fg)
    b = io.BytesIO()
    im.save(b, format="PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


images = {"a": uri("#304fb0", "#92c5ef"), "b": uri("#b43a25", "#ead188"), "wave": uri("#338899", "#9feeee")}
options = {
    "cover-pillar": {"color": "#222233", "edge": "#556677"},
    "cover-cloth": {"color": "#883355"},
    "cover-flag": {"cloth": {"stripes": ["#224499", "#f4f2e8"]}},
    "cover-waves": {"asset": "wave"},
}


def scene(kind):
    comp = {
        "component_schema": SCHEMA_ID,
        "engine": "sovereign",
        "duration": 8,
        "assets": {"a": "new-a", "b": "new-b", "wave": "new-wave"},
        "finish": {"component": "sovereign-reel.finish.clean", "data": {}},
        "shots": [
            {
                "id": "one",
                "t0": 0,
                "t1": 4.5,
                "layers": [{"component": "sovereign-reel.layers.image", "data": {"asset": "a", "fit": "cover"}}],
            },
            {
                "id": "two",
                "t0": 3.5,
                "t1": 8,
                "layers": [{"component": "sovereign-reel.layers.image", "data": {"asset": "b", "fit": "cover"}}],
            },
        ],
        "transitions": [
            {
                "component": "sovereign-reel.transitions." + kind,
                "data": {"from": "one", "to": "two", "t0": 3.5, "t1": 4.5, **options[kind]},
            }
        ],
    }
    native = materialize(comp)
    native["assets"] = images
    return native


url = (
    os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/sovereign-reel/index.html"
)
report = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--enable-webgl", "--use-angle=swiftshader"])
    for fmt, (w, h) in [("16x9", (480, 270)), ("9x16", (270, 480))]:
        for kind in options:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            native = scene(kind)
            page.route("**/assets/config.json", lambda r: r.fulfill(json={"scene": "assets/scene.json", "audio": None}))
            page.route("**/assets/scene.json", lambda r: r.fulfill(json=native))
            page.goto(url + "?aspect=" + fmt + "&headless=1&res=640", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("document.documentElement.dataset.ready === 'true'", timeout=60000)
            frames = []
            for t in (3.4, 3.8, 3.999, 4.001, 4.6):
                page.evaluate("async t=>await window.__promo.seek(t)", t)
                frames.append(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))

            def mean(a, b):
                return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3

            change = mean(frames[0], frames[-1])
            motion = mean(frames[0], frames[1])
            switch = mean(frames[2], frames[3])
            report.append(
                {
                    "format": fmt,
                    "id": kind,
                    "before_after_difference": round(change, 3),
                    "cover_moves": round(motion, 3),
                    "switch_difference": round(switch, 3),
                    "errors": errors,
                }
            )
            ctx.close()
    browser.close()
(OUT / "covers-visual.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
if not all(
    r["before_after_difference"] > 2 and r["cover_moves"] > 0.5 and r["switch_difference"] < 3 and not r["errors"]
    for r in report
):
    raise SystemExit("cover check failed")

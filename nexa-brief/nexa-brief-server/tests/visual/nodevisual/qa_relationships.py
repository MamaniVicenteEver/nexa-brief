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


def uri(bg, fg):
    im = Image.new("RGBA", (400, 400), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((60, 75, 300, 330), fill=fg)
    d.ellipse((150, 100, 350, 300), fill="#f4d145")
    b = io.BytesIO()
    im.save(b, format="PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


assets = {"a": uri("#2555bb", "#a82222"), "b": uri("#b55b21", "#1d8b5d")}
prefix = "sovereign-reel."


def layer(kind, data):
    return {"component": prefix + kind, "data": data}


def make(kind):
    root = {
        "component_schema": SCHEMA_ID,
        "engine": "sovereign",
        "duration": 3,
        "assets": {"a": "image-a", "b": "image-b"},
        "finish": layer("finish.clean", {}),
        "shots": [],
    }
    base = layer("layers.solid", {"color": "#e3dbc8"})
    shot = {"id": "main", "t0": 0, "t1": 3, "layers": [base]}
    if kind == "quad":
        shot["layers"].append(
            layer("layers.quad", {"asset": "a", "corners": [[-3, -2], [3, -1.6], [2.7, 2], [-2.5, 2.2]]})
        )
    elif kind == "quad-frame":
        shot["layers"] += [
            layer("layers.image", {"id": "frame", "asset": "a", "fit": "rect", "w": 8, "h": 6}),
            layer(
                "layers.quad-frame",
                {"asset": "b", "parent": "frame", "rel": [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]},
            ),
        ]
    elif kind == "flag":
        shot["layers"].append(
            layer(
                "layers.flag",
                {"cloth": {"stripes": ["#1849b5", "#f3eddb"]}, "w": 6, "h": 4, "x": -3, "y": -2, "pole": {"length": 0}},
            )
        )
    elif kind == "pillar":
        shot["layers"].append(layer("layers.pillar", {"color": "#483129", "w": 4, "h": 8, "fixed": True}))
    elif kind == "portal":
        source = {
            "id": "source",
            "t0": 0,
            "t1": 3,
            "layers": [
                layer("layers.solid", {"color": "#661122"}),
                layer("layers.image", {"asset": "b", "fit": "contain"}),
            ],
        }
        root["shots"].append(source)
        shot["layers"].append(layer("layers.portal", {"shot": "source", "w": 5, "h": 3, "fixed": True}))
    elif kind == "parallax":
        shot["layers"].append(layer("layers.image", {"asset": "a", "fit": "rect", "w": 6, "h": 6, "depth": 0.5}))
        shot["camera_components"] = [layer("camera.parallax", {"keys": [{"t": 0, "x": -1}, {"t": 2, "x": 1}]})]
    elif kind == "shake":
        shot["layers"].append(layer("layers.image", {"asset": "a", "fit": "rect", "w": 6, "h": 6}))
        shot["camera_components"] = [layer("camera.shake", {"events": [{"at": 1, "amp": 0.4, "dur": 1, "freq": 8}]})]
    root["shots"].append(shot)
    native = materialize(root)
    native["assets"] = assets
    return native


url = (
    os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/sovereign-reel/index.html"
)
report = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--enable-webgl", "--use-angle=swiftshader"])
    for fmt, (w, h) in [("16x9", (480, 270)), ("9x16", (270, 480))]:
        for kind in ("quad", "quad-frame", "portal", "parallax", "shake", "flag", "pillar"):
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            native = make(kind)
            page.route("**/assets/config.json", lambda r: r.fulfill(json={"scene": "assets/scene.json", "audio": None}))
            page.route("**/assets/scene.json", lambda r: r.fulfill(json=native))
            page.goto(url + "?aspect=" + fmt + "&headless=1&res=640", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("document.documentElement.dataset.ready === 'true'", timeout=60000)
            if kind in ("quad", "quad-frame", "portal", "flag", "pillar"):
                native_type = kind if kind in ("flag", "pillar", "portal") else "quad"
                page.evaluate(
                    """kind=>{const s=window.__sovereign.scene.shots.find(x=>x.id==='main');s.layers.find(x=>x.type===kind).enabled=false;}""",
                    native_type,
                )
                t1 = t2 = 1
            else:
                t1, t2 = (0, 2) if kind == "parallax" else (0.5, 1.3)
            page.evaluate("async t=>await window.__promo.seek(t)", t1)
            first = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
            if kind in ("quad", "quad-frame", "portal", "flag", "pillar"):
                page.evaluate(
                    """kind=>{const s=window.__sovereign.scene.shots.find(x=>x.id==='main');s.layers.find(x=>x.type===kind).enabled=true;}""",
                    native_type,
                )
            page.evaluate("async t=>await window.__promo.seek(t)", t2)
            second = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
            changed = ImageChops.difference(first, second).getbbox() is not None
            second.save(OUT / f"relationship-{kind}-{fmt}.png")
            report.append({"format": fmt, "id": kind, "visible_or_moves": changed, "errors": errors})
            ctx.close()
    browser.close()
(OUT / "relationships-visual.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
if not all(row["visible_or_moves"] and not row["errors"] for row in report):
    raise SystemExit("relationship check failed")

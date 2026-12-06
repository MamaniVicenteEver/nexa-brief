import os
import json
import io
import sys
import base64
from pathlib import Path
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path.cwd()))
from src.core.agente.designs.sovereign_components import materialize, SCHEMA_ID

OUT = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa"))
OUT.mkdir(parents=True, exist_ok=True)
ROOT = (
    ""
    + os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/"
)


def image_uri(color):
    image = Image.new("RGBA", (200, 150), color)
    b = io.BytesIO()
    image.save(b, format="PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


scene = materialize(
    {
        "component_schema": SCHEMA_ID,
        "engine": "sovereign",
        "duration": 8,
        "assets": {"img_a": "a", "img_b": "b"},
        "finish": {"component": "sovereign-reel.finish.clean", "data": {}},
        "shots": [
            {
                "id": "a",
                "t0": 0,
                "t1": 4.5,
                "layers": [
                    {"component": "sovereign-reel.layers.solid", "data": {"color": "#334455"}},
                    {"component": "sovereign-reel.layers.image", "data": {"asset": "img_a", "fit": "contain"}},
                ],
            },
            {
                "id": "b",
                "t0": 3.5,
                "t1": 8,
                "layers": [
                    {"component": "sovereign-reel.layers.solid", "data": {"color": "#335522"}},
                    {"component": "sovereign-reel.layers.image", "data": {"asset": "img_b", "fit": "contain"}},
                ],
            },
        ],
        "transitions": [
            {
                "component": "sovereign-reel.transitions.crossfade",
                "data": {"from": "a", "to": "b", "t0": 3.5, "t1": 4.5},
            }
        ],
        "lyrics": {
            "mode": "word",
            "style": {"color": "#ffffff", "highlight_color": "#ffdd00"},
            "segments": [
                {
                    "start": 0.5,
                    "end": 3.5,
                    "text": "Un nuevo día / para todos",
                    "words": [
                        {"start": 0.5, "end": 1.2, "word": "Un"},
                        {"start": 1.2, "end": 2.0, "word": "nuevo"},
                        {"start": 2.0, "end": 2.5, "word": "día"},
                        {"start": 2.5, "end": 3.0, "word": "/"},
                        {"start": 3.0, "end": 3.2, "word": "para"},
                        {"start": 3.2, "end": 3.5, "word": "todos"},
                    ],
                },
                {
                    "start": 3.5,
                    "end": 6.0,
                    "text": "Seguimos adelante",
                    "words": [
                        {"start": 3.5, "end": 4.5, "word": "Seguimos"},
                        {"start": 4.5, "end": 6.0, "word": "adelante"},
                    ],
                },
            ],
        },
    }
)
scene["assets"] = {"img_a": image_uri((30, 80, 180, 180)), "img_b": image_uri((180, 60, 40, 255))}
report = {"demo": [], "lyrics": []}
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--enable-webgl", "--use-angle=swiftshader"])
    for fmt, size in [("16x9", (480, 270)), ("9x16", (270, 480))]:
        context = browser.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route(
            "**/assets/config.json", lambda route: route.fulfill(json={"scene": "assets/scene.json", "audio": None})
        )
        page.route("**/assets/scene.json", lambda route: route.fulfill(json=scene))
        page.goto(
            ROOT + "sovereign-reel/index.html?aspect=" + fmt + "&headless=1",
            wait_until="domcontentloaded",
            timeout=60000,
        )
        page.wait_for_function("document.documentElement.dataset.ready === 'true'", timeout=60000)
        samples = {}
        for label, t in [
            ("blank", 0.2),
            ("word1", 0.8),
            ("word2", 1.4),
            ("word3", 2.2),
            ("boundary", 3.5),
            ("later", 4.8),
            ("word1_again", 0.8),
        ]:
            page.evaluate("(t) => window.__promo.seek(t)", t)
            data = page.screenshot()
            samples[label] = Image.open(io.BytesIO(data)).convert("RGB")
            if label in ("word1", "word2", "boundary", "later"):
                (OUT / f"lyrics-{fmt}-{label}.png").write_bytes(data)
        changes = {
            key: ImageChops.difference(samples[a], samples[b]).getbbox() is not None
            for key, a, b in [
                ("visible", "blank", "word1"),
                ("highlight_moves", "word1", "word2"),
                ("next_word", "word2", "word3"),
                ("next_line", "word3", "later"),
            ]
        }
        stable = ImageChops.difference(samples["word1"], samples["word1_again"]).getbbox() is None
        counts = []
        for name in ("word1", "word2"):
            counts.append(sum(1 for r, g, b in samples[name].getdata() if r > 170 and g > 130 and b < 100))
        layer_count = page.evaluate(
            "window.__sovereign.scene.shots.reduce((n,s)=>n+s.layers.filter(l=>l.lyricWords).length,0)"
        )
        # Seek repeatedly; the renderer updates the existing texture rather than allocating a texture per word.
        bounded = page.evaluate(
            """() => { const r=window.__sovereign.renderer; const layers=r.scene.shots.flatMap(s=>s.layers).filter(l=>l.lyricWords); const first=layers.map(l=>r.states.get(l._key).tex); for(let i=0;i<40;i++) r.frame((i%20)/4); return first.every((t,i)=>t===r.states.get(layers[i]._key).tex); }"""
        )
        report["lyrics"].append(
            {
                "format": fmt,
                "changes": changes,
                "repeat_after_backward_seek": stable,
                "yellow_pixels": counts,
                "texture_reused": bounded,
                "layers": layer_count,
                "errors": errors[:],
            }
        )
        context.close()
    browser.close()
(OUT / "lyrics-visual-improved.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps(report, ensure_ascii=False, indent=2))
if not all(
    all(x["changes"].values())
    and x["repeat_after_backward_seek"]
    and x["texture_reused"]
    and all(v > 0 for v in x["yellow_pixels"])
    and not x["errors"]
    for x in report["lyrics"]
):
    raise SystemExit("lyrics visual check failed")

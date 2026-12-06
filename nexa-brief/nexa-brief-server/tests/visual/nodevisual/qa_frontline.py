import os
import copy
import io
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path.cwd()))
from src.core.agente.designs import frontline_components as components
from src.core.agente.designs.frontline_scene import ScenePlan, story

OUT = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa"))
OUT.mkdir(parents=True, exist_ok=True)
source = OUT / "frontline-fixture"
(source / "media").mkdir(parents=True, exist_ok=True)
for ident, bg, fg in [("arc-photo-a", "#2456a3", "#d9e6f4"), ("arc-photo-b", "#b45f28", "#fbdf96")]:
    image = Image.new("RGB", (400, 400), bg)
    ImageDraw.Draw(image).ellipse((70, 60, 330, 340), fill=fg)
    image.save(source / "media" / f"{ident}.jpg")
shots = [
    {
        "type": "archive",
        "seconds": 15,
        "image": "arc-photo-a" if i % 2 == 0 else "arc-photo-b",
        "title": "NUEVA HISTORIA",
    }
    for i in range(7)
]
shots.append({"type": "finale", "seconds": 15, "image": "arc-photo-b", "title": "FINAL NUEVO"})
plan = ScenePlan.model_validate({"shots": shots, "narration": False})
base = story(
    plan, video_id="qa-frontline", title="Proyecto nuevo", locale="es-419", audio=None, film={}, country_ids={}
)
compiler = Path.cwd() / "src/templates/node_visual/frontline-briefing/_engine/kit/build_scene.py"
work = OUT / "frontline-generated"
work.mkdir(exist_ok=True)
media = work / "media"
if not media.exists():
    media.symlink_to(source / "media", target_is_directory=True)
variants = {}
for kind in components.DEFAULT_DURATIONS:
    effects = {
        "finish": {"component": components.PREFIX + "finish.clean", "data": {}},
        "transitions": [{"component": components.PREFIX + "transitions." + kind, "data": {"shot_index": 1, "dur": 1}}],
    }
    spec = components.apply_to_story(copy.deepcopy(base), plan, effects)
    path = work / "story.json"
    path.write_text(json.dumps(spec))
    subprocess.run([sys.executable, "-B", str(compiler), str(path)], check=True, capture_output=True)
    scene = components.apply_to_compiled(json.loads((work / "scene.json").read_text()), effects)
    scene["shots"] = scene["shots"][:2]
    scene["duration"] = 30
    scene["captions"] = None
    variants[kind] = scene
ROOT = (
    os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/frontline-briefing/index.html"
)
report = {"transitions": [], "looks": []}
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--enable-webgl", "--use-angle=swiftshader"])
    for fmt, (w, h) in [("16x9", (480, 270)), ("9x16", (270, 480))]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/assets/config.json", lambda r: r.fulfill(json={"scene": "assets/scene.json", "audio": None}))
        page.route("**/assets/scene.json", lambda r: r.fulfill(json=variants["crossfade"]))
        for ident in ("arc-photo-a", "arc-photo-b"):
            payload = (source / "media" / f"{ident}.jpg").read_bytes()
            page.route(
                "**/assets/media/" + ident + ".jpg",
                lambda r, _request, payload=payload: r.fulfill(status=200, content_type="image/jpeg", body=payload),
            )
        page.goto(ROOT + "?aspect=" + fmt + "&headless=1&mute=1&res=640", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_function("document.documentElement.dataset.ready === 'true'", timeout=90000)
        missing = page.evaluate("window.__promo.missingAssets()")
        warnings = page.evaluate("window.__frontline.warnings")
        if missing or warnings or errors:
            raise RuntimeError(str({"missing": missing, "warnings": warnings, "errors": errors}))
        page.evaluate("window.__frontline.scene.transitions=[]")

        def shot(t):
            page.evaluate("(t)=>window.__promo.seek(t)", t)
            return Image.open(io.BytesIO(page.screenshot())).convert("RGB")

        cut = shot(15)
        before = shot(14.3)
        after = shot(15.7)
        images_change = ImageChops.difference(before, after).getbbox() is not None
        for kind, native in variants.items():
            actual = page.evaluate(
                """async raw => { const {compileScene}=await import('/api/v1/explainer/files/bundled/node_visual/frontline-briefing/_engine/core/engine.js'); const r=window.__frontline; const compiled=compileScene(raw,r.engine.presets); r.scene.transitions=compiled.transitions; return compiled.transitions.map(t=>({type:t.type,start:t.start,end:t.end})); }""",
                native,
            )
            mid = shot(15)
            active = actual[0] if actual else None
            changed = ImageChops.difference(cut, mid).getbbox() is not None
            report["transitions"].append(
                {
                    "format": fmt,
                    "id": kind,
                    "active": active,
                    "changes_midpoint": changed,
                    "sources_differ": images_change,
                    "errors": errors[:],
                }
            )
        page.evaluate("window.__frontline.scene.transitions=[]")
        clean_frames = None
        for look in components.LOOKS:
            page.evaluate(
                """look => {const r=window.__frontline;r.engine.baseLook={...r.engine.presets.looks[look],look};}""",
                look,
            )
            one, two = shot(5), shot(20)
            if clean_frames is None:
                clean_frames = (one, two)
            changed = [
                ImageChops.difference(frame, reference).getbbox() is not None
                for frame, reference in zip((one, two), clean_frames)
            ]
            labels = page.evaluate(
                "window.__frontline.engine.worlds.slice(0,2).every(w=>w.layers.some(l=>l.def.type==='label' && l.def.text==='NUEVA HISTORIA' && l.obj.visible))"
            )
            report["looks"].append(
                {
                    "format": fmt,
                    "id": look,
                    "label_visible": labels,
                    "different_from_clean": changed,
                    "one": one.getpixel((w // 2, h // 2)),
                    "two": two.getpixel((w // 2, h // 2)),
                    "sources_differ": ImageChops.difference(one, two).getbbox() is not None,
                    "errors": errors[:],
                }
            )
        ctx.close()
    browser.close()
(OUT / "frontline-effects-visual.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
if not all(
    r["active"] and r["changes_midpoint"] and r["sources_differ"] and not r["errors"] for r in report["transitions"]
):
    raise SystemExit("transition check failed")
if not all(
    r["sources_differ"]
    and r["label_visible"]
    and (r["id"] == "clean" or all(r["different_from_clean"]))
    and not r["errors"]
    for r in report["looks"]
):
    raise SystemExit("look check failed")

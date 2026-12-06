import os
import io
import json
import re
from pathlib import Path
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

OUT = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa"))
OUT.mkdir(parents=True, exist_ok=True)
ROOT = OUT / "video-pilot"
assets = ROOT / "assets"
scene = json.loads((assets / "scene.json").read_text())
config = json.loads((assets / "config.json").read_text())
url = (
    os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/sovereign-reel/index.html"
)
report = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True,
        args=[
            "--no-sandbox",
            "--enable-webgl",
            "--use-angle=swiftshader",
            "--autoplay-policy=no-user-gesture-required",
        ],
    )
    for fmt, (w, h) in [("16x9", (480, 270)), ("9x16", (270, 480))]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def respond(route, request):
            name = request.url.split("?", 1)[0].split("/assets/", 1)[1]
            if name == "scene.json":
                return route.fulfill(json=scene)
            if name == "config.json":
                return route.fulfill(json=config)
            if name.startswith("media/") or name.startswith("music-"):
                path = assets / name
                if not path.is_file():
                    return route.fulfill(status=404)
                body = path.read_bytes()
                headers = {"Accept-Ranges": "bytes"}
                mime = "video/mp4" if name.endswith(".mp4") else "audio/mpeg" if name.endswith(".mp3") else "image/jpeg"
                match = re.fullmatch(r"bytes=(\d+)-(\d*)", request.headers.get("range", ""))
                if match:
                    start = int(match[1])
                    end = min(len(body) - 1, int(match[2])) if match[2] else len(body) - 1
                    headers["Content-Range"] = f"bytes {start}-{end}/{len(body)}"
                    return route.fulfill(status=206, headers=headers, content_type=mime, body=body[start : end + 1])
                return route.fulfill(status=200, headers=headers, content_type=mime, body=body)
            return route.fulfill(status=404)

        page.route("**/assets/**", respond)
        page.goto(
            url + "?aspect=" + fmt + "&controls=1&headless=1&res=640", wait_until="domcontentloaded", timeout=60000
        )
        try:
            page.wait_for_function("document.documentElement.dataset.ready === 'true'", timeout=60000)
        except Exception:
            print(json.dumps({"format": fmt, "status": page.locator("#status").inner_text(), "errors": errors}))
            raise
        state_js = """() => {const r=window.__sovereign.renderer;const l=r.scene.shots[0].layers.find(x=>x.video);const s=r.states.get(l._key);return {video:s.video.currentTime, muted:s.video.muted, loaded:s.video.readyState, asset:l.asset}}"""
        page.evaluate(
            """() => { const r=window.__sovereign.renderer;const l=r.scene.shots[0].layers.find(x=>x.video);window._qaVideoTexture=r.states.get(l._key).tex; }"""
        )
        samples = []
        states = []
        for t in [0.1, 1.0, 2.0, 1.0, 3.2, 5.5]:
            page.evaluate("async t=>await window.__promo.seek(t)", t)
            samples.append(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))
            states.append(page.evaluate(state_js))
        repeat = ImageChops.difference(samples[1], samples[3]).getbbox() is None
        moves = ImageChops.difference(samples[1], samples[2]).getbbox() is not None
        before_after = (
            ImageChops.difference(samples[0], samples[1]).getbbox() is not None
            and ImageChops.difference(samples[1], samples[4]).getbbox() is not None
            and ImageChops.difference(samples[0], samples[4]).getbbox() is None
        )
        timing = abs(states[1]["video"] - 1.1) < 0.03 and abs(states[2]["video"] - 2.1) < 0.03
        texture_reused = page.evaluate(
            """() => {const r=window.__sovereign.renderer;const l=r.scene.shots[0].layers.find(x=>x.video);return window._qaVideoTexture===r.states.get(l._key).tex}"""
        )
        page.evaluate("async()=>{await window.__promo.seek(1);await window.__promo.play()}")
        page.wait_for_timeout(900)
        page.evaluate("async()=>await window.__promo.pause()")
        paused = page.evaluate(
            """() => ({clock:window.__sovereign.time,audio:document.querySelector('audio').currentTime,paused:document.querySelector('audio').paused})"""
        )
        sync = paused["paused"] and abs(paused["clock"] - paused["audio"]) < 0.15 and paused["clock"] > 1.3
        page.evaluate("window.postMessage({type:'nexa-template-seek',time:2},'*')")
        page.wait_for_function(
            "Math.abs(document.querySelector('audio').currentTime-2)<0.05 && Math.abs(window.__sovereign.time-2)<0.05",
            timeout=10000,
        )
        page.wait_for_function(
            "(() => {const r=window.__sovereign.renderer,l=r.scene.shots[0].layers.find(x=>x.video);return Math.abs(r.states.get(l._key).video.currentTime-2.1)<0.04})()",
            timeout=10000,
        )
        page.evaluate("window.postMessage({type:'nexa-template-seek',time:1},'*')")
        page.wait_for_function(
            "Math.abs(document.querySelector('audio').currentTime-1)<0.05 && Math.abs(window.__sovereign.time-1)<0.05",
            timeout=10000,
        )
        page.wait_for_function(
            "(() => {const r=window.__sovereign.renderer,l=r.scene.shots[0].layers.find(x=>x.video);return Math.abs(r.states.get(l._key).video.currentTime-1.1)<0.04})()",
            timeout=10000,
        )
        samples[1].save(OUT / f"video-pilot-{fmt}-1.png")
        samples[5].save(OUT / f"video-pilot-{fmt}-lyrics.png")
        report.append(
            {
                "format": fmt,
                "repeated_frame_equal": repeat,
                "clip_moves": moves,
                "clip_entry_exit": before_after,
                "clip_timing": timing,
                "video_muted": states[1]["muted"],
                "texture_reused": texture_reused,
                "audio_pause_sync": sync,
                "pause": paused,
                "errors": errors,
            }
        )
        ctx.close()
    browser.close()
(OUT / "video-pilot-visual.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
if not all(
    all(
        r[k]
        for k in [
            "repeated_frame_equal",
            "clip_moves",
            "clip_entry_exit",
            "clip_timing",
            "video_muted",
            "texture_reused",
            "audio_pause_sync",
        ]
    )
    and not r["errors"]
    for r in report
):
    raise SystemExit("video pilot failed")

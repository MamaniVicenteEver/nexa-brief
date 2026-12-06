import os
import subprocess
import json
import io
from pathlib import Path
from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

OUT = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa"))
OUT.mkdir(parents=True, exist_ok=True)
ROOT = (
    os.environ.get("NODEVISUAL_QA_BASE", "http://127.0.0.1:8002").rstrip("/")
    + "/api/v1/explainer/files/bundled/node_visual/sovereign-reel/index.html"
)
parts = ["core/assets.js", "core/renderer.js", "layers/basic.js", "player.js"]
old = {
    x: subprocess.check_output(
        ["git", "show", "e20b08ea:nexa-brief/nexa-brief-server/src/templates/node_visual/sovereign-reel/_engine/" + x]
    )
    for x in parts
}
report = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--enable-webgl", "--use-angle=swiftshader"])
    for fmt, (w, h) in [("16x9", (480, 270)), ("9x16", (270, 480))]:
        images = {}
        for mode in ("original", "candidate"):
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            replaced = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            if mode == "original":

                def route_handler(route):
                    path = route.request.url.split("?")[0]
                    for key, content in old.items():
                        if path.endswith("/_engine/" + key):
                            replaced.append(key)
                            route.fulfill(status=200, content_type="text/javascript", body=content)
                            return
                    route.continue_()

                page.route("**/*", route_handler)
            page.goto(ROOT + "?aspect=" + fmt + "&headless=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("document.documentElement.dataset.ready === 'true'", timeout=60000)
            for label, t in [("1", 1), ("8", 8), ("transition", 3.1), ("end", 57.6)]:
                page.evaluate("(t) => window.__promo.seek(t)", t)
                images[mode, label] = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
            if errors:
                raise RuntimeError(str(errors))
            if mode == "original" and set(replaced) != set(parts):
                raise RuntimeError("old files missing: " + str(replaced))
            ctx.close()
        for label in ("1", "8", "transition", "end"):
            diff = ImageChops.difference(images["original", label], images["candidate", label])
            report.append(
                {
                    "format": fmt,
                    "frame": label,
                    "equal": diff.getbbox() is None,
                    "mean": sum(ImageStat.Stat(diff).mean) / 3,
                }
            )
    browser.close()
(OUT / "demo-after-video-ab.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
if not all(row["mean"] < 0.0001 for row in report):
    raise SystemExit("comparison failed")

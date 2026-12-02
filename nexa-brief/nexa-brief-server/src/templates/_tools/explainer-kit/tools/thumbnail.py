#!/usr/bin/env python3
"""thumbnail.py · miniatura a partir de la intro del diseño o common.tabloid.

La miniatura es una captura del componente de intro armado (no una imagen aparte): así lo que se
ve en el feed y lo que abre el video son lo mismo. Captura 1280×720 o una portada móvil dedicada de 1080×1920, JPEG.

Uso (desde nexa-brief-server/; lo llama el backend, src/core/explainer/thumbnails.py):
  .venv/bin/python src/templates/_tools/explainer-kit/tools/thumbnail.py OUT.jpg \
      --design binary --component common.tabloid --params '{"text": "…", "src": "/nodetech/<id>/assets/media/x.jpg"}' [--orientation 9x16] [--t 3]
Las imágenes del componente van con ruta absoluta desde src/templates/ ("/<carpeta>/<id>/assets/media/…").
"""
from __future__ import annotations

import argparse
import asyncio
import io
import json
import pathlib
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import shoot  # noqa: E402
from PIL import Image  # noqa: E402

KIT = pathlib.Path(__file__).resolve().parents[1]
DUR = 6.0


# Control de calidad: desde el segundo pedido se prueban momentos cada 0,2 s hasta 1,2 s después y se
# toma el primero quieto (casi sin cambio en 0,1 s) y con contenido. Así una intro que todavía está
# escribiendo el texto o entrando (Periódico, Pop…) no queda a medio armar en la miniatura.
_STEP, _SPAN, _PROBE = 0.2, 1.2, 0.1
_STILL = 1.2          # cambio medio de brillo (0–255) por debajo del cual el cuadro está quieto
_MIN_CONTRAST = 6.0   # por debajo: cuadro casi liso (negro, fundido)


async def _gray(page, at: float) -> Image.Image:
    await page.evaluate(f"window.__promo.seek({at})")
    png = await page.screenshot(type="png")
    return Image.open(io.BytesIO(png)).convert("L").resize((160, 90))


async def stable_moment(page, t: float) -> float:
    from PIL import ImageChops, ImageStat

    best, best_motion = t, None
    max_contrast = 0.0
    k = 0
    while k * _STEP <= _SPAN + 1e-6 and t + k * _STEP + _PROBE < DUR:
        at = t + k * _STEP
        a, b = await _gray(page, at), await _gray(page, at + _PROBE)
        motion = ImageStat.Stat(ImageChops.difference(a, b)).mean[0]
        k += 1
        contrast = ImageStat.Stat(a).stddev[0]
        max_contrast = max(max_contrast, contrast)
        if contrast < _MIN_CONTRAST:
            continue
        if motion < _STILL:
            return at
        if best_motion is None or motion < best_motion:
            best, best_motion = at, motion
    if max_contrast < 1.0:
        raise ValueError("La miniatura no contiene imagen visible")
    return best


def _capture_media(params: dict) -> dict:
    """Use portable public keys for files inside registered bundled demos."""
    from src.config.content_paths import content_key

    result = dict(params)
    for key in ("src", "srcAfter", "poster"):
        value = result.get(key)
        if not isinstance(value, str):
            continue
        parsed = urllib.parse.urlsplit(value)
        if parsed.scheme or parsed.netloc or not parsed.path.startswith("/"):
            continue
        candidate = (shoot.SANDBOX / urllib.parse.unquote(parsed.path).lstrip("/")).resolve()
        if not candidate.is_file() or not candidate.is_relative_to(shoot.SANDBOX.resolve()):
            continue
        try:
            public = content_key(candidate)
        except ValueError:
            continue
        result[key] = urllib.parse.urlunsplit(("", "", "/" + public, parsed.query, parsed.fragment))
    return result


async def capture(out: pathlib.Path, design: str, component: str, params: dict, t: float, orientation: str) -> list[str]:
    from playwright.async_api import async_playwright
    width, height = (1280, 720) if orientation == "16x9" else (1080, 1920)
    # Imperio ya tiene aperturas móviles nativas: A conserva el mundo y B su foto.
    if orientation == "9x16" and component != "common.tabloid" and design != "imperio":
        # A dedicated cover layout preserves the selected wording and photograph
        # while keeping them readable inside feed/profile crops. The opening is unchanged.
        title = params.get("textPortrait") or params.get("text") or params.get("title")
        if title:
            focus = params.get("focus")
            if not isinstance(focus, list) or len(focus) != 3:
                focus = [0.5, 0.4, 0.12]
            params = {"text": title, "accent": params.get("highlight") or params.get("accent") or "",
                      "src": params.get("poster") or params.get("src") or "", "focus": focus,
                      "palette": "brand"}
            component = "common.tabloid"
    params = _capture_media(params)
    still_video = component == "common.tabloid" and bool(params.get("video"))
    if still_video and not (params.get("poster") or params.get("src")):
        raise ValueError("common.tabloid con video necesita poster (o src) para la miniatura C")
    if still_video:
        # La miniatura usa el poster en t=0, sin esperar a decodificar el clip.
        params = {**params, "video": ""}
        t = 0.0
    srv = shoot.serve(shoot.SANDBOX)
    q = {"d": design, "c": component, "p": json.dumps(params, ensure_ascii=False), "paused": "1", "dur": str(DUR), "solo": "1"}
    if component == "common.tabloid":
        # Some designs do not include this common component in their own scripts.
        q["js"] = ["../designs/common/logo.js", "../designs/common/tabloid.js"]
    if orientation == "9x16":
        q["coverSafe"] = "1"
    if still_video:
        q["tabloidStill"] = "1"
    url = f"http://127.0.0.1:{srv.server_port}/{KIT.relative_to(shoot.SANDBOX).as_posix()}/showcase/stage.html?" + urllib.parse.urlencode(q, doseq=True)
    errors: list[str] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=shoot.CHROMIUM)
            page = await browser.new_page(viewport={"width": width, "height": height})
            page.on("pageerror", lambda e: errors.append(str(e)))
            if component == "common.tabloid":
                async def local_only(route):
                    if urllib.parse.urlparse(route.request.url).hostname in {"127.0.0.1", "localhost"}:
                        await route.continue_()
                    else:
                        await route.abort()
                await page.route("**/*", local_only)
            await page.goto(url, wait_until="domcontentloaded", timeout=120000)
            await page.wait_for_function("window.__promo", timeout=60000)
            await page.wait_for_function("component => !!window.Kit?.registry?.has(component)", arg=component, timeout=5000)
            sources = [params[k] for k in ("src", "srcAfter", "poster") if isinstance(params.get(k), str) and params[k]]
            await page.evaluate("""async sources => {
                await Promise.all(sources.map(src => new Promise((resolve, reject) => {
                    const image = new Image();
                    image.onload = () => image.naturalWidth ? resolve() : reject(new Error(`Foto vacía: ${src}`));
                    image.onerror = () => reject(new Error(`No se pudo cargar la foto: ${src}`));
                    image.src = src;
                })));
            }""", sources)
            await page.evaluate(f"window.__promo.seek({t})")
            await page.evaluate("window.__tabloidFontReady || Promise.resolve()")
            await page.evaluate("document.fonts.ready")
            await page.evaluate("""async () => {
                await Promise.all(Array.from(document.images, async image => {
                    if (!image.src) return;
                    await image.decode();
                    if (!image.naturalWidth) throw new Error(`No se pudo decodificar la foto: ${image.src}`);
                }));
            }""")
            chosen = await stable_moment(page, t)
            await page.evaluate(f"window.__promo.seek({chosen})")
            png = await page.screenshot(type="png")
            await browser.close()
    finally:
        srv.shutdown()
        srv.server_close()
    print(f"· cuadro elegido: {chosen:.2f} s (pedido {t:.2f} s)")
    out.parent.mkdir(parents=True, exist_ok=True)
    image = Image.open(io.BytesIO(png)).convert("RGB")
    if orientation == "9x16" and component != "common.tabloid" and design != "imperio":
        # Other design intros do not have a cover-specific layout. Preserve every
        # element within the centered square instead of letting a feed crop cut it.
        from PIL import ImageOps

        content = ImageOps.contain(image, (round(width*.88), round(width*.88)))
        canvas = Image.new("RGB", image.size, image.getpixel((0, height-1)))
        canvas.paste(content, ((width-content.width)//2, (height-content.height)//2))
        image = canvas
    image.save(out, "JPEG", quality=90, optimize=True)   # YouTube: ≤ 2 MB
    image.save(out.with_suffix(".webp"), "WEBP", quality=80, method=6)   # copia liviana para la web
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--design", required=True)
    ap.add_argument("--component", required=True)
    ap.add_argument("--params", default="{}")
    ap.add_argument("--orientation", choices=("16x9", "9x16"), default="16x9",
                    help="captura horizontal (por defecto) o vertical")
    # 4,5 s: las intros con sello o texto tipeado (acuarela, periódico…) terminan de revelarse después de los 3 s
    ap.add_argument("--t", type=float, default=4.5, help="segundo del componente (ya armado)")
    a = ap.parse_args()
    width, height = (1280, 720) if a.orientation == "16x9" else (1080, 1920)
    errors = asyncio.run(capture(a.out, a.design, a.component, json.loads(a.params), a.t, a.orientation))
    for e in errors:
        print(f"⚠ {e[:300]}", file=sys.stderr)
    print(f"✓ {a.out} ({width}×{height})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

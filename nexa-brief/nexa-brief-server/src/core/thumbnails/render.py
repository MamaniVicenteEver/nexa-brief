"""Render approved Canvas layers in an isolated Chromium page."""

from __future__ import annotations

import base64
import io
import mimetypes
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import urlsplit

from PIL import Image
from playwright.sync_api import Error as BrowserError, sync_playwright

from src.config.settings import settings
from src.core.thumbnails.catalog import KIT, resolve

_ORIGIN = "https://thumbnail.test"
_SLOTS = BoundedSemaphore(1)
_MAX_IMAGE_BYTES = 24 * 1024 * 1024


def _kit_asset(relative: str) -> Path:
    path = (KIT / relative).resolve()
    if not path.is_relative_to(KIT.resolve()) or not path.is_file():
        raise ValueError("Invalid thumbnail asset")
    return path


def render_png(recipe_id: str, inputs: dict | None = None, media: dict[str, Path] | None = None) -> bytes:
    recipe = resolve(recipe_id)
    if recipe.get("renderer") == "rough-tabloid":
        from .rough_tabloid import compose

        with compose(recipe, inputs or {}, media) as image, io.BytesIO() as output:
            image.save(output, "PNG")
            return output.getvalue()
    production = media is not None
    media = media or {}
    allowed = {
        "/render": _kit_asset("engine/render-stage.html"),
        "/engine/canvas-renderer.js": _kit_asset("engine/canvas-renderer.js"),
        "/engine/fonts.css": _kit_asset("engine/fonts.css"),
    }
    # These are checked-in font files, independent of the request payload.
    for font in (KIT / "assets/fonts").iterdir():
        if font.suffix.lower() in {".ttf", ".woff", ".woff2"} and font.is_file():
            allowed[f"/assets/fonts/{font.name}"] = font
    images = {}
    for key, relative in recipe["inputs"]["images"].items():
        if key not in media and production and key != "logo":
            continue
        source = media.get(key) or _kit_asset(relative)
        if source.stat().st_size > _MAX_IMAGE_BYTES:
            raise ValueError("Thumbnail image exceeds the size limit")
        path = f"/media/{len(images)}{source.suffix.lower()}"
        allowed[path] = source
        images[key] = _ORIGIN + path
    defaults = {**recipe["inputs"], "images": images}
    request_recipe = {**recipe, "inputs": defaults}
    data = {**(inputs or {}), "id": recipe["id"], "images": images}

    def route_request(route):
        url = urlsplit(route.request.url)
        path = allowed.get(url.path) if url.netloc == "thumbnail.test" else None
        if path is None:
            route.abort()
        else:
            route.fulfill(path=str(path), content_type=mimetypes.guess_type(path.name)[0])

    try:
        with _SLOTS, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=settings.playwright_chromium_executable_path or None,
                args=["--disable-dev-shm-usage"],
            )
            try:
                page = browser.new_page()
                page.route("**/*", route_request)
                page.goto(_ORIGIN + "/render", wait_until="load", timeout=10_000)
                page.wait_for_function("typeof window.nodeatlas?.render === 'function'", timeout=5_000)
                png = page.evaluate(
                    """async ({recipe, inputs}) => {
                        const canvas = await window.nodeatlas.render(recipe, inputs);
                        return canvas.toDataURL("image/png").split(",", 2)[1];
                    }""",
                    {"recipe": request_recipe, "inputs": data},
                )
                return base64.b64decode(png, validate=True)
            finally:
                browser.close()
    except BrowserError as exc:
        raise ValueError("Could not render the thumbnail component") from exc


def encode_image(png: bytes, *, preview: bool = False) -> bytes:
    with Image.open(io.BytesIO(png)) as original, io.BytesIO() as output:
        image = original.convert("RGB")
        if preview:
            image.thumbnail((640, 640), Image.Resampling.LANCZOS)
            image.save(output, "WEBP", quality=86, method=4)
        else:
            image = image.resize((1280, 720), Image.Resampling.LANCZOS)
            image.save(output, "JPEG", quality=92, optimize=True)
        return output.getvalue()

"""Revisión final de un video armado por el asistente.

Saca cuadros del video en el navegador (el mismo motor que se graba) y comprueba que ningún canvas ajeno
tape el HUD. Si el diseño publica por etapa (noticiero), la revisión deja el video esperando la publicación
de la IA; si no, lo deja listo. Nunca deja notas de «revisión pendiente»: o pasa, o falla con un motivo.

Corre en segundo plano (minutos), igual que la voz y la transcripción. Una revisión a la vez.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
from pathlib import Path

import structlog
from PIL import Image, ImageChops, ImageStat

from src.config.content_paths import content_key
from src.core.agente import catalog  # noqa: F401 - el catálogo decide la miniatura por diseño

logger = structlog.get_logger(__name__)

LOCAL_API_BASE_URL = os.environ.get("NEXA_LOCAL_API_URL", "http://127.0.0.1:8000")
POSTER_TIME = 6.0          # segundo del cuadro de portada
PIXEL_LEVEL = 32         # diferencia mínima por píxel para contarlo como cambiado (0-255)
PIXEL_SHARE = 0.001      # fracción de píxeles cambiados que se tolera (0,1 %)
HIDE_EXTERNAL_CANVASES = (
    "() => { for (const c of document.querySelectorAll('canvas')) {"
    " if (!c.closest('#stage')) c.style.visibility = 'hidden'; } }"
)


class ReviewError(Exception):
    """La revisión final encontró algo que impide seguir; el texto va al asistente."""


def frames_differ(first: bytes, second: bytes) -> bool:
    """¿Cambian píxeles entre dos capturas? Sirve para ver si algo se dibuja encima de otra cosa."""
    a = Image.open(io.BytesIO(first)).convert("RGB")
    b = Image.open(io.BytesIO(second)).convert("RGB")
    if a.size != b.size:
        return True
    changed = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > PIXEL_LEVEL else 0)
    return changed.histogram()[255] > PIXEL_SHARE * a.size[0] * a.size[1]


def sample_times(duration: float | None) -> list[float]:
    """Instantes que se revisan: la portada, la mitad y casi el final del video."""
    seconds = float(duration or 0)
    if seconds <= 0:
        return [POSTER_TIME]
    return sorted({POSTER_TIME, round(seconds / 2, 1), round(max(seconds - 8, POSTER_TIME + 1), 1)})


_LOCK: asyncio.Semaphore | None = None


def review_lock() -> asyncio.Semaphore:
    """Una revisión o una miniatura a la vez: cada una abre Chromium y el servidor tiene 4 núcleos."""
    global _LOCK
    if _LOCK is None:
        _LOCK = asyncio.Semaphore(1)
    return _LOCK


async def _wait_for_stable_frame(page) -> bytes:
    """Captura cuando dos tomas seguidas son iguales: el motor ya terminó de cargar mapa y textos."""
    previous = None
    for _ in range(6):
        await page.wait_for_timeout(2500)
        current_frames = await page.screenshot(type="png", timeout=300000)
        if previous is not None and not frames_differ(previous, current_frames):
            return current_frames
        previous = current_frames
    return previous


async def inspect_video(root: Path, sampled_times: list[float], prepare=None, *, strict: bool = False,
                  orientation: str = "16x9", selector: str = "#stage canvas") -> tuple[dict[float, bytes], list[float]]:
    """Cuadros del video en esos segundos y los segundos en los que algo tapa lo que se dibuja.

    `prepare` (solo para pruebas) recibe la página antes de la primera captura.
    """
    from playwright.async_api import async_playwright

    from src.config.settings import settings

    if orientation not in {"16x9", "9x16"}:
        raise ReviewError("unsupported review format")
    viewport = {"width": 1280, "height": 720} if orientation == "16x9" else {"width": 720, "height": 1280}

    video_url = f"{LOCAL_API_BASE_URL}/api/v1/explainer/files/{content_key(root / 'index.html')}"
    captured_frames: dict[float, bytes] = {}
    occluded_times: list[float] = []
    launch_options = {"args": ["--autoplay-policy=no-user-gesture-required"]}
    if settings.playwright_chromium_executable_path:
        launch_options["executable_path"] = settings.playwright_chromium_executable_path
    async with async_playwright() as p:
        browser = await p.chromium.launch(**launch_options)
        try:
            for time_seconds in sampled_times:
                page = await browser.new_page(viewport=viewport)
                javascript_errors = []
                if strict:
                    page.on("pageerror", lambda exc: javascript_errors.append(str(exc)))
                try:
                    format_query = "&formato=movil" if orientation == "9x16" else ""
                    await page.goto(f"{video_url}?t={time_seconds}{format_query}", wait_until="domcontentloaded", timeout=180000)
                    if selector not in {"#stage canvas", "#stage svg", "canvas[data-sovereign]", "canvas[data-vida]", "canvas[data-frontline]"}:
                        raise ReviewError("unsupported player")
                    await page.wait_for_function("selector => document.querySelectorAll(selector).length > 0", arg=selector, timeout=180000)
                    if selector == "#stage svg":
                        ok = await page.evaluate("() => window.__promoInfo?.engine === 'stencil' && !!window.__promoInfo.library && window.__promoInfo.libraryFailed.length === 0")
                        if not ok: raise ReviewError("Stencil resources could not be loaded")
                    elif selector == "canvas[data-sovereign]":
                        await page.wait_for_function("window.__promo && window.__sovereign && document.documentElement.dataset.ready === 'true'", timeout=180000)
                    elif selector == "canvas[data-vida]":
                        await page.wait_for_function("window.__promo && window.__vida", timeout=180000)
                    elif selector == "canvas[data-frontline]":
                        await page.wait_for_function("window.__frontline && document.documentElement.dataset.ready === 'true'", timeout=90000)
                        if await page.evaluate("window.__promo.missingAssets().length || window.__frontline.scene.warnings.length"):
                            raise ReviewError("Frontline reported missing assets or scene warnings; review the scenes")
                    if prepare is not None:
                        await prepare(page)
                    if selector == "canvas[data-frontline]":
                        captured_frame = await page.screenshot(type="png", timeout=120000)
                    else:
                        captured_frame = await _wait_for_stable_frame(page)
                    if selector not in {"canvas[data-sovereign]", "canvas[data-vida]", "canvas[data-frontline]"}:
                        await page.evaluate(HIDE_EXTERNAL_CANVASES)
                    stage_frame = await page.screenshot(type="png", timeout=300000)
                    if strict and javascript_errors:
                        logger.error("agente_revision_error_javascript", error=javascript_errors[0][:300])
                        raise ReviewError("the player encountered an error; review the scenes")
                    captured_frames[time_seconds] = captured_frame
                    if frames_differ(captured_frame, stage_frame):
                        occluded_times.append(time_seconds)
                finally:
                    await page.close()
        finally:
            await browser.close()
    return captured_frames, occluded_times


def is_empty_frame(png: bytes) -> bool:
    """Detecta cuadros uniformes que indican un reproductor sin contenido visible."""
    with Image.open(io.BytesIO(png)) as frame:
        return max(ImageStat.Stat(frame.convert("RGB")).stddev) < 2


def write_poster(root: Path, png: bytes) -> None:
    target = root / "assets" / "thumbnails" / "poster.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    Image.open(io.BytesIO(png)).convert("RGB").save(target, quality=86)


async def review_production(producer, production_id: str, *, prepare=None) -> None:
    """Revisión final completa, de a una a la vez: cuadros, tapados y paso siguiente (o fallo con motivo)."""
    async with review_lock():
        await _review_production(producer, production_id, prepare=prepare)


async def _review_production(producer, production_id: str, *, prepare=None) -> None:
    from src.core.agente import flow

    record = producer.get(production_id)
    root = flow.root_of(producer, record)
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        duration = float(manifest.get("duration_seconds") or 0)
        sampled_times = sample_times(duration)
        if record["design"] in {"promo-silhouette", "sovereign-reel", "vida-en-escena"} and 0 < duration < 8:
            sampled_times = sorted({0.0, round(duration / 2, 3), round(max(0.0, duration - 0.05), 3)})
        module = flow.adapter(record)
        if prepare is None:
            prepare = getattr(module, "prepare_review", None)
        if record["design"] == "rough" or getattr(module, "STRICT_REVIEW", False):
            formats = getattr(module, "REVIEW_FORMATS", ("16x9",))
            if not formats or any(fmt not in {"16x9", "9x16"} for fmt in formats):
                raise ReviewError("unsupported review format")
            captured_frames, occluded_times = {}, []
            for orientation in formats:
                if orientation == "16x9":
                    selector = {"promo-silhouette":"#stage svg", "sovereign-reel":"canvas[data-sovereign]", "vida-en-escena":"canvas[data-vida]", "frontline-briefing":"canvas[data-frontline]"}.get(record["design"], "#stage canvas")
                    current_frames, blocked_times = await inspect_video(root, sampled_times, prepare=prepare, strict=True, selector=selector)
                else:
                    selector = {"sovereign-reel":"canvas[data-sovereign]", "vida-en-escena":"canvas[data-vida]", "frontline-briefing":"canvas[data-frontline]"}.get(record["design"], "#stage canvas")
                    current_frames, blocked_times = await inspect_video(root, sampled_times, prepare=prepare, strict=True, orientation=orientation, selector=selector)
                if set(current_frames) != set(sampled_times) or any(is_empty_frame(frame) for frame in current_frames.values()):
                    raise ReviewError(f"the player showed an empty frame in {orientation}; review the scenes")
                if orientation == "16x9" or not captured_frames:
                    captured_frames = current_frames
                occluded_times.extend(blocked_times)
        else:
            captured_frames, occluded_times = await inspect_video(root, sampled_times, prepare=prepare)
        if occluded_times:
            raise ReviewError("something obscures the video text; the team must review it before proceeding")
        if catalog.thumbnail_enabled(record["design"]):
            poster_at = POSTER_TIME if POSTER_TIME in captured_frames else sampled_times[len(sampled_times) // 2]
            write_poster(root, captured_frames[poster_at])
        after_review = getattr(module, "after_review", None)
        if after_review is not None:
            # El diseño pide que el asistente mire su video (hojas de contacto) antes de publicar.
            await after_review(producer, record, root, duration)
        elif flow.publishes_by_stage(record):
            await _wait_for_publication(producer, production_id, root, duration)
        else:
            await flow.finish(producer, record, root, duration=duration)
    except ReviewError as exc:
        await _mark_review_failed(producer, production_id, str(exc))
    except Exception as exc:  # noqa: BLE001 - al asistente solo llega el motivo general; el detalle va al log
        logger.error("agente_revision_fallo", production_id=production_id, error=repr(exc)[:400])
        await _mark_review_failed(producer, production_id, "could not complete final review; use retry")


async def _wait_for_publication(producer, production_id: str, root: Path, duration: float) -> None:
    """La escena pasó la revisión: ahora la IA entrega la publicación (etapa «publicacion»)."""
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.update(status="en publicacion", duration_seconds=duration, quality_issues=[])
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    await producer._update(production_id, agente_stage="publicacion", agente_wait="input", agente_post="done",
                           agente_post_kind="revision", state="incomplete", phase="publicacion",
                           error=None, agente_msg="")


async def _mark_review_failed(producer, production_id: str, message: str) -> None:
    await producer._update(production_id, agente_post="failed", agente_post_kind="revision",
                           agente_wait="failed", state="failed", agente_msg=message[:200], error=message[:200])


# Spanish Python names remain as compatibility aliases. Stored stage values stay unchanged.
LOCAL_API = LOCAL_API_BASE_URL
POSTER_AT = POSTER_TIME
HIDE_EXTRA_CANVASES = HIDE_EXTERNAL_CANVASES
RevisionError = ReviewError
revision_lock = review_lock
_settled = _wait_for_stable_frame
empty_frame = is_empty_frame
run_post = review_production
_run_post = _review_production
_esperar_publicacion = _wait_for_publication
_fail = _mark_review_failed


async def inspect(root: Path, times: list[float], prepare=None, *, strict: bool = False,
                  orientation: str = "16x9") -> tuple[dict[float, bytes], list[float]]:
    return await inspect_video(root, times, prepare=prepare, strict=strict, orientation=orientation)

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

LOCAL_API = os.environ.get("NEXA_LOCAL_API_URL", "http://127.0.0.1:8000")
POSTER_AT = 6.0          # segundo del cuadro de portada
PIXEL_LEVEL = 32         # diferencia mínima por píxel para contarlo como cambiado (0-255)
PIXEL_SHARE = 0.001      # fracción de píxeles cambiados que se tolera (0,1 %)
HIDE_EXTRA_CANVASES = (
    "() => { for (const c of document.querySelectorAll('canvas')) {"
    " if (!c.closest('#stage')) c.style.visibility = 'hidden'; } }"
)


class RevisionError(Exception):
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
        return [POSTER_AT]
    return sorted({POSTER_AT, round(seconds / 2, 1), round(max(seconds - 8, POSTER_AT + 1), 1)})


_LOCK: asyncio.Semaphore | None = None


def revision_lock() -> asyncio.Semaphore:
    """Una revisión o una miniatura a la vez: cada una abre Chromium y el servidor tiene 4 núcleos."""
    global _LOCK
    if _LOCK is None:
        _LOCK = asyncio.Semaphore(1)
    return _LOCK


async def _settled(page) -> bytes:
    """Captura cuando dos tomas seguidas son iguales: el motor ya terminó de cargar mapa y textos."""
    previous = None
    for _ in range(6):
        await page.wait_for_timeout(2500)
        current = await page.screenshot(type="png", timeout=300000)
        if previous is not None and not frames_differ(previous, current):
            return current
        previous = current
    return previous


async def inspect(root: Path, times: list[float], prepare=None, *, strict: bool = False) -> tuple[dict[float, bytes], list[float]]:
    """Cuadros del video en esos segundos y los segundos en los que algo tapa lo que se dibuja.

    `prepare` (solo para pruebas) recibe la página antes de la primera captura.
    """
    from playwright.async_api import async_playwright

    base = f"{LOCAL_API}/api/v1/explainer/files/{content_key(root / 'index.html')}"
    frames: dict[float, bytes] = {}
    covered: list[float] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        try:
            for at in times:
                page = await browser.new_page(viewport={"width": 1280, "height": 720})
                errors = []
                if strict:
                    page.on("pageerror", lambda exc: errors.append(str(exc)))
                try:
                    await page.goto(f"{base}?t={at}", wait_until="domcontentloaded", timeout=180000)
                    await page.wait_for_function("document.querySelectorAll('#stage canvas').length > 0", timeout=180000)
                    if prepare is not None:
                        await prepare(page)
                    shown = await _settled(page)
                    await page.evaluate(HIDE_EXTRA_CANVASES)
                    stage_only = await page.screenshot(type="png", timeout=300000)
                    if strict and errors:
                        logger.error("agente_revision_error_javascript", error=errors[0][:300])
                        raise RevisionError("el reproductor encontró un error; revisa las escenas")
                    frames[at] = shown
                    if frames_differ(shown, stage_only):
                        covered.append(at)
                finally:
                    await page.close()
        finally:
            await browser.close()
    return frames, covered


def empty_frame(png: bytes) -> bool:
    """Detecta cuadros uniformes que indican un reproductor sin contenido visible."""
    with Image.open(io.BytesIO(png)) as frame:
        return max(ImageStat.Stat(frame.convert("RGB")).stddev) < 2


def write_poster(root: Path, png: bytes) -> None:
    target = root / "assets" / "thumbnails" / "poster.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    Image.open(io.BytesIO(png)).convert("RGB").save(target, quality=86)


async def run_post(producer, production_id: str, *, prepare=None) -> None:
    """Revisión final completa, de a una a la vez: cuadros, tapados y paso siguiente (o fallo con motivo)."""
    async with revision_lock():
        await _run_post(producer, production_id, prepare=prepare)


async def _run_post(producer, production_id: str, *, prepare=None) -> None:
    from src.core.agente import flow

    rec = producer.get(production_id)
    root = flow.root_of(producer, rec)
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        duration = float(manifest.get("duration_seconds") or 0)
        times = sample_times(duration)
        if rec["design"] == "rough":
            frames, covered = await inspect(root, times, prepare=prepare, strict=True)
            if set(frames) != set(times) or any(empty_frame(frame) for frame in frames.values()):
                raise RevisionError("el reproductor mostró un cuadro vacío; revisa las escenas")
        else:
            frames, covered = await inspect(root, times, prepare=prepare)
        if covered:
            raise RevisionError("algo tapa el texto del video; el equipo debe revisarlo antes de seguir")
        if catalog.miniatura(rec["design"]):
            write_poster(root, frames[POSTER_AT])
        if flow.publishes_by_stage(rec):
            await _esperar_publicacion(producer, production_id, root, duration)
        else:
            await flow.finish(producer, rec, root, duration=duration)
    except RevisionError as exc:
        await _fail(producer, production_id, str(exc))
    except Exception as exc:  # noqa: BLE001 - al asistente solo llega el motivo general; el detalle va al log
        logger.error("agente_revision_fallo", production_id=production_id, error=repr(exc)[:400])
        await _fail(producer, production_id, "no se pudo completar la revisión final; usa Reintentar")


async def _esperar_publicacion(producer, production_id: str, root: Path, duration: float) -> None:
    """La escena pasó la revisión: ahora la IA entrega la publicación (etapa «publicacion»)."""
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.update(status="en publicacion", duration_seconds=duration, quality_issues=[])
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    await producer._update(production_id, agente_stage="publicacion", agente_wait="input", agente_post="done",
                           agente_post_kind="revision", state="incomplete", phase="publicacion",
                           error=None, agente_msg="")


async def _fail(producer, production_id: str, message: str) -> None:
    await producer._update(production_id, agente_post="failed", agente_post_kind="revision",
                           agente_wait="failed", state="failed", agente_msg=message[:200], error=message[:200])

"""Flujo por etapas para un asistente externo: el asistente investiga, redacta, busca imagenes y
compone las escenas; el servidor solo valida, guarda y ejecuta lo mecanico (voz y transcripcion).

No lanza ningun agente. Este modulo es el flujo comun a todos los disenos (etapas, estado publico,
investigacion, descarga de imagenes, reintentos). Lo propio de cada diseno vive en `designs/<adaptador>.py`
y se elige con el campo `adaptador` de `enabled.json`; ver `designs/__init__.py` para agregar uno.
"""
from __future__ import annotations

import asyncio
import io
import ipaddress
import json
import re
import socket
import os
import tempfile
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
import structlog

logger = structlog.get_logger(__name__)

STAGES = ["direccion", "investigacion", "guion", "medios", "escenas", "publicacion", "listo"]
TOOL_FOR = {"direccion": "entregar_direccion", "investigacion": "entregar_investigacion", "guion": "entregar_guion",
            "medios": "entregar_medios", "escenas": "entregar_escenas",
            "revision": "entregar_revision", "publicacion": "entregar_publicacion"}
FAR_FUTURE = "2099-01-01T00:00:00+00:00"
_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f<>]")
_TASKS: dict[str, asyncio.Task] = {}
MAX_IMAGE_BYTES = 15 * 1024 * 1024


class StageError(Exception):
    """Entrega rechazada: `fields` = [{'campo', 'problema'}]."""

    def __init__(self, fields: list[dict], code: str = "ERR_INVALID_INPUT"):
        super().__init__(code)
        self.fields, self.code = fields, code


def clean(text: str, field: str, *, max_len: int = 20000) -> str:
    if not isinstance(text, str) or _BAD.search(text) or len(text) > max_len:
        raise StageError([{"campo": field, "problema": "invalid text or text is too long"}])
    return text.strip()


def root_of(producer, rec) -> Path:
    return producer._root(rec) / rec["video_id"]


def adapter(rec):
    """Adaptador del diseno de este video (ver designs/__init__.py)."""
    from src.core.agente import designs
    return designs.for_design(rec["design"])


def next_input(rec: dict, stage: str, legacy: str) -> str:
    """Follow a packaged design's input sequence, with compatibility for the existing adapters."""
    design = adapter(rec) if rec.get("design") else None
    packaged_flow = getattr(design, "design_flow", None)
    return packaged_flow().next_input(stage) if packaged_flow else legacy


def title_guide(rec) -> dict:
    """Límite y tono de los títulos para el agente: la estrategia sale de active.json de publicación."""
    from src.core.explainer.publishing.strategies import title_strategy_for
    title = title_strategy_for(rec["category_path"].split("/", 1)[0])
    guide = {"max_caracteres": title.max_chars}
    if title.guia_brief:
        guide["tono"] = title.guia_brief
    return guide


# ── creacion ────────────────────────────────────────────────────────────────

def creation_options(creation_key, request_digest) -> dict:
    return ({"mcp_creation_key": creation_key, "mcp_request_digest": request_digest}
            if creation_key is not None else {})


async def create(producer, *, category, design, topic, description, minutes, short, character, style=None, voice=None, locale=None,
                 creation_key=None, request_digest=None) -> dict:
    """Registra el video sin arrancar el productor (no hay agente) y deja la carpeta lista."""
    options = {"category": category, "design": design, "topic": topic, "description": description,
               "minutes": minutes, "short": short, "character": character}
    if style is not None:
        options["style"] = style
    if voice is not None:
        options["voice"] = voice
    if locale is not None:
        options["locale"] = locale
    if creation_key is not None:
        options["creation_key"] = creation_key
        options["request_digest"] = request_digest
    if design in {"rough", "atlas"}:
        options["external_editorial"] = True
    return await adapter({"design": design}).create(producer, **options)


async def open_record(producer, rec: dict) -> dict:
    """Pasos comunes tras registrar el pedido: queda esperando la primera entrada del asistente."""
    await producer._update(
        rec["production_id"], origin="agente", managed_queue=False, not_before=None, state="incomplete",
        phase="agente", video_status="en preparacion con el asistente", error=None,
        agente_stage="direccion" if rec.get("design") == "rough" else "investigacion", agente_wait="input", agente_audio="none", agente_msg="",
    )
    return producer.get(rec["production_id"])


# ── estado publico ───────────────────────────────────────────────────────────

def public_status(rec: dict) -> dict:
    stage, wait, audio = rec.get("agente_stage"), rec.get("agente_wait"), rec.get("agente_audio", "none")
    progress = {"direccion": 1, "investigacion": 5, "guion": 20, "medios": 45, "escenas": 70, "revision": 85, "publicacion": 90, "listo": 100}.get(stage, 0)
    out = {"etapa": stage, "progreso": progress}
    if rec.get("agente_msg"):
        out["mensaje"] = rec["agente_msg"]
    if rec.get("agente_media") == "running":
        out.update(etapa="medios", estado="processing", siguiente="consultar_trabajo")
    elif rec.get("agente_post") == "running":
        post_stage = "miniaturas" if rec.get("agente_post_kind") == "publicacion" else "revision"
        out.update(etapa=post_stage, progreso=max(progress, 90), estado="processing", siguiente="consultar_trabajo")
    elif wait == "human_review":
        out.update(estado="needs_review", etapa="revision", siguiente="resultado")
    elif stage == "listo":
        out.update(estado="completed", siguiente="resultado")
    elif wait == "failed" or rec.get("state") == "failed":
        out.update(estado="failed", error={"codigo": "ERR_RENDER_FAILED"}, siguiente="reintentar_trabajo")
    elif audio == "running" or (stage == "escenas" and audio != "ready"):
        audio_stage = "transcripcion" if rec.get("phase") == "transcribe" else "voz"
        out.update(estado="processing", etapa=audio_stage, progreso=max(progress, 40), siguiente="consultar_trabajo")
    else:
        out.update(estado="needs_input", siguiente=TOOL_FOR[stage])
    if rec.get("agente_media_resultado"):
        out["resultado_medios"] = rec["agente_media_resultado"]
    return out


# ── instrucciones por etapa ──────────────────────────────────────────────────

def brief(rec: dict, stage: str | None = None, root: Path | None = None) -> dict:
    stage = stage or rec["agente_stage"]
    if stage not in TOOL_FOR:
        raise StageError([{"campo": "etapa", "problema": "no instructions available"}], "ERR_WRONG_STAGE")
    return adapter(rec).brief(rec, stage, root=root)


def scene_context(producer, rec: dict) -> dict:
    """Datos extra que el asistente necesita en la etapa de escenas (tiempos de la voz, imagenes ya entregadas)."""
    return adapter(rec).scene_context(root_of(producer, rec), rec)


def transcript_hint(root: Path, *, text_chars: int = 80, with_end: bool = False) -> list[dict]:
    """Inicio aproximado (segundos) de cada segmento, para que el asistente ancle sus planos."""
    try:
        lyrics = json.loads((root / "assets/lyrics.json").read_text())
        words = lyrics if isinstance(lyrics, list) else lyrics.get("words") or [
            w for s in lyrics.get("segments", []) for w in s.get("words", [])]
        script = json.loads((root / "assets/script.json").read_text())
    except (OSError, ValueError):
        return []
    out, index = [], 0
    for seg in script.get("segments", []):
        count = len(seg["text"].split())
        if index < len(words):
            first, last = words[index], words[min(index + count, len(words)) - 1]
            row = {"segmento": seg["id"], "inicio_s": round(float(first.get("start", first.get("t", 0))), 1),
                   "texto": seg["text"][:text_chars]}
            if with_end:
                row["fin_s"] = round(float(last.get("end", last.get("start", 0))), 1)
            out.append(row)
        index += count
    return out


# ── etapa 1 ──────────────────────────────────────────────────────────────────

async def deliver_direction(producer, rec, body):
    from src.core.explainer import runtime

    async with runtime.named_lock(f"agente-direction-{rec['production_id']}"):
        current = producer.get(rec["production_id"])
        if not current or current.get("agente_stage") != "direccion" or current.get("agente_wait") != "input":
            raise StageError([{"campo": "job", "problema": "direction stage unavailable"}], "ERR_WRONG_STAGE")
        plan = adapter(current).validate_direction(current, body)
        await producer._update(current["production_id"], rough_direction=plan,
                               agente_stage=next_input(current, "direccion", "investigacion"), agente_msg="")
        return producer.get(current["production_id"])


async def deliver_research(producer, rec, markdown: str, sources: list[dict]) -> dict:
    from src.core.explainer import runtime
    async with runtime.named_lock(f"agente-research-{rec['production_id']}"):
        current = producer.get(rec["production_id"])
        if not current or current.get("agente_stage") != "investigacion" or current.get("agente_wait") != "input":
            raise StageError([{"campo": "job", "problema": "the research stage is not available"}], "ERR_WRONG_STAGE")
        return await _deliver_research_locked(producer, current, markdown, sources)


async def _deliver_research_locked(producer, rec, markdown: str, sources: list[dict]) -> dict:
    limits = adapter(rec).research_limits()
    markdown = clean(markdown, "markdown", max_len=limits["markdown_max_chars"])
    errors = []
    if len(markdown) < limits["markdown_min_chars"]:
        errors.append({"campo": "markdown", "problema": f"minimum {limits['markdown_min_chars']} characters"})
    if len(sources) > limits["fuentes_max"]:
        errors.append({"campo": "fuentes", "problema": f"maximum {limits['fuentes_max']} sources"})
    clean_sources = []
    for i, src in enumerate(sources[:limits["fuentes_max"]]):
        url = src.get("url", "")
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.netloc or _BAD.search(url + src.get("titulo", "")):
            errors.append({"campo": f"fuentes[{i}]", "problema": "invalid title or link"})
            continue
        clean_sources.append({"titulo": src["titulo"].strip()[:200], "url": url.strip(), "fecha": str(src.get("fecha", ""))[:20]})
    if len(clean_sources) < limits["fuentes_min"]:
        errors.append({"campo": "fuentes", "problema": f"minimum {limits['fuentes_min']} valid sources"})
    if not errors:
        validator = getattr(adapter(rec), "validate_research", None)
        if validator is not None:
            errors.extend(validator(rec, markdown, clean_sources))
    if errors:
        raise StageError(errors)
    root = root_of(producer, rec)
    lines = "\n".join(f"- {s['titulo']} — {s['url']} — {s['fecha']}" for s in clean_sources)
    (root / "research.md").write_text(markdown + "\n\n## Fuentes\n\n" + lines + "\n", encoding="utf-8")
    (root / "research.json").write_text(json.dumps({"sources": clean_sources}, ensure_ascii=False, indent=2) + "\n")
    (root / "PLAN.md").write_text("# Plan\n\n" + markdown + "\n\n## Fuentes\n\n" + lines + "\n", encoding="utf-8")
    await producer._update(rec["production_id"], agente_stage=next_input(rec, "investigacion", "guion"), agente_wait="input", agente_msg="")
    return {"etapa": "guion"}


# ── etapa 2: guion; despues voz y transcripcion (mecanico) ───────────────────

async def deliver_script(producer, rec, segments, publication) -> dict:
    from src.core.explainer import runtime
    async with runtime.named_lock(f"agente-script-{rec['production_id']}"):
        current = producer.get(rec["production_id"])
        if not current or current.get("agente_stage") != "guion" or current.get("agente_wait") != "input":
            raise StageError([{"campo": "job", "problema": "the script stage is not available"}], "ERR_WRONG_STAGE")
        return await adapter(current).deliver_script(producer, current, segments, publication)


async def start_audio(producer, rec) -> dict:
    """El guion fue aceptado: la voz se genera con propiedad recuperable."""
    await launch_audio(producer, rec["production_id"], agente_stage=next_input(rec, "guion", "medios"), agente_wait="input",
                       agente_audio="running", agente_msg="", phase="voz")
    return {"etapa": "medios", "voz": "en proceso"}


async def launch_audio(producer, production_id: str, **patch) -> None:
    from src.core.explainer import runtime
    from src.core.task_ownership import start_owned_task
    async with runtime.named_lock(f"agente-audio-{production_id}"):
        ready = asyncio.Event()
        async def owned_audio():
            await ready.wait()
            await _audio(producer, production_id)
        task = start_owned_task("agente-audio", production_id, owned_audio)
        if task is None:
            raise StageError([{"campo": "voz", "problema": "voice preparation is already running"}], "ERR_WRONG_STAGE")
        try:
            await producer._update(production_id, **patch)
        except BaseException:
            task.cancel()
            raise
        _TASKS[production_id] = task
        task.add_done_callback(lambda t: _TASKS.pop(production_id, None) if _TASKS.get(production_id) is t else None)
        ready.set()


async def recover_audio(producer, rec: dict) -> dict:
    if rec.get("agente_audio") != "running":
        return rec
    from src.core.explainer import runtime
    from src.core.task_ownership import task_is_owned
    pid = rec["production_id"]
    async with runtime.named_lock(f"agente-audio-{pid}"):
        current = producer.get(pid)
        if current.get("agente_audio") != "running" or task_is_owned("agente-audio", pid):
            return current
        current = producer.get(pid)
        if current.get("agente_audio") != "running":
            return current
        await producer._update(pid, agente_audio="failed", agente_wait="failed", state="failed",
                               error="voz interrumpida; usa Reintentar",
                               agente_msg="Voice preparation was interrupted; use retry.")
        return producer.get(pid)


async def _audio(producer, production_id: str) -> None:
    rec = producer.get(production_id)
    try:
        await adapter(rec).audio(producer, production_id)
    except Exception as exc:  # noqa: BLE001 - al asistente solo llega el codigo; el detalle queda en el log
        logger.error("agente_audio_fallo", production_id=production_id, error=repr(exc)[:300])
        await producer._update(production_id, agente_audio="failed", agente_wait="failed", state="failed",
                               error="voz o transcripcion fallo; usa Retomar")


async def retry(producer, rec) -> dict:
    if (
        rec.get("agente_stage") == "publicacion"
        and rec.get("agente_wait") == "input"
        and rec.get("agente_post_kind") == "revision"
        and getattr(adapter(rec), "REOPEN_SCENES_BEFORE_PUBLICATION", False)
    ):
        from src.core.explainer import runtime

        production_id = rec["production_id"]
        async with runtime.named_lock(f"agente-publicacion-{production_id}"):
            current = producer.get(production_id)
            if (current.get("agente_stage"), current.get("agente_wait"), current.get("agente_post_kind")) != (
                "publicacion", "input", "revision"
            ):
                raise StageError([{"campo": "job", "problema": "the stage has already changed"}], "ERR_WRONG_STAGE")
            await producer._update(production_id, agente_stage="escenas", agente_wait="input",
                                   phase="escenas", agente_msg="", error=None)
        return {"etapa": "escenas", "estado": "needs_input", "siguiente": "entregar_escenas"}
    if rec.get("agente_post") == "failed":
        if rec.get("agente_post_kind") == "publicacion":
            await launch_owned_post(producer, rec["production_id"], "publicacion", agente_post="running", agente_wait="running", state="incomplete",
                                    error=None, agente_msg="", phase="miniaturas")
            return {"etapa": "miniaturas", "estado": "processing"}
        if (
            rec.get("agente_stage") == "escenas"
            and rec.get("agente_wait") == "failed"
            and rec.get("agente_audio") == "ready"
            and (rec.get("agente_msg") or "").endswith("; review the scenes")
        ):
            from src.core.explainer import runtime

            production_id = rec["production_id"]
            async with runtime.named_lock(f"agente-scene-{production_id}"):
                current = producer.get(production_id)
                if current.get("agente_post") != "failed" or current.get("agente_wait") != "failed":
                    raise StageError([{"campo": "job", "problema": "the scene stage has already resumed"}], "ERR_WRONG_STAGE")
                await producer._update(production_id, agente_post="done", agente_wait="input", state="incomplete",
                                       error=None, agente_msg="", phase="escenas")
            return {"etapa": "escenas", "estado": "needs_input", "siguiente": "entregar_escenas"}
        await launch_owned_post(producer, rec["production_id"], "revision", agente_post="running", agente_wait="running", state="incomplete",
                                error=None, agente_msg="", phase="revision")
        return {"etapa": "revision", "estado": "processing"}
    if rec.get("agente_audio") == "failed" or rec.get("agente_wait") == "failed":
        await launch_audio(producer, rec["production_id"], agente_audio="running", agente_wait="input", state="incomplete",
                           error=None, agente_msg="", phase="voz")
        return {"etapa": "voz"}
    raise StageError([{"campo": "job", "problema": "there is nothing to retry"}], "ERR_WRONG_STAGE")


# ── etapa 3: imagenes ────────────────────────────────────────────────────────

def _public_host(host: str) -> bool:
    try:
        addrs = {ai[4][0] for ai in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    return bool(addrs) and all(ipaddress.ip_address(a).is_global for a in addrs)


def _download(url: str) -> bytes:
    """Descarga limitada de una imagen publica: sin redes internas, tope de peso y redirecciones."""
    current = url
    headers = {"User-Agent": "NexaBrief-media/1.0 (+https://nexa-brief.everdev.space)"}
    with httpx.Client(timeout=20.0, follow_redirects=False, headers=headers) as client:
        for _hop in range(4):
            parts = urlsplit(current)
            if parts.scheme not in {"http", "https"} or not parts.hostname or parts.port not in (None, 80, 443):
                raise ValueError("url no permitida")
            if not _public_host(parts.hostname):
                raise ValueError("host no permitido")
            with client.stream("GET", current) as response:
                if response.status_code in {301, 302, 303, 307, 308} and response.headers.get("location"):
                    current = urljoin(current, response.headers["location"])
                    continue
                if response.status_code != 200:
                    raise ValueError(f"http {response.status_code}")
                if not response.headers.get("content-type", "").startswith("image/"):
                    raise ValueError("no es una imagen")
                data = bytearray()
                for chunk in response.iter_bytes():
                    data += chunk
                    if len(data) > MAX_IMAGE_BYTES:
                        raise ValueError("imagen demasiado pesada")
                return bytes(data)
    raise ValueError("demasiadas redirecciones")


def _save_image(data: bytes, dest: Path) -> tuple[int, int]:
    from PIL import Image
    image = Image.open(io.BytesIO(data))
    image.load()
    image = image.convert("RGB")
    image.thumbnail((2400, 2400))
    if min(image.size) < 400:
        raise ValueError("imagen muy pequena (minimo 400 px de lado)")
    image.save(dest, "JPEG", quality=88)
    return image.size


async def _save_image_atomically(data: bytes, dest: Path) -> None:
    """La cancelación nunca deja una imagen parcial ni un hilo escribiendo sobre el destino."""
    fd, name = tempfile.mkstemp(prefix=".image-", suffix=".tmp", dir=dest.parent)
    os.close(fd)
    temporary = Path(name)
    task = asyncio.create_task(asyncio.to_thread(_save_image, data, temporary))
    try:
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            # El hilo solo conoce esta ruta temporal única; nunca puede escribir el destino.
            def cleanup(done):
                temporary.unlink(missing_ok=True)
                if not done.cancelled():
                    done.exception()
            task.add_done_callback(cleanup)
            raise
        temporary.replace(dest)
    finally:
        if task.done():
            temporary.unlink(missing_ok=True)


def _decode_upload(value) -> bytes:
    """Imagen entregada por el asistente (generada o propia) como base64, sin URL pública."""
    import base64
    import binascii
    if not isinstance(value, str) or len(value) > MAX_IMAGE_BYTES * 4 // 3 + 8:
        raise ValueError("imagen demasiado pesada")
    try:
        data = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("base64 no válido") from exc
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ValueError("imagen vacía o demasiado pesada")
    return data


def _media_image_ids(design_adapter, media_dir: Path) -> set[str]:
    custom = getattr(design_adapter, "media_image_ids", None)
    return custom(media_dir) if custom is not None else {p.stem for p in media_dir.glob("*.jpg")}


async def deliver_media(producer, rec, items: list[dict], clips: list[dict] | None = None, *,
                        finalize: bool = True, generated_images: dict[str, bytes] | None = None) -> dict:
    from src.core.explainer import runtime
    async with runtime.named_lock(f"agente-media-write-{rec['production_id']}"):
        return await _deliver_media_locked(producer, rec, items, clips, finalize=finalize, generated_images=generated_images)


async def _deliver_media_locked(producer, rec, items: list[dict], clips: list[dict] | None = None, *,
                                finalize: bool = True, generated_images: dict[str, bytes] | None = None) -> dict:
    design_adapter = adapter(rec)
    guard = getattr(design_adapter, "before_media", None)
    if guard is not None:
        guard(rec)  # p. ej. Sovereign: el asistente mira todas las hojas de recetas antes de pedir arte
    limits = design_adapter.media_limits()
    root = root_of(producer, rec)
    media_dir = root / "assets/media"
    media_dir.mkdir(parents=True, exist_ok=True)
    errors, saved, saved_clips = [], [], []
    saved_files: dict[str, str] = {}
    clips = clips or []
    if len(items) > limits["imagenes_por_llamada"]:
        errors.append({"campo": "imagenes", "problema": "maximum images per request exceeded"})
    if len(clips) > limits.get("clips_por_llamada", 12):
        errors.append({"campo": "clips", "problema": "maximum clips per request exceeded"})
    image_ids = _media_image_ids(design_adapter, media_dir)
    save_hook = getattr(design_adapter, "save_media_image", None)
    from src.core.thumbnails.catalog import EXCLUDED_CATEGORIES, category_key

    keep_alpha = bool(rec.get("category_path")) and category_key(rec["category_path"]) not in EXCLUDED_CATEGORIES
    for i, item in enumerate(items[:limits["imagenes_por_llamada"]]):
        mid = item.get("id", "")
        if not isinstance(mid, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", mid):
            errors.append({"campo": f"imagenes[{i}].id", "problema": "invalid format"})
            continue
        if mid not in image_ids and len(image_ids) >= limits["imagenes_max"]:
            errors.append({"campo": f"imagenes[{i}]", "problema": "maximum number of images reached"})
            continue
        if (media_dir / f"{mid}.mp4").exists():
            errors.append({"campo": f"imagenes[{i}].id", "problema": "ID already used by a clip"})
            continue
        try:
            for field in ("muestra", "licencia", "credito"):
                if not clean(item.get(field, ""), f"imagenes[{i}].{field}", max_len=300):
                    raise StageError([{"campo": f"imagenes[{i}].{field}", "problema": "required"}])
            if generated_images is not None:
                data = generated_images[mid]
            elif item.get("datos_base64") is not None:
                data = _decode_upload(item["datos_base64"])
            else:
                data = await asyncio.to_thread(_download, item["url"])
            if rec.get("design") == "sovereign-reel":
                from src.core.agente.designs import sovereign_image
                await sovereign_image.save(data, media_dir / f"{mid}.jpg")
                saved_files[mid] = f"{mid}.jpg"
            elif save_hook is not None:
                saved_files[mid] = (await save_hook(data, media_dir, mid)).name
            elif keep_alpha:
                from src.core.agente.designs import sovereign_image
                await sovereign_image.save(data, media_dir / f"{mid}.jpg")
                saved_files[mid] = f"{mid}.jpg"
            else:
                await _save_image_atomically(data, media_dir / f"{mid}.jpg")
                saved_files[mid] = f"{mid}.jpg"
        except StageError as exc:
            errors += exc.fields
            continue
        except Exception as exc:  # noqa: BLE001
            logger.warning("agente_medio_rechazado", media=mid, error=str(exc)[:200])
            safe = getattr(design_adapter, "MEDIA_ERROR", None)
            problem = (str(exc)[:180] if safe is not None and isinstance(exc, safe)
                       else "could not read a valid image (JPG, PNG or WEBP)")
            errors.append({"campo": f"imagenes[{i}]", "problema": problem})
            continue
        saved.append(item)
        image_ids.add(mid)
    if saved:
        credits = media_dir / "CREDITS.md"
        licenses = root / "licencias.json"
        known = json.loads(licenses.read_text()) if licenses.exists() else {"medios": []}
        updates = {item["id"]: item for item in saved}
        stems = set(updates)
        existing = credits.read_text(encoding="utf-8").splitlines() if credits.exists() else []
        lines = [line for line in existing if line.split(" — ", 1)[0].rsplit(".", 1)[0] not in stems]
        for it in updates.values():
            filename = saved_files.get(it["id"], f"{it['id']}.jpg")
            if generated_images is not None:
                source, origin = "Codex Image Generation", {"source": "codex_image_generation"}
            elif it.get("datos_base64") is not None:
                generated = bool(it.get("generada"))
                source = "Generated by the assistant (reconstruction)" if generated else "Uploaded by the assistant"
                origin = {"source": "assistant_generated" if generated else "assistant_upload"}
            else:
                source = urlsplit(it["url"])._replace(query="", fragment="").geturl()
                origin = {"url": source}
            lines.append(f"{filename} — {it['muestra']} — {it['credito']} — {it['licencia']} — {source}")
            known["medios"] = [m for m in known["medios"] if m["id"] != it["id"]] + [
                {"id": it["id"], "archivo": f"assets/media/{filename}", "muestra": it["muestra"],
                 "licencia": it["licencia"], "credito": it["credito"], **origin}]
            if keep_alpha and (media_dir / f"{it['id']}.rgba.png").is_file():
                known["medios"][-1]["archivo_alfa"] = f"assets/media/{it['id']}.rgba.png"
        credits.write_text("\n".join(lines) + "\n", encoding="utf-8")
        licenses.write_text(json.dumps(known, ensure_ascii=False, indent=2) + "\n")
    if clips and not limits.get("clips_max"):
        errors.append({"campo": "clips", "problema": "this design does not support clips"})
    elif clips:
        from src.core.agente import clip_media
        known_ids = {p.stem for p in media_dir.glob("*.mp4")}
        max_clips = limits["clips_max"]
        clip_hook = getattr(design_adapter, "prepare_clip", None)
        for i, item in enumerate(clips[:limits.get("clips_por_llamada", 12)]):
            mid = item.get("id", "")
            if not isinstance(mid, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", mid):
                errors.append({"campo": f"clips[{i}].id", "problema": "invalid format"})
                continue
            if mid in image_ids or (media_dir / f"{mid}.jpg").exists():
                errors.append({"campo": f"clips[{i}].id", "problema": "ID already used by an image"})
                continue
            if mid not in known_ids and len(known_ids) >= max_clips:
                errors.append({"campo": f"clips[{i}]", "problema": "maximum number of clips reached"})
                continue
            try:
                for field in ("muestra", "licencia", "credito"):
                    if not clean(item.get(field, ""), f"clips[{i}].{field}", max_len=300):
                        raise StageError([{"campo": f"clips[{i}].{field}", "problema": "required"}])
                if clip_hook is not None:
                    await clip_hook(root, item, media_dir / f"{mid}.mp4")
                else:
                    await clip_media.prepare(item["url"], media_dir / f"{mid}.mp4")
            except StageError as exc:
                errors += exc.fields
                continue
            except Exception as exc:  # noqa: BLE001 - sin URL ni detalles internos al cliente
                logger.warning("agente_clip_rechazado", media=mid, error=type(exc).__name__)
                safe = getattr(design_adapter, "MEDIA_ERROR", None)
                problem = (str(exc)[:180] if safe is not None and isinstance(exc, safe)
                           else "could not prepare the clip")
                errors.append({"campo": f"clips[{i}]", "problema": problem})
                continue
            known_ids.add(mid)
            saved_clips.append(item)
        if saved_clips:
            credits = media_dir / "CREDITS.md"
            licenses = root / "licencias.json"
            known = json.loads(licenses.read_text()) if licenses.exists() else {"medios": []}
            with credits.open("a", encoding="utf-8") as fh:
                for it in saved_clips:
                    # Las URLs de descarga pueden llevar firmas temporales; no se guardan.
                    parsed = urlsplit(it["url"])
                    source = parsed._replace(query="", fragment="").geturl()
                    fh.write(f"{it['id']}.mp4 — {it['muestra']} — {it['credito']} — {it['licencia']} — {source}\n")
                    window = ({"fragmento_s": [it.get("desde_s") or 0, it.get("hasta_s")]}
                              if it.get("desde_s") is not None or it.get("hasta_s") is not None else {})
                    known["medios"] = [m for m in known["medios"] if m["id"] != it["id"]] + [
                        {"id": it["id"], "archivo": f"assets/media/{it['id']}.mp4", "muestra": it["muestra"],
                         "licencia": it["licencia"], "credito": it["credito"], "url": source, **window}]
            licenses.write_text(json.dumps(known, ensure_ascii=False, indent=2) + "\n")
    total = len(_media_image_ids(design_adapter, media_dir))
    clip_total = len(list(media_dir.glob("*.mp4")))
    complete = total >= limits["imagenes_min"]
    policy = getattr(adapter(rec), "media_complete", None)
    if policy is not None:
        complete = bool(policy(rec, total, clip_total))
    if complete and finalize:
        await producer._update(rec["production_id"], agente_stage="escenas", agente_wait="input", agente_msg="",
                               phase="escenas")
    if errors and not saved and not saved_clips:
        raise StageError(errors)
    return {"guardadas": [s["id"] for s in saved], "clips_guardados": [s["id"] for s in saved_clips],
            "total_imagenes": total, "total_clips": clip_total,
            "rechazadas": errors, "etapa": "escenas" if complete else "medios"}


# La descarga de medios y el preparado de clips pueden tardar más que la conexión MCP.
_MEDIA_TASKS: dict[str, asyncio.Task] = {}


async def _recover_media_locked(producer, production_id: str) -> dict:
    """Relee el estado bajo la misma exclusión que usa el inicio de medios."""
    rec = producer.get(production_id)
    if rec.get("agente_media") != "running":
        return rec
    from src.core.task_ownership import task_is_owned
    if task_is_owned("agente-medios", production_id):
        return rec
    # La tarea pudo terminar después de la primera lectura y antes de liberar su lease.
    rec = producer.get(production_id)
    if rec.get("agente_media") != "running":
        return rec
    await producer._update(production_id, agente_media="interrupted", agente_wait="input",
                           state="incomplete", phase="medios", agente_stage="medios",
                           agente_msg="Media preparation was interrupted; submit the remaining media again.",
                           agente_media_resultado=None, error=None)
    return producer.get(production_id)


async def recover_media(producer, rec: dict) -> dict:
    """Una API reiniciada permite entregar de nuevo los medios pendientes."""
    if rec.get("agente_media") != "running":
        return rec
    from src.core.explainer import runtime
    async with runtime.named_lock(f"agente-medios-{rec['production_id']}"):
        return await _recover_media_locked(producer, rec["production_id"])


async def start_media(producer, rec: dict, images: list[dict], clips: list[dict]) -> dict:
    """Inicia la descarga sin mantener abierta la llamada del cliente."""
    from src.core.explainer import runtime
    from src.core.task_ownership import start_owned_task
    if not isinstance(images, list) or not isinstance(clips, list) or not (images or clips) or len(images) > 12 or len(clips) > 12:
        raise StageError([{"campo": "medios", "problema": "submit 1 to 12 images or clips per type"}])
    pid = rec["production_id"]
    async with runtime.named_lock(f"agente-medios-{pid}"):
        current = await _recover_media_locked(producer, pid)
        if current.get("agente_stage") not in {"medios", "escenas"} or current.get("agente_wait") != "input":
            raise StageError([{"campo": "job", "problema": "the media stage is not available"}], "ERR_WRONG_STAGE")
        if current.get("agente_audio") != "ready":
            raise StageError([{"campo": "job", "problema": "wait for voice preparation to finish before submitting media"}], "ERR_WRONG_STAGE")
        # Reserva la propiedad antes de publicar el estado: otra instancia nunca ve
        # "running" sin un propietario y no puede confundir el arranque con un reinicio.
        started = asyncio.Event()
        async def owned_worker():
            await started.wait()
            await _media_worker(producer, pid, images, clips)
        task = start_owned_task("agente-medios", pid, owned_worker)
        if task is None:
            raise StageError([{"campo": "medios", "problema": "a submission is already in progress"}], "ERR_WRONG_STAGE")
        try:
            await producer._update(pid, agente_media="running", agente_wait="running", agente_media_resultado=None,
                                   agente_msg="", state="incomplete", phase="medios", error=None)
        except BaseException:
            task.cancel()
            raise
        _MEDIA_TASKS[pid] = task
        started.set()
        task.add_done_callback(lambda t: _MEDIA_TASKS.pop(pid, None) if _MEDIA_TASKS.get(pid) is t else None)
    return {"etapa": "medios", "estado": "processing", "siguiente": "consultar_trabajo"}


async def _media_worker(producer, production_id: str, images: list[dict], clips: list[dict]) -> None:
    try:
        rec = producer.get(production_id)
        result = await deliver_media(producer, rec, images, clips, finalize=False)
        stage = result["etapa"]
        await producer._update(production_id, agente_media="done", agente_media_resultado=result,
                               agente_stage=stage, agente_wait="input", phase=stage, state="incomplete",
                               agente_msg="", error=None)
    except StageError as exc:
        current = producer.get(production_id)
        stage = current.get("agente_stage") if current.get("agente_stage") in {"medios", "escenas"} else "medios"
        await producer._update(production_id, agente_media="done", agente_stage=stage, agente_wait="input",
                               state="incomplete", phase=stage, error=None,
                               agente_media_resultado={"guardadas": [], "clips_guardados": [], "rechazadas": exc.fields},
                               agente_msg="The media were not accepted; review the errors and submit them again.")
    except asyncio.CancelledError:
        await asyncio.shield(producer._update(production_id, agente_media="interrupted", agente_stage="medios",
                                              agente_wait="input", state="incomplete", phase="medios", error=None,
                                              agente_msg="Media preparation was interrupted; submit the media again."))
        raise
    except Exception as exc:  # noqa: BLE001 - no se exponen URLs ni errores internos
        logger.error("agente_medios_fallo", production_id=production_id, error=type(exc).__name__)
        await producer._update(production_id, agente_media="interrupted", agente_stage="medios", agente_wait="input",
                               state="incomplete", phase="medios", error=None,
                               agente_msg="Media preparation failed; submit the media again.")


# ── etapa 4: escenas ─────────────────────────────────────────────────────────

async def deliver_scene(producer, rec, scene_in: dict) -> dict:
    from src.core.explainer import runtime
    async with runtime.named_lock(f"agente-scene-{rec['production_id']}"):
        current = producer.get(rec["production_id"])
        if not current or current.get("agente_stage") != "escenas" or current.get("agente_wait") != "input":
            raise StageError([{"campo": "job", "problema": "the scene stage is not available"}], "ERR_WRONG_STAGE")
        return await adapter(current).deliver_scene(producer, current, scene_in)


async def finish(producer, rec, root: Path, *, duration: float) -> None:
    """Deja el video listo en Preparacion (sin grabar ni publicar): manifiesto, inventario y estado del pedido."""
    if publishes_by_stage(rec):
        from src.core.agente import publication
        publication.validate_final_package(root, rec, duration=duration)
    from src.adapters.content.local_inventory import LocalContentInventory
    from src.core.content_registry import index_production_assets
    path = root / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest.update(status="listo", duration_seconds=duration, quality_issues=[])
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    await index_production_assets(rec["video_id"], root, LocalContentInventory())
    await producer._update(rec["production_id"], state="ready", phase="ready", video_status="listo", error=None,
                           agente_stage="listo", agente_wait="done", agente_msg="", agente_post="done")


# ── revisión final (cuadros, tapados y miniatura) en segundo plano ───────────

_POST_TASKS: dict[str, asyncio.Task] = {}


async def start_post(producer, rec, root: Path, *, duration: float) -> dict:
    """La escena está armada: la revisión final corre en segundo plano y el video queda listo al terminar."""
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.update(status="en revision", duration_seconds=duration, quality_issues=[])
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    await launch_owned_post(producer, rec["production_id"], "revision", agente_post="running", agente_wait="running", state="incomplete",
                            phase="revision", error=None, agente_msg="", agente_post_kind="revision")
    return {"etapa": "revision", "estado": "processing", "siguiente": "consultar_trabajo"}


async def launch_owned_post(producer, production_id: str, kind: str, **patch) -> None:
    from src.core.explainer import runtime
    from src.core.task_ownership import start_owned_task
    if kind not in {"revision", "publicacion"}:
        raise ValueError("etapa de revisión no válida")
    async with runtime.named_lock(f"agente-post-{production_id}"):
        ready = asyncio.Event()
        async def owned_post():
            await ready.wait()
            if kind == "revision":
                from src.core.agente import review
                await review.review_production(producer, production_id)
            else:
                from src.core.agente import publication
                await publication._render_thumbnails(producer, production_id)
        task = start_owned_task("agente-post", production_id, owned_post)
        if task is None:
            raise StageError([{"campo": "revision", "problema": "a review is already in progress"}], "ERR_WRONG_STAGE")
        try:
            await producer._update(production_id, **patch)
        except BaseException:
            task.cancel()
            raise
        _POST_TASKS[production_id] = task
        task.add_done_callback(lambda t: _POST_TASKS.pop(production_id, None) if _POST_TASKS.get(production_id) is t else None)
        ready.set()


async def recover_post(producer, rec: dict) -> dict:
    if rec.get("agente_post") != "running":
        return rec
    from src.core.explainer import runtime
    from src.core.task_ownership import task_is_owned
    pid = rec["production_id"]
    async with runtime.named_lock(f"agente-post-{pid}"):
        current = producer.get(pid)
        if current.get("agente_post") != "running" or task_is_owned("agente-post", pid):
            return current
        current = producer.get(pid)
        if current.get("agente_post") != "running":
            return current
        await producer._update(pid, agente_post="failed", agente_wait="failed", state="failed",
                               error="Review interrupted; use retry",
                               agente_msg="Review was interrupted; use retry.")
        return producer.get(pid)


def publishes_by_stage(rec: dict) -> bool:
    """¿El diseño de este video entrega la publicación en su propia etapa (paquete v2)?"""
    from src.core.agente import designs
    module = designs.optional(rec["design"])
    return bool(getattr(module, "PUBLISHES_BY_STAGE", False)) if module else False


async def deliver_publication(producer, rec, body: dict) -> dict:
    handler = getattr(adapter(rec), "deliver_publication", None)
    if handler is None:
        raise StageError([{"campo": "job", "problema": "this design does not have a publication stage"}], "ERR_WRONG_STAGE")
    if requested := rec.get("thumbnail_recipe_id"):
        from src.core.thumbnails.catalog import find

        selection = body.get("recipe_thumbnails")
        options = selection.get("options", []) if isinstance(selection, dict) else []
        if isinstance(options, list):
            for item in options:
                if isinstance(item, dict) and item.get("option") == selection.get("chosen", "A"):
                    try:
                        if find(item.get("recipe_id"))["id"] == requested:
                            return await handler(producer, rec, body)
                    except (TypeError, ValueError):
                        pass
        raise StageError([{"campo": "recipe_thumbnails.chosen",
                           "problema": f"Select the explicitly requested recipe ({requested})."}])
    return await handler(producer, rec, body)

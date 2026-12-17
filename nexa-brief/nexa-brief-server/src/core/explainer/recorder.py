"""Grabación de videos del explainer-kit: render → output/<categoría>/ → programar o publicar.

Duraciones:
  - "10" / "20": preview de los primeros N segundos (rápido, para probar). Se
    guarda en output/.../preview-Ns/ y NUNCA se programa ni publica.
  - "full": video completo. Se guarda en output/<categoría>/<diseño>/<id>/,
    se registra como job empaquetado en job_tracker (así los horarios de la
    categoría lo recogen solos) y puede publicarse ahora.

Formatos: en una grabación normal se guardan los formatos marcados; en publicación
cada cuenta elige 16:9, 9:16 o ambos y se sube una publicación por formato.

Renders simultáneos: EXPLAINER_MAX_CONCURRENT_RECORDINGS (por defecto 1; CPU pesada). Publicar es opt-in y, por defecto,
en privado. El render y el publicador se inyectan para poder probar sin
renderizar ni subir nada real.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import math
import os
import shutil
import sys
import time
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Awaitable, Callable

import structlog

from src.config.settings import settings
from src.core.data import collection
from src.core import notification_tracker
from src.core.notification import Notification
from src.core.schedule import queue_repository
from src.core.explainer import thumbnails
from src.core.explainer.episode_runtime import validate_atlas_episode_entry
from src.core.explainer.native_playback import OptionalCards, RECORDING_FORMATS, read_cards
from src.core.explainer.production_templates import managed_recording_category, shared_demo
from src.core.explainer.render_cache import render_current, render_signature, stamp_render
from src.core.explainer.publishing.store import read_publish
from src.core.explainer.catalog import KIT_DIR, ExplainerVideo
from src.core.job import JobStage
from src.core.metadata.sanitize import strip_emojis
from src.core.publish_log import record_published_video
from src.modules.video_compressor import compress_for_publishing
from src.config.profile_layout import layout_for_settings
from src.config.media_paths import video_key
from src.config.content_paths import preview_directory

logger = structlog.get_logger(__name__)

KIT_CLI: Path = KIT_DIR / "tools" / "kit.py"
FORMATS = ("9x16", "16x9")
DEFAULT_FORMATS = ("16x9",)   # desktop; 9:16 (móvil) solo si se pide
PREVIEW_SECONDS = ("10", "20")
DURATIONS = (*PREVIEW_SECONDS, "full")
# TikTok necesita vertical; YouTube y Facebook usan horizontal.
PLATFORM_FORMAT = {"tiktok": "9x16", "instagram": "9x16", "youtube": "16x9", "facebook": "16x9"}


def render_filename(video_id: str, fmt: str, seconds: int | None) -> str:
    """Nombre que escribe `kit.py render` (ver cmd_render): '<id>-<fmt>.mp4' o '<id>-<fmt>-<N>s.mp4'."""
    return f"{video_id}-{fmt}-{seconds}s.mp4" if seconds else f"{video_id}-{fmt}.mp4"


def _refresh_v3_manifest(video: ExplainerVideo, format_paths: dict[str, Path]) -> None:
    """kit.py writes the manifest before managed renders leave the workspace."""
    if video.edition_path is not None or shared_demo(settings.templates_dir, video.video_id) == video.path:
        return  # Registry tracks recordings of managed editions and bundled demos.
    path = video.path / "manifest.json"
    if not path.is_file():
        return
    manifest = json.loads(path.read_text(encoding="utf-8"))
    from src.core.explainer.producer import _script_hash
    manifest.update(render_revision_stale=False, rendered_script_sha256=_script_hash(video.path))
    formats = manifest.get("video_formats", [])
    if not isinstance(formats, list):
        raise ValueError("Manifest video_formats inválido")
    from src.config.content_paths import content_key
    for item in formats:
        if isinstance(item, dict):
            orientation = {"16:9": "16x9", "9:16": "9x16"}.get(item.get("aspect_ratio"))
            if orientation in format_paths:
                item["output_filename"] = content_key(format_paths[orientation])
    from src.adapters.data.runtime_paths import assert_profile_path, temporary_dir
    assert_profile_path(path)
    fd, temp = tempfile.mkstemp(prefix=".manifest-", dir=temporary_dir(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


class RecordState(str, Enum):
    queued = "queued"
    rendering = "rendering"
    publishing = "publishing"
    done = "done"
    failed = "failed"


class RenderError(RuntimeError):
    pass


RenderRunner = Callable[..., Awaitable[None]]
RenderOutputCallback = Callable[[str], None]


def _consume_render_line(job: "RecordJob", line: str, render_started: float) -> None:
    """Actualiza el progreso global a partir del protocolo de kit.py/render_promo.py."""
    parts = line.split()
    if parts[:1] == ["@@format"] and len(parts) >= 4:
        fmt = parts[1]
        if fmt in job.formats:
            job.progress_format = fmt
            job.progress_phase = "capturing"
            job.progress = max(job.progress, job.formats.index(fmt) / len(job.formats))
    elif parts[:1] == ["@@progress"] and len(parts) == 3 and job.progress_format in job.formats:
        try:
            frames_done, frames_total = int(parts[1]), int(parts[2])
        except ValueError:
            return
        if frames_total <= 0:
            return
        fraction = min(1.0, max(0.0, frames_done / frames_total))
        job.progress_phase = "capturing"
        # Reserva un 5 % del formato para el paso de codificación, cuyo progreso
        # ffmpeg no informa; el render completo marca 1 al terminar el proceso.
        job.progress = max(
            job.progress,
            (job.formats.index(job.progress_format) + fraction * 0.95) / len(job.formats),
        )
    elif parts[:1] == ["@@phase"] and len(parts) == 2 and parts[1] == "encode":
        job.progress_phase = "encoding"

    if job.progress > 0:
        elapsed = max(0.0, time.monotonic() - render_started)
        job.eta_seconds = 0 if job.progress >= 1 else math.ceil(elapsed * (1 - job.progress) / job.progress)


# Captura la miniatura de un video (thumbnails.render): (video, opciones) → {opción: archivo}
ThumbnailRenderer = Callable[..., Awaitable[dict[str, Path]]]


def resolve_formats(formats: list[str] | tuple[str, ...] | None, selectors: list[str]) -> tuple[str, ...]:
    """Formatos pedidos + los que exigen los canales elegidos, en el orden de FORMATS."""
    wanted = set(formats or DEFAULT_FORMATS)
    unknown = wanted - set(FORMATS)
    if unknown:
        raise ValueError(f"formato inválido: {', '.join(sorted(unknown))} (usa {', '.join(FORMATS)})")
    wanted |= {PLATFORM_FORMAT[s.split(":", 1)[0]] for s in selectors if s.split(":", 1)[0] in PLATFORM_FORMAT}
    return tuple(f for f in FORMATS if f in wanted)


async def run_kit_render(
    video_id: str,
    seconds: int | None,
    formats: tuple[str, ...] = FORMATS,
    on_output: RenderOutputCallback | None = None,
    output_dir: Path | None = None,
    edition_path: Path | None = None,
    cards: OptionalCards | None = None,
) -> None:
    """Llama a `kit.py render <id>` leyendo su salida en vivo línea a línea."""
    if settings.effective_recording_target() == "vps":
        from src.core.explainer.remote_recording import record
        from src.core.schedule.night_recording import within_window

        await within_window(lambda: record(
            video_id, seconds, formats, on_output or (lambda _: None), output_dir, edition_path, cards,
        ))
        return

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    # El CLI administrado se respalda desde el job persistente de Biblioteca.
    env["NEXA_RENDER_MANAGED"] = "1"
    if output_dir is not None:
        env["NEXA_RENDER_OUTPUT_DIR"] = str(output_dir)
    from src.adapters.recorder.infrastructure.subprocess_progress import run_with_progress

    def consume(line: str) -> None:
        if on_output is not None:
            on_output(line)
        return None

    commands = []
    if cards is not None:
        from src.config.content_paths import content_key
        from src.core.explainer.catalog import get_video

        video = get_video(video_id)
        if video is None or video.design not in RECORDING_FORMATS or output_dir is None:
            raise RenderError("No se pudo resolver la producción nativa registrada")
        page = content_key(video.path / "index.html")
        sizes = {"9x16": "1080x1920", "16x9": "1920x1080"}
        for fmt in formats:
            if fmt not in RECORDING_FORMATS[video.design]:
                raise RenderError(f"Formato inválido: {fmt}")
            cmd = [sys.executable, str(settings.templates_dir / "_tools/nodemotion/promo/compiler/render_promo.py"),
                   page, str(output_dir / render_filename(video_id, fmt, seconds)),
                   "--size", sizes[fmt], "--workers", "4"]
            if seconds:
                cmd += ["--to", str(seconds)]
            if cards.intro:
                cmd.append("--intro")
            if cards.outro:
                cmd.append("--outro")
            commands.append((fmt, cmd))
    elif edition_path is None:
        cmd = [sys.executable, str(KIT_CLI), "render", video_id, "--formats", ",".join(formats)]
        if seconds:
            cmd += ["--seconds", str(seconds)]
        commands.append((None, cmd))
    else:
        # Use the same frame encoder, bypassing kit.py's original-manifest writes.
        from src.config.content_paths import content_key, resolve_content_key
        edition_path = Path(edition_path).absolute()
        if (len(edition_path.parts) < 6 or edition_path != edition_path.resolve() or edition_path.parent.name != "revisions"
                or edition_path.parents[2].name != "languages"):
            raise RenderError("La revisión de idioma no es válida")
        production = edition_path.parents[3]
        if production.name != video_id:
            raise RenderError("La revisión pertenece a otro video")
        page = content_key(production / "index.html")
        if resolve_content_key(page) != production / "index.html":
            raise RenderError("La revisión no pertenece al perfil seleccionado")
        destination = output_dir or edition_path / "render" / ("preview" if seconds else "full")
        destination.mkdir(parents=True, exist_ok=True)
        sizes = {"9x16": "1080x1920", "16x9": "1920x1080"}
        for fmt in formats:
            if fmt not in sizes:
                raise RenderError(f"Formato inválido: {fmt}")
            cmd = [sys.executable, str(settings.templates_dir / "_tools/nodemotion/promo/compiler/render_promo.py"),
                   page, str(destination / render_filename(video_id, fmt, seconds)),
                   "--edition", str(edition_path / "edition.json"), "--size", sizes[fmt], "--workers", "4"]
            if seconds:
                cmd += ["--to", str(seconds)]
            commands.append((fmt, cmd))
    for index, (fmt, cmd) in enumerate(commands, start=1):
        if fmt is not None:
            consume(f"@@format {fmt} {index} {len(commands)}")
        result = await run_with_progress(
            cmd, cwd=settings.templates_dir.parent.parent, timeout=None,
            parse_progress=consume, env=env,
        )
        if result.returncode != 0:
            raise RenderError(f"El render terminó con código {result.returncode}: {result.stderr_tail or result.stdout_tail}")



def _clean(text: str) -> str:
    """Sin emojis (regla de los canales), conservando los saltos de línea de la descripción."""
    return "\n".join(strip_emojis(line) for line in (text or "").split("\n"))


def _copy_for(video: ExplainerVideo, platform: str) -> tuple[str, str, list[str]]:
    """Título, descripción y tags propios de cada red (publish.json), con YouTube de respaldo."""
    if platform == "tiktok" and video.tiktok_caption:
        title, description, tags = video.tiktok_caption, video.tiktok_caption, video.tiktok_hashtags or video.youtube_tags
    elif platform == "instagram" and video.instagram_title:
        title, description, tags = video.instagram_title, video.instagram_description or video.youtube_description, video.youtube_tags
    elif platform == "facebook" and video.facebook_title:
        title, description, tags = video.facebook_title, video.facebook_description or video.youtube_description, video.youtube_tags
    else:
        title, description, tags = video.youtube_title, video.youtube_description, video.youtube_tags
    if platform in ("facebook", "instagram", "tiktok"):
        from src.core.social_caption import social_video_parts
        description, tags = social_video_parts(title, description, tags)
    return _clean(title), _clean(description), [t for t in (strip_emojis(t) for t in tags) if t.strip("#")]


def _pinned_comment(video: ExplainerVideo) -> str:
    if video.edition_path is not None:
        return _clean(video.pinned_comment)
    return _clean(video.pinned_comment or read_publish(video.path).get("pinned_comment") or "")


@dataclass
class RecordJob:
    job_id: str
    video_id: str
    category_path: str
    duration: str
    publish: bool
    privacy: str
    account_selector: str | None
    account_selectors: list[str] = field(default_factory=list)   # varios canales a la vez
    account_formats: dict[str, tuple[str, ...]] = field(default_factory=dict)
    formats: tuple[str, ...] = DEFAULT_FORMATS
    state: RecordState = RecordState.queued
    error: str | None = None
    retry_private_transport: bool = False
    private_attempt_unavailable: bool = False
    outputs: list[str] = field(default_factory=list)
    output_dir: str | None = None
    recording_id: str | None = None
    log_id: str | None = None
    scheduled_job_id: str | None = None
    publish_result: dict[str, Any] | None = None            # el primero (compatibilidad)
    publish_results: list[dict[str, Any]] = field(default_factory=list)
    render_seconds: float | None = None   # cuánto tardó la grabación (render + copia)
    thumbnail: str | None = None          # opción guardada para esta grabación
    thumbnail_snapshot: dict | None = None
    progress: float = 0.0                  # fracción global de los formatos solicitados
    progress_format: str | None = None
    progress_phase: str | None = None      # capturing | encoding
    started_at: datetime | None = None
    eta_seconds: int | None = None
    finished_at: datetime | None = None
    locale: str = "es-419"
    revision: str | None = None
    title: str = ""
    publication_hold: bool = False
    cards: OptionalCards | None = None

    @property
    def seconds(self) -> int | None:
        return None if self.duration == "full" else int(self.duration)


class ExplainerRecorder:
    def __init__(
        self,
        render_runner: RenderRunner = run_kit_render,
        publisher_getter: Callable[[], Any] | None = None,
        output_root: Path | None = None,
        thumbnail_renderer: ThumbnailRenderer | None = None,
    ) -> None:
        self._render = render_runner
        # None = no se capturan miniaturas (tests); la API pasa thumbnails.render
        self._render_thumbnail = thumbnail_renderer
        self._publisher_getter = publisher_getter
        self._output_root = output_root or settings.output_dir
        self._slots = asyncio.Semaphore(max(1, settings.explainer_max_concurrent_recordings))
        self._jobs: dict[str, RecordJob] = {}
        self._tasks: set[asyncio.Task] = set()

    def get_job(self, job_id: str) -> RecordJob | None:
        return self._jobs.get(job_id)

    def latest_for_video(self, video_id: str, locale: str = "es-419", revision: str | None = None) -> RecordJob | None:
        matches = [j for j in self._jobs.values() if j.video_id == video_id and j.locale == locale
                   and (revision is None or j.revision == revision)]
        return matches[-1] if matches else None

    def list_jobs(self, *, active: bool = True) -> list[RecordJob]:
        """Jobs activos y terminados en las últimas 24 h, o todos si active=False."""
        jobs = list(self._jobs.values())
        if not active:
            return list(reversed(jobs))
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
        return [
            job for job in reversed(jobs)
            if job.state in (RecordState.queued, RecordState.rendering, RecordState.publishing)
            or (job.finished_at is not None and job.finished_at >= cutoff)
        ]

    def submit(
        self,
        video: ExplainerVideo,
        *,
        duration: str = "10",
        publish: bool = False,
        privacy: str = "private",
        account_selector: str | None = None,
        account_selectors: list[str] | None = None,
        formats: list[str] | tuple[str, ...] | None = None,
        account_formats: dict[str, list[str] | tuple[str, ...]] | None = None,
        thumbnail: str | None = None,
        publication_hold: bool = False,
        thumbnail_snapshot: dict | None = None,
    ) -> RecordJob:
        # un canal (account_selector) o varios (account_selectors), sin repetir
        selectors = list(dict.fromkeys([*(account_selectors or []), *([account_selector] if account_selector else [])]))
        from src.core.task_ownership import task_is_owned
        if task_is_owned('editorial-preparation', video.video_id):
            raise ValueError('Espera a que termine la preparación editorial')
        if not video.ready:
            raise ValueError(f"{video.video_id} no está listo (estado: {video.status})")
        if video.design == "atlas-en-movimiento":
            validate_atlas_episode_entry(video.path)
        if duration not in DURATIONS:
            raise ValueError(f"duración inválida: {duration} (usa {', '.join(DURATIONS)})")
        if privacy not in ("private", "unlisted", "public"):
            raise ValueError(f"privacidad inválida: {privacy}")
        if publish:
            if duration != "full":
                raise ValueError("publicar requiere una grabación completa (duration='full')")
            if not video.publish_ready:
                if not video.youtube_title.strip():
                    raise ValueError(f"{video.video_id} no tiene título de YouTube (youtube_title) en {video.locale}")
                raise ValueError(f"{video.video_id}: completa los metadatos de publicación de {video.locale}")
            if not selectors:
                raise ValueError("publish=true requiere al menos un canal ('youtube:alias', ...)")
            for selector in selectors:
                platform = selector.split(":", 1)[0]
                if platform not in PLATFORM_FORMAT:
                    raise ValueError(f"plataforma no soportada: {platform}")
        resolved_account_formats: dict[str, tuple[str, ...]] = {}
        if publish and account_formats is not None:
            for selector in selectors:
                selected = set(account_formats[selector] if selector in account_formats else ("16x9",))
                unknown = selected - set(FORMATS)
                if unknown:
                    raise ValueError(f"formato inválido para {selector}: {', '.join(sorted(unknown))}")
                if not selected:
                    raise ValueError(f"elige al menos un formato para {selector}")
                resolved_account_formats[selector] = tuple(fmt for fmt in FORMATS if fmt in selected)
            resolved_formats = tuple(
                fmt for fmt in FORMATS
                if any(fmt in values for values in resolved_account_formats.values())
            )
        else:
            resolved_formats = resolve_formats(formats, selectors if publish else [])
            if publish:
                resolved_account_formats = {
                    selector: (PLATFORM_FORMAT[selector.split(":", 1)[0]],)
                    for selector in selectors
                }
        allowed = RECORDING_FORMATS.get(video.design)
        if allowed and (unsupported := set(resolved_formats).difference(allowed)):
            raise ValueError(f"{video.design} no admite: {', '.join(sorted(unsupported))}")
        layout = layout_for_settings(settings)
        cards = None
        if layout.schema_version >= 3:
            managed_recording_category(video.path, settings.templates_dir, layout.productions_dir)
            if allowed and video.edition_path is None:
                cards = read_cards(video)
        if video.edition_path is not None and any(
            job.video_id == video.video_id and job.locale == video.locale and job.revision == video.revision
            and job.state in (RecordState.queued, RecordState.rendering, RecordState.publishing)
            for job in self._jobs.values()
        ):
            raise ValueError("Espera a que termine la grabación de esta edición antes de crear otra")
        job = RecordJob(
            job_id=uuid.uuid4().hex[:12],
            video_id=video.video_id,
            category_path=video.category_path,
            duration=duration,
            publish=publish,
            privacy=privacy,
            account_selector=selectors[0] if selectors else None,
            account_selectors=selectors,
            account_formats=resolved_account_formats,
            formats=resolved_formats,
            thumbnail=thumbnail,
            locale=video.locale,
            revision=video.revision,
            title=video.youtube_title or video.title,
            publication_hold=publication_hold,
            cards=cards,
        )
        from src.core.prepared_video_deletion import writing

        # Keep the lease from submission through completion, across API/worker processes.
        lease = writing(video.video_id)
        lease.__enter__()
        try:
            variants = thumbnails.youtube_specs(video) if duration == "full" or thumbnail is not None else {}
            if variants:
                if thumbnail is not None:
                    thumbnails.choose_youtube(video, thumbnail, variants)
                job.thumbnail = thumbnails.chosen_youtube_option(video, variants)
                if duration == "full" and thumbnail_snapshot is None:
                    from src.core.explainer.static_thumbnails import recording_snapshot

                    thumbnail_snapshot = recording_snapshot(video, variants)
            elif thumbnail is not None:
                thumbnails.choose(video, thumbnail)
            job.thumbnail_snapshot = thumbnail_snapshot
            if thumbnail_snapshot:
                job.thumbnail = thumbnail_snapshot["option"]
            task = asyncio.create_task(self._run(job, video))
        except BaseException:
            lease.__exit__(None, None, None)
            raise
        self._jobs[job.job_id] = job
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        task.add_done_callback(lambda _: lease.__exit__(None, None, None))
        return job

    def forget_jobs_for_video(self, video_id: str) -> None:
        for job_id in [job.job_id for job in self._jobs.values() if job.video_id == video_id]:
            self._jobs.pop(job_id, None)

    async def wait(self, job_id: str) -> RecordJob:
        """Espera a que un job termine (útil en tests y scripts)."""
        while True:
            job = self._jobs[job_id]
            if job.state in (RecordState.done, RecordState.failed):
                return job
            await asyncio.sleep(0.01)

    async def _run(self, job: RecordJob, video: ExplainerVideo) -> None:
        async with self._slots:
            try:
                if video.edition_path is not None:
                    from src.core.explainer.editions.packaging import load_native, resolve_video
                    video = resolve_video(video, job.locale, job.revision)
                    if job.duration == "full" and load_native(video.edition_path) is None:
                        raise ValueError("Prepara las tres miniaturas de esta edición antes de grabar el video completo")
                    if not video.ready or (job.publish and not video.publish_ready):
                        raise ValueError("La edición cambió mientras esperaba; revisa su preparación antes de continuar")
                    job.title = video.youtube_title or video.title
                await self._run_locked(job, video)
            except Exception as exc:  # noqa: BLE001 - el job guarda el error
                from src.adapters.private_media.client import PrivateMediaAttemptUnavailable, PrivateMediaTransportInterrupted

                job.state = RecordState.failed
                job.error = str(exc)[-800:]
                job.retry_private_transport = isinstance(exc, PrivateMediaTransportInterrupted)
                job.private_attempt_unavailable = isinstance(exc, PrivateMediaAttemptUnavailable)
                logger.error("explainer_record_failed", video_id=job.video_id, error=job.error)
            finally:
                job.finished_at = datetime.now(timezone.utc)
                if job.duration == "full":
                    successful = sum(bool(r.get("url")) for r in job.publish_results)
                    failed = len(job.publish_results) - successful
                    if job.state == RecordState.failed:
                        title, severity = "Falló la grabación o publicación", "error"
                    elif failed:
                        title, severity = "Publicación parcial", "warning"
                    elif job.publish:
                        title, severity = "Video publicado", "info"
                    else:
                        title, severity = "Video listo", "info"
                    message = (
                        f"{video.youtube_title or video.title}: {successful} publicación(es) realizadas, "
                        f"{failed} fallidas."
                        if job.publish else f"{video.youtube_title or video.title} terminó de grabarse."
                    )
                    try:
                        await notification_tracker.create(Notification(
                            type="video_failed" if job.state == RecordState.failed else "video_ready",
                            severity=severity, title=title, message=message,
                            job_id=job.scheduled_job_id,
                        ))
                    except Exception as exc:  # una notificación no debe alterar el resultado
                        logger.warning("explainer_notification_failed", video_id=job.video_id, error=str(exc))

    async def _run_locked(self, job: RecordJob, video: ExplainerVideo) -> None:
        started = time.monotonic()
        render_dir = (video.edition_path or video.path) / "render"
        seconds = job.seconds
        src_dir = render_dir / "preview" if seconds else render_dir
        profile_layout = layout_for_settings(settings)
        direct = profile_layout.schema_version >= 2
        managed_v3 = profile_layout.schema_version >= 3
        bundled = managed_v3 and shared_demo(settings.templates_dir, video.video_id) == video.path
        render_category = (managed_recording_category(video.path, settings.templates_dir, profile_layout.productions_dir)
                           if managed_v3 else video.category_path)
        from src.core.schedule import recovery

        assignment = recovery.attempt.get()
        recording_id = assignment.id if assignment else uuid.uuid4().hex[:8]
        job.recording_id = recording_id
        log_path = None
        if direct:
            from src.core.content_registry import get_video, upsert_video
            from src.core.execution_logs import register_execution_log
            existing = get_video(video.video_id)
            if existing is None:
                await upsert_video(video.video_id, video.video_id, details={"title": video.title})
                existing = get_video(video.video_id)
            log_ref = await register_execution_log(
                f"logs/videos/{video.video_id}/recordings/{recording_id}.log", kind="recording",
                production_id=existing["production_id"], video_id=video.video_id,
            )
            job.log_id = log_ref.log_id
            log_path = log_ref.path
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.touch(exist_ok=True)
            src_dir = (profile_layout.runtime_dir / "recordings" / video.video_id / recording_id
                       if profile_layout.schema_version >= 3 else
                       self._output_root / video.video_id / (f"preview-{seconds}s" if seconds else recording_id))
            if profile_layout.schema_version >= 3:
                from src.adapters.data.runtime_paths import assert_profile_path
                assert_profile_path(src_dir)
            src_dir.mkdir(parents=True, exist_ok=True)

        job.state = RecordState.rendering
        signature = render_signature(video, cards=job.cards) if job.cards is not None else render_signature(video)
        def final_path(fmt: str) -> Path:
            return profile_layout.renders_dir / video_key(
                render_category, video.video_id, recording_id, fmt, preview=bool(seconds),
            )

        def already_moved(fmt: str) -> bool:
            if not assignment or not managed_v3:
                return False
            dst = final_path(fmt)
            assert_profile_path(dst)
            src = src_dir / render_filename(video.video_id, fmt, seconds)
            staged_stamp = src.with_suffix(src.suffix + ".sha256")
            return dst.is_file() and not dst.is_symlink() and (
                render_current(dst, signature)
                or (staged_stamp.is_file() and staged_stamp.read_text().strip() == signature)
            )

        moved = {fmt for fmt in job.formats if already_moved(fmt)}
        missing = tuple(f for f in job.formats if f not in moved and not render_current(
            src_dir / render_filename(video.video_id, f, seconds), signature,
        ))
        if missing:
            job.started_at = datetime.now(timezone.utc)
            render_started = time.monotonic()

            def on_output(line: str) -> None:
                _consume_render_line(job, line, render_started)
                if log_path is not None:
                    with log_path.open("a", encoding="utf-8") as log:
                        log.write(line.rstrip("\n") + "\n")

            try:
                parameters = list(inspect.signature(self._render).parameters.values())
                supports_callback = any(
                    parameter.name == "on_output" or parameter.kind == inspect.Parameter.VAR_KEYWORD
                    for parameter in parameters
                )
            except (TypeError, ValueError):
                supports_callback = False
                parameters = []
            kwargs = {"on_output": on_output} if supports_callback else {}
            if direct:
                if not any(p.name == "output_dir" or p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters):
                    raise RenderError("El grabador no admite el destino del perfil v2")
                kwargs["output_dir"] = src_dir
            if video.edition_path is not None:
                if not any(p.name == "edition_path" or p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters):
                    raise RenderError("El grabador no admite revisiones por idioma")
                kwargs["edition_path"] = video.edition_path
            if job.cards is not None:
                if not any(p.name == "cards" or p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters):
                    raise RenderError("El grabador no admite las tarjetas del video")
                kwargs["cards"] = job.cards
            await self._render(video.video_id, seconds, missing, **kwargs)
            for fmt in missing:
                stamp_render(src_dir / render_filename(video.video_id, fmt, seconds), signature)
        else:
            job.started_at = datetime.now(timezone.utc)
        job.progress = 1.0
        job.eta_seconds = 0

        out_dir = ((video.edition_path or video.path) if profile_layout.schema_version >= 3 else
                   src_dir if direct else self._output_root / video.category_path / video.design / video.video_id)
        if managed_v3 and (bundled or video.design in RECORDING_FORMATS):
            out_dir = profile_layout.data_dir / "explainer" / "recordings" / video.video_id / recording_id
            assert_profile_path(out_dir)
        if not direct:
            out_dir = out_dir / (f"preview-{seconds}s" if seconds else recording_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        job.output_dir = str(out_dir)
        format_paths = {}
        for fmt in job.formats:
            if fmt in moved:
                dst = final_path(fmt)
                stamp_render(dst, signature)
                job.outputs.append(str(dst))
                format_paths[fmt] = dst
                continue
            src = src_dir / render_filename(video.video_id, fmt, seconds)
            if not src.exists():
                raise RenderError(f"falta el archivo renderizado: {src.name}")
            dst = (profile_layout.renders_dir / video_key(render_category, video.video_id, recording_id, fmt, preview=bool(seconds))
                   if profile_layout.schema_version >= 3 else out_dir / src.name)
            if src.resolve() != dst.resolve():
                if profile_layout.schema_version >= 3:
                    assert_profile_path(dst)
                dst.parent.mkdir(parents=True, exist_ok=True)
                if profile_layout.schema_version >= 3:
                    assert_profile_path(dst)
                    if dst.exists():
                        raise FileExistsError("El render ya existe; no se reemplaza un máster")
                    from src.adapters.data.render_storage import move_completed_render
                    move_completed_render(src, dst)
                    stamp_render(dst, signature)
                else:
                    shutil.copy2(src, dst)
            job.outputs.append(str(dst))
            format_paths[fmt] = dst

        if seconds:
            if direct:
                from src.core.content_registry import register_recording
                await register_recording(video.video_id, recording_id, outputs=[Path(p) for p in job.outputs],
                                         log_id=job.log_id, duration=job.duration, locale=video.locale,
                                         revision=video.revision, title=video.youtube_title or video.title)
            job.render_seconds = round(time.monotonic() - started, 1)
            job.state = RecordState.done
            return
        if profile_layout.schema_version >= 3:
            _refresh_v3_manifest(video, format_paths)
        # En v1 se comprime una copia: el original sigue en render/.
        # En v2 el único archivo es el máster; se conserva sin recomprimir.
        if not direct:
            for output in job.outputs:
                await compress_for_publishing(Path(output), keep_master=False)
        job.render_seconds = round(time.monotonic() - started, 1)
        if direct:
            from src.core.content_registry import register_recording
            await register_recording(video.video_id, recording_id, outputs=[Path(p) for p in job.outputs],
                                     log_id=job.log_id, duration=job.duration, locale=video.locale,
                                     revision=video.revision, title=video.youtube_title or video.title)

        variants = thumbnails.youtube_specs(video)
        if (variants or job.thumbnail_snapshot) and profile_layout.schema_version >= 3:
            thumbnail_dir = next(iter(format_paths.values())).parent
        elif managed_v3 and (bundled or video.design in RECORDING_FORMATS):
            thumbnail_dir = out_dir
        elif profile_layout.schema_version >= 3 and video.edition_path is not None:
            # A later A/B/C choice must not replace a thumbnail already queued
            # with an older recording, even inside the same language revision.
            thumbnail_dir = next(iter(format_paths.values())).parent
        else:
            thumbnail_dir = preview_directory(video.path) if profile_layout.schema_version >= 3 else out_dir
        thumbnail_dir.mkdir(parents=True, exist_ok=True)
        if variants or job.thumbnail_snapshot:
            from src.core.explainer import static_thumbnails

            selection = job.thumbnail or thumbnails.chosen_youtube_option(video, variants)
            if job.thumbnail_snapshot:
                thumbnail = await asyncio.to_thread(
                    static_thumbnails.export_snapshot, video, variants, job.thumbnail_snapshot, thumbnail_dir,
                )
            else:
                thumbnail = await asyncio.to_thread(static_thumbnails.export, video, variants, selection, thumbnail_dir)
            if thumbnail is None:
                raise RenderError("No se pudo exportar la miniatura de YouTube elegida")
            if "9x16" in job.formats:
                await self._portrait_thumbnail(video, thumbnail_dir, job.formats, thumbnails.chosen_option(video))
        else:
            thumbnail = await self._thumbnail(video, thumbnail_dir, job.formats)
        job.scheduled_job_id = await self._register_for_scheduling(
            video, out_dir, job.formats, job.render_seconds, thumbnail, recording_id=recording_id,
            format_paths=format_paths if profile_layout.schema_version >= 3 else None,
            publication_hold=job.publication_hold,
        )

        if not job.publish:
            job.state = RecordState.done
            return

        job.state = RecordState.publishing
        facade = self._publisher_getter()
        failures: list[str] = []
        pinned_comment = _pinned_comment(video)
        published_count = 0
        async def publish_channel_locked(selector: str) -> None:
            nonlocal published_count
            platform, alias = selector.split(":", 1)
            title, description, tags = _copy_for(video, platform)
            selected_formats = job.account_formats.get(selector) or (PLATFORM_FORMAT[platform],)
            for fmt in selected_formats:
                extra = {"thumbnail_path": thumbnail} if platform == "youtube" and thumbnail else {}
                if platform == "youtube" and video.youtube_category_id is not None:
                    extra["youtube_category_id"] = video.youtube_category_id
                if platform == "youtube" and video.edition_path is not None:
                    extra["language"] = video.locale
                if platform == "youtube" and pinned_comment:
                    extra["comment_text"] = pinned_comment
                queue_entry = await queue_repository.start_direct(
                    job.scheduled_job_id, platform, alias, format=fmt
                )
                if platform == "tiktok":
                    extra["idempotency_key"] = queue_entry.idempotency_key or f"schedule:{queue_entry.entry_id}"
                try:
                    result = await facade.publish_video(
                        video_path=format_paths[fmt],
                        title=title,
                        description=description,
                        tags=tags,
                        account_selector=selector,
                        privacy=job.privacy,
                        **extra,
                    )
                except Exception as exc:  # noqa: BLE001 - un canal caído no frena a los demás
                    failures.append(f"{selector} ({fmt}): {exc}")
                    job.publish_results.append({
                        "account_selector": selector, "format": fmt, "error": str(exc)[:300]
                    })
                    await queue_repository.mark_failed(queue_entry.entry_id, str(exc)[:500])
                    logger.error(
                        "explainer_publish_failed", video_id=job.video_id, selector=selector,
                        format=fmt, error=str(exc),
                    )
                    continue
                entry = {
                    "account_selector": selector, "format": fmt,
                    "post_id": result.post_id, "url": result.url,
                    "platform": result.platform, "account_alias": result.account_alias,
                }
                if platform in ("youtube", "instagram", "facebook"):
                    entry["thumbnail"] = (getattr(result, "raw_response", None) or {}).get("thumbnail")
                published_count += 1
                job.publish_results.append(entry)
                job.publish_result = job.publish_result or entry
                await queue_repository.mark_published(queue_entry.entry_id, result.post_id, result.url)
                await record_published_video(
                    platform=result.platform, alias=result.account_alias,
                    post_id=result.post_id, url=result.url, title=title,
                    job_id=job.scheduled_job_id,
                )
                if platform == "youtube" and pinned_comment and result.raw_response.get("comment_posted") is False:
                    try:
                        await notification_tracker.create(Notification(
                            type="video_failed", severity="warning", title="Comentario de YouTube pendiente",
                            message=f"El video se publicó en YouTube, pero no se pudo añadir el comentario: {result.url}",
                            job_id=job.scheduled_job_id, account_alias=alias,
                        ))
                    except Exception as exc:
                        logger.warning("explainer_comment_notification_failed", error=str(exc))
        channel_slots = asyncio.Semaphore(settings.publish_max_concurrent_uploads)

        async def publish_channel(selector: str) -> None:
            async with channel_slots:
                await publish_channel_locked(selector)

        await asyncio.gather(*(publish_channel(selector) for selector in job.account_selectors))
        if failures and published_count == 0:
            raise RuntimeError("no se publicó en ningún canal: " + "; ".join(failures))
        job.error = "; ".join(failures) or None
        job.state = RecordState.done

    async def _thumbnail(
        self, video: ExplainerVideo, out_dir: Path, formats: tuple[str, ...] = ("16x9",),
    ) -> Path | None:
        """Captura de nuevo la miniatura elegida (los textos pueden haber cambiado) y la copia a la salida.

        Si el diseño no tiene intros o la captura falla, el video se graba igual, sin miniatura propia.
        """
        option = thumbnails.chosen_option(video)
        if self._render_thumbnail is None or option not in thumbnails.intro_specs(video):
            return None
        try:
            await self._render_thumbnail(video, (option,))
        except thumbnails.ThumbnailError as exc:
            logger.warning("explainer_thumbnail_failed", video_id=video.video_id, error=str(exc))
            return None
        dest = out_dir / "thumbnail.jpg"
        shutil.copy2(thumbnails.thumbnail_file(video, option), dest)
        shutil.copy2(dest, out_dir / "thumbnail-16x9.jpg")
        await self._portrait_thumbnail(video, out_dir, formats, option)
        return dest

    async def _portrait_thumbnail(self, video, out_dir, formats, option):
        if ("9x16" in formats and self._render_thumbnail is not None
                and "orientation" in inspect.signature(self._render_thumbnail).parameters
                and option in thumbnails.intro_specs(video)):
            try:
                await self._render_thumbnail(video, (option,), orientation="9x16")
                shutil.copy2(
                    thumbnails.thumbnail_file(video, option, "9x16"), out_dir / "thumbnail-9x16.jpg",
                )
            except thumbnails.ThumbnailError as exc:
                # La publicación obtiene un cuadro de la intro del MP4 si falla esta captura.
                logger.warning("explainer_portrait_thumbnail_failed", video_id=video.video_id, error=str(exc))

    async def _register_for_scheduling(
        self, video: ExplainerVideo, out_dir: Path, formats: tuple[str, ...], render_seconds: float,
        thumbnail: Path | None = None,
        recording_id: str | None = None,
        format_paths: dict[str, Path] | None = None,
        publication_hold: bool = False,
    ) -> str:
        """Registra la grabación completa como job empaquetado en job_tracker.

        Así los horarios de la categoría (slot.niche_filter = 'node_tech', etc.)
        la encuentran con el mismo `_pick_oldest_ready_job` que los videos del
        pipeline, y `publish_entry` resuelve su archivo y su texto.
        """
        job_id = f"explainer-{video.video_id}-{recording_id or uuid.uuid4().hex[:8]}"
        layout = layout_for_settings(settings)
        logs = (layout.logs_dir / "videos" / video.video_id / "recordings" / (recording_id or "unknown")
                if layout.schema_version >= 3 else out_dir / "logs")
        logs.mkdir(parents=True, exist_ok=True)
        # mismos textos (y misma limpieza) que la publicación inmediata
        copies = {platform: _copy_for(video, platform) for platform in ("youtube", "facebook", "tiktok", "instagram")}
        if not video.tiktok_caption:   # sin caption propio, TikTok lleva el título (no la descripción larga)
            text = _clean(video.youtube_title)
            tags = [h for h in (strip_emojis(h) for h in video.tiktok_hashtags or video.youtube_tags) if h.strip("#")]
            copies["tiktok"] = (text, text, tags)
        summary = {
            "job_id": job_id,
            "video_id": video.video_id,
            "locale": video.locale,
            "revision": video.revision,
            "language": video.locale,
            "youtube_category_id": video.youtube_category_id,
            "pinned_comment": _pinned_comment(video),
            "platform_copies": {
                platform: {"title": title, "description": description, "tags": tags}
                for platform, (title, description, tags) in copies.items()
            },
        }
        (logs / "08_resumen_final.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

        now = datetime.now(timezone.utc)
        # La Biblioteca muestra "Generado en …" con generation_seconds: acá es el tiempo de grabación.
        created = datetime.fromtimestamp(now.timestamp() - render_seconds, timezone.utc).isoformat()
        file_paths = {
            platform: str(format_paths[fmt] if format_paths is not None else out_dir / f"{video.video_id}-{fmt}.mp4")
            for platform, fmt in (("youtube", "16x9"), ("tiktok", "9x16"), ("instagram", "9x16"))
            if fmt in formats
        }
        if "9x16" in formats:
            file_paths["reels"] = str(format_paths["9x16"] if format_paths is not None else out_dir / f"{video.video_id}-9x16.mp4")
        if thumbnail:
            file_paths["thumbnail"] = str(thumbnail)   # la sube publish_entry al publicar en YouTube
        manifest_path = video.path / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        publication_fields = ({"publication_hold": True,
                               "publication_hold_reason": str(manifest.get("publication_hold_reason") or "manual_hold")[:120]}
                              if manifest.get("publication_hold") is True else {})
        if publication_hold:
            publication_fields = {"publication_hold": True, "publication_hold_reason": "Explicit stage schedule; selected channels only"}
        if video.edition_path is not None:
            # Category schedules have no market/channel binding. Only the
            # accounts explicitly chosen for this native recording may upload it.
            # start_direct records those uploads separately and does not use this
            # automatic-scheduling hold.
            publication_fields = {
                "publication_hold": True,
                "publication_hold_reason": f"Selecciona los canales de {video.locale}; los horarios generales no determinan el idioma.",
            }
        await collection("jobs").insert({
            **publication_fields,
            "job_id": job_id,
            "category": video.category_path,
            "title": video.youtube_title or video.title,
            "stage": JobStage.PACKAGED.value,
            "output_dir": str(out_dir),
            "log_dir": str(logs),
            "errors": [],
            "created_at": created,
            "updated_at": now.isoformat(),
            "generation_seconds": render_seconds,
            "duration_seconds": video.duration_seconds,
            "file_paths": file_paths,
            "format_paths": {
                fmt: str(format_paths[fmt] if format_paths is not None else out_dir / f"{video.video_id}-{fmt}.mp4") for fmt in formats
            },
            "ready_formats": [k for k in file_paths if k != "thumbnail"],
            "formats": list(formats),
            "source": "explainer",
            "video_id": video.video_id,
            "design": video.design,
            "locale": video.locale,
            "revision": video.revision,
        })
        logger.info("explainer_job_registered", job_id=job_id, category=video.category_path)
        return job_id

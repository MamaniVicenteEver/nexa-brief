"""Remotion adapter — renderiza el video de letras frame-por-frame vía Node/React.

Motor alternativo a PlaywrightFFmpegAdapter, seleccionable por niche (ver
factory.py). Calidad sensiblemente mejor (sin artefactos de captura de
pantalla en vivo) a cambio de un render mucho más lento — 40min-2h+ para
~4min de video, según los benchmarks documentados en el README de
nexa-brief-remotion. Trade-off aceptado explícitamente para las niches que
declaren recorder_engine="remotion" en niches.json.

Reutiliza config.json/lyrics.json/song.mp3/<bg asset> que html_generator,
lyrics_transcriber y resource_fetcher ya dejaron en output_dir antes de que
el pipeline llegue a este stage (config_driven_template branch, ver
pipeline.py) — no hace falta ninguna plomería de datos nueva.

Hoy solo produce un archivo 16:9 (youtube_path); reels_path/tiktok_path
apuntan al MISMO archivo (sin crop ni render aparte) — decisión explícita
para esta primera integración. Ver el comentario en record() marcando el
punto de extensión para cuando se quiera derivar un 9:16 real.

Dónde corre el render es seleccionable vía settings.remotion_render_target
("local" | "aws"), sin tocar código — ver record(): arma los mismos props
(config/lyrics/audio/bg/duración) y solo cambia qué script Node invoca:
scripts/render-node.mjs (local, subproceso en esta máquina) o
scripts/render-lambda.mjs (AWS Lambda — sube los assets del job a S3 vía
URL prefirmada, dispara el render, y descarga el resultado a un path local
normal; ver nexa-brief-docs/guia_migracion_remotion_lambda.md).
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

import structlog

from src.config.exceptions import RecordingError
from src.config.settings import settings
from src.adapters.recorder.infrastructure.subprocess_progress import parse_remotion_event, run_with_progress
from src.core.ports.recorder_port import RecorderPort, RecordingResult
from src.adapters.recorder.infrastructure.render_workspace import render_workspace
from src.core.progress import report_step_progress

if TYPE_CHECKING:
    from src.config.niche_config import NicheConfig

logger = structlog.get_logger(__name__)

_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv"}

# template_id (niche_cfg.template.template_id, ver niche_config.py) -> id de
# Composition en nexa-brief-remotion/index.js. "lyrics-neon" es especial:
# tiene DOS composiciones (fondo imagen vs. video) resueltas por extensión de
# archivo, comportamiento preexistente que se preserva tal cual. El resto es
# una relación 1:1 explícita — cualquier template_id sin entrada acá todavía
# no tiene su composición Remotion portada (ver plan de porting en
# nexa-brief-docs), así que se rechaza con un error claro en vez de fallar
# silenciosamente o inferir algo por descarte.
_SINGLE_COMPOSITION_BY_TEMPLATE_ID: dict[str, str] = {
    "lyrics-impact": "LyricsImpact",
    "lyrics-romantic": "LyricsRomantic",
    "lyrics-manifiesto": "Manifiesto",
    "lyrics-resaltado": "PaginaSubrayada",
    "lyrics-suave": "LetrasSuaves",
    "lyrics-triste": "BajoLaLluvia",
    "lyrics-latido": "LatidoEnVivo",
    "lyrics-calado": "LetrasCaladas",
    "lyrics-expediente": "HiloRojo",
    "01-image-bg": "ImageBg",
    "motion-backdrop": "MotionBackdrop",
    "living-landscape": "PaisajeVivo",
    "subject-spotlight": "ReflectorEpico",
}

# Límite de renders Remotion simultáneos en TODO el servidor — separado del
# semáforo de max_concurrent_recordings (ese es para Playwright, mucho más
# corto y con otro perfil de CPU/RAM; ver settings.remotion_max_concurrent_renders).
_semaphore: asyncio.Semaphore | None = None


def _get_render_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(settings.remotion_max_concurrent_renders)
    return _semaphore


def _last_json_line(raw: str) -> dict | None:
    """Última línea de progreso emitida por render-node.mjs, para loguear
    contexto útil (cuántos frames se llegaron a renderizar) si el proceso
    termina con exit code != 0."""
    lines = [line for line in raw.splitlines() if line.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except ValueError:
        return None


def _resolve_composition_id(niche_cfg: "NicheConfig", *, background: str | None = None) -> str | None:
    """`None` si el niche todavía no tiene una composición Remotion portada."""
    bg_filename = background or niche_cfg.template.media_src_filename
    template_id = niche_cfg.template.template_id
    if template_id == "lyrics-neon":
        # Comportamiento preexistente, preservado tal cual: la familia neón
        # tiene dos composiciones (fondo imagen vs. video) elegidas por
        # extensión de archivo, no por template_id directo.
        return "NeonLetrasVideo" if Path(bg_filename).suffix.lower() in _VIDEO_EXTENSIONS else "NeonLetras"
    return _SINGLE_COMPOSITION_BY_TEMPLATE_ID.get(template_id)


def supports_niche(niche_cfg: "NicheConfig") -> bool:
    """Usado por el router para validar un override a recorder_engine='remotion'
    antes de aceptar el job (ver videos.py) — sin duplicar el mapeo de arriba."""
    return _resolve_composition_id(niche_cfg) is not None


def _native_asset(root: Path, relative: str) -> Path:
    """Resolve only materialized public files declared by the project marker."""
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise RecordingError("RemotionAdapter: ruta nativa inválida.")
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts:
        raise RecordingError("RemotionAdapter: ruta nativa fuera del proyecto.")
    candidate = root / path
    if not candidate.resolve().is_relative_to(root.resolve()) or not candidate.is_file():
        raise RecordingError(f"RemotionAdapter: falta el recurso nativo {relative}.")
    current = root
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise RecordingError("RemotionAdapter: enlace en recurso nativo.")
    return candidate


class RemotionAdapter(RecorderPort):
    """Invoca scripts/render-node.mjs (nexa-brief-remotion) como subproceso Node."""

    async def record(
        self,
        html_path: Path,
        audio_path: Path,
        output_dir: Path,
        duration_seconds: int,
        niche_cfg: "NicheConfig | None" = None,
        render_target: str | None = None,
    ) -> RecordingResult:
        effective_render_target = settings.effective_recording_target(
            render_target, legacy_target=settings.remotion_render_target,
        )
        if effective_render_target == "vps":
            raise RecordingError("El grabador Remotion de este diseño aún no admite el VPS.")
        if niche_cfg is None:
            raise RecordingError("RemotionAdapter requiere niche_cfg (necesita template.media_src_filename).")

        # El audio acompaña a config/lyrics en assets/ para jobs v2 nuevos.
        input_dir = audio_path.parent if (audio_path.parent / "config.json").is_file() else html_path.parent
        marker_path = html_path.parent / ".nodemotion-render.json"
        marker = json.loads(marker_path.read_text(encoding="utf-8")) if marker_path.is_file() else {}
        native_urls = marker.get("data_urls") or {}
        if native_urls:
            input_dir = html_path.parent
            config_path = _native_asset(input_dir, native_urls["config"])
            native_audio = _native_asset(input_dir, native_urls["audio"])
            if native_audio.resolve() != audio_path.resolve():
                raise RecordingError("RemotionAdapter: el audio no coincide con el proyecto materializado.")
        else:
            config_path = input_dir / "config.json"
        if not config_path.exists():
            raise RecordingError(
                f"RemotionAdapter: falta config.json en {output_dir} "
                "(¿corrió html_generator antes de este stage?)."
            )

        bg_filename = native_urls.get("background") or niche_cfg.template.media_src_filename
        if native_urls.get("background"):
            _native_asset(input_dir, bg_filename)
        composition_id = (_resolve_composition_id(niche_cfg, background=bg_filename)
                          if native_urls else _resolve_composition_id(niche_cfg))
        if composition_id is None:
            raise RecordingError(
                f"RemotionAdapter: no hay composición Remotion mapeada para "
                f"template_id={niche_cfg.template.template_id!r} — todavía no fue portado (ver "
                "_SINGLE_COMPOSITION_BY_TEMPLATE_ID en remotion_adapter.py)."
            )

        effective_duration_seconds = duration_seconds
        debug_cap = settings.remotion_debug_max_duration_seconds

        props: dict = {
            "configData": json.loads(config_path.read_text(encoding="utf-8")),
            "audioSrc": native_urls["audio"] if native_urls else audio_path.name,
            "bgSrc": bg_filename,
        }

        if niche_cfg.template.requires_lyrics:
            # Camino existente (neon/impact/romantic): estos templates SÍ
            # dependen de lyrics.json, preservado tal cual.
            lyrics_path = (_native_asset(input_dir, native_urls["timing"])
                           if native_urls else input_dir / "lyrics.json")
            if not lyrics_path.exists():
                raise RecordingError(
                    f"RemotionAdapter: falta lyrics.json en {output_dir} "
                    "(¿corrió lyrics_transcriber antes de este stage?)."
                )
            lyrics_data = json.loads(lyrics_path.read_text(encoding="utf-8"))

            if debug_cap is not None and debug_cap < effective_duration_seconds:
                # calculateMetadata (index.js) prioriza lyricsData.metadata.audio_duration_sec
                # por sobre durationSeconds — truncar solo duration_seconds NO alcanza,
                # hay que recortar también los datos de letra o el video sigue durando
                # lo que dura la canción real.
                effective_duration_seconds = debug_cap
                lyrics_data["metadata"]["audio_duration_sec"] = debug_cap
                lyrics_data["segments"] = [
                    seg for seg in lyrics_data.get("segments", []) if seg.get("start", 0) < debug_cap
                ]
                logger.warning(
                    "remotion_debug_duration_cap_active",
                    cap_seconds=debug_cap,
                    original_duration_seconds=duration_seconds,
                )

            props["lyricsData"] = lyrics_data
            props["durationSeconds"] = effective_duration_seconds
        else:
            # ImageBg/MotionBackdrop no tienen letras (requires_lyrics=False en
            # niches.json) — sin lyricsData que truncar, el debug cap trunca
            # directo duration_seconds, y calculateMetadata (index.js) usa
            # props.durationSeconds sin más fuentes que priorizar.
            if debug_cap is not None and debug_cap < effective_duration_seconds:
                effective_duration_seconds = debug_cap
                logger.warning(
                    "remotion_debug_duration_cap_active",
                    cap_seconds=debug_cap,
                    original_duration_seconds=duration_seconds,
                )
            props["durationSeconds"] = effective_duration_seconds
        with render_workspace(output_dir, "remotion") as workspace:
            props_path = workspace / "_remotion_props.json"
            props_path.write_text(json.dumps(props), encoding="utf-8")

            video_format = niche_cfg.get_16x9_format()
            output_filename = video_format.output_filename if video_format else "youtube_video.mp4"
            youtube_path = workspace / output_filename

            common_args = [
                f"--props={props_path}",
                f"--composition={composition_id}",
                f"--output={youtube_path}",
                f"--codec={settings.remotion_codec}",
                f"--crf={settings.remotion_crf}",
                f"--timeout-ms={settings.remotion_render_timeout_seconds * 1000}",
            ]

            if effective_render_target == "aws":
                if not settings.remotion_aws_function_name or not settings.remotion_aws_serve_url:
                    raise RecordingError(
                        "RemotionAdapter: render_target='aws' pero falta "
                        "REMOTION_AWS_FUNCTION_NAME/REMOTION_AWS_SERVE_URL — correr "
                        "scripts/lambda-deploy.sh primero (ver guia_migracion_remotion_lambda.md)."
                    )
                render_script = settings.remotion_project_dir / "scripts" / "render-lambda.mjs"
                cmd = [
                    "node",
                    str(render_script),
                    *common_args,
                    f"--asset-dir={input_dir}",
                    f"--job-id={output_dir.name}",
                    f"--region={settings.remotion_aws_region}",
                    f"--function-name={settings.remotion_aws_function_name}",
                    f"--serve-url={settings.remotion_aws_serve_url}",
                    f"--frames-per-lambda={settings.remotion_aws_frames_per_lambda}",
                ]
            else:
                render_script = settings.remotion_project_dir / "scripts" / "render-node.mjs"
                cmd = [
                    "node",
                    str(render_script),
                    *common_args,
                    f"--public-dir={input_dir}",
                    f"--concurrency={settings.remotion_concurrency}",
                ]

            logger.info(
                "remotion_render_start",
                engine_target=effective_render_target,
                composition=composition_id,
                output=str(youtube_path),
                duration_seconds=effective_duration_seconds,
            )

            try:
                report_step_progress(0.0)  # waiting for the render slot is not progress
                async with _get_render_semaphore():
                    try:
                        result = await run_with_progress(
                            cmd,
                            cwd=settings.remotion_project_dir,
                            timeout=settings.remotion_render_timeout_seconds,
                            parse_progress=parse_remotion_event,
                        )
                    except asyncio.TimeoutError:
                        raise RecordingError(
                            f"Remotion render timed out after {settings.remotion_render_timeout_seconds}s "
                            f"(composition={composition_id})"
                        )
            finally:
                props_path.unlink(missing_ok=True)

            if result.returncode != 0:
                err = result.stderr_tail[-500:] or "no stderr"
                logger.error(
                    "remotion_render_failed",
                    returncode=result.returncode,
                    last_progress=_last_json_line(result.stdout_tail),
                    stderr_tail=err,
                )
                raise RecordingError(f"Remotion render failed (exit {result.returncode}): {err}")

            if not youtube_path.exists():
                raise RecordingError(f"Remotion render exited 0 pero {youtube_path} no fue creado")

            destination = output_dir / output_filename
            os.replace(youtube_path, destination)
        youtube_path = destination

        logger.info("remotion_render_done", output=str(youtube_path))

        # Por ahora Remotion solo produce 16:9 — los demás formatos declarados
        # en niches.json (ej. "reels") publican el MISMO contenido, vía hardlink
        # (packager exige que exista un archivo físico por cada
        # VideoFormat.output_filename, sin importar qué path devuelva este
        # RecordingResult — ver packager._required_files()). Extender esto
        # (ffmpeg-crop del centro, o un render nativo aparte por formato) el día
        # que se quiera un 9:16 real derivado de este motor.
        for fmt in niche_cfg.video.formats:
            fmt_path = output_dir / fmt.output_filename
            if fmt_path == youtube_path:
                continue
            fmt_path.unlink(missing_ok=True)
            fmt_path.hardlink_to(youtube_path)

        reels_format = niche_cfg.get_9x16_format()
        reels_path = (output_dir / reels_format.output_filename) if reels_format else youtube_path
        # None cuando el nicho no genera clip de TikTok — mismo contrato que
        # PlaywrightFFmpegAdapter (ver RecordingResult en recorder_port.py).
        tiktok_path = reels_path if niche_cfg.video.generate_tiktok_clip else None

        return RecordingResult(
            youtube_path=youtube_path,
            reels_path=reels_path,
            tiktok_path=tiktok_path,
            stats={
                "engine": "remotion",
                "engine_target": effective_render_target,
                "composition": composition_id,
                "duration_seconds": effective_duration_seconds,
                "debug_duration_cap_seconds": debug_cap,
            },
        )

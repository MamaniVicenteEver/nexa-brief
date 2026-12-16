"""Explainer router — API propia de las categorías con motor explainer-kit
(NodeTech, NodeHistory, NodePolitics, NodeEconomy). NodeMotion sigue en /templates.

Catálogo y grabación:
  GET  /explainer/videos[?category=]          → videos con estado, categoría y último job.
  POST /explainer/videos/{id}/record          → render + output/<categoría>/ (+ publicar si se pide).
  GET  /explainer/jobs/{job_id}               → estado de una grabación.
  POST /explainer/videos/{id}/publish-texts   → genera publish.json de un video ya producido.

Crear (tema → textos → producción con agente local, sin grabar):
  GET  /explainer/options                     → agentes y proveedores de texto disponibles.
  GET  /explainer/designs?category=           → diseños que puede usar la categoría + preview.
  POST /explainer/briefs                      → títulos/descr./gancho/esquema. No guarda nada.
  POST /explainer/productions (multipart)     → crea el video y lanza al agente (Claude Code/Codex).
  GET  /explainer/productions[?category=]     → producciones.
  GET  /explainer/productions/{id}            → una producción con la cola del log.
  POST /explainer/productions/{id}/resume     → retoma una producción incompleta o fallida.

Previsualizar:
  GET  /explainer/files/{path}                → archivos del kit y de los videos (iframe de preview).
"""

from __future__ import annotations

import hashlib
import asyncio
import gzip
import json
import shutil
import tempfile
import threading
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode, urlsplit

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, ValidationError

from src.adapters.agent.factory import AGENTS, agents_status
from src.adapters.ai.factory import TEXT_PROVIDERS, get_text_ai
from src.adapters.publishing.factory import get_publisher_facade
from src.config.exceptions import NexaBriefError
from src.config.settings import settings
from src.config.content_paths import content_key, resolve_content_key, preview_directory, is_private_content_key
from src.config.profile_layout import layout_for_settings
from src.core.categories import explainer_folders, get_category, list_categories, production_folders
from src.core.explainer.briefs import ExplainerBrief, generate_brief, generate_publish_texts, write_publish_json
from src.core.explainer.usage_traces import record_trace
from src.core.explainer import lengths, narrative, thumbnails
from src.core.explainer.publishing import review as review_package
from src.core.explainer.publishing.store import is_package, read_publish
from src.core.explainer.catalog import TEMPLATES_DIR, ExplainerVideo, get_video, list_videos
from src.core.explainer.component_preview import ComponentPreviewError, build_component_previews
from src.core.explainer.designs import KitDesign, designs_for, list_designs, load_design
from src.core.explainer.producer import ExplainerProducer
from src.core.explainer.production_templates import catalog_definition_snapshot
from src.core.explainer.recorder import ExplainerRecorder, RecordJob
from src.core.explainer.native_playback import OptionalCards, RECORDING_FORMATS, read_cards, save_cards
from src.presentation.api.security import require_internal
from src.presentation.api.schemas.component_preview_schema import (
    ComponentPreviewBatchRequest,
    ComponentPreviewBatchResponse,
)
from src.presentation.api.schemas.explainer_schema import (
    BriefRequest,
    CategoryDesignsResponse,
    DesignGroupResponse,
    DesignResponse,
    ExplainerJobResponse,
    ExplainerOptionsResponse,
    ExplainerVideoResponse,
    LengthOptionsResponse,
    LengthPresetResponse,
    NarrativeActResponse,
    NarrativeOptionResponse,
    OptionalCardsModel,
    TitleLevelResponse,
    ProductionRequest,
    ProductionResponse,
    ProviderStatus,
    PublishIssueResponse,
    PublishPackageResponse,
    PublishTextsRequest,
    PublishTextsResponse,
    RecordExplainerRequest,
    ThumbnailChoiceRequest,
    ThumbnailOptionResponse,
    ThumbnailsResponse,
)

from src.presentation.api import prepared_video_deletion as project_deletion
from src.presentation.api.prepared_video_deletion import (
    PreparedVideoDeletionPreview, PreparedVideoDeletionRequest,
)

router = APIRouter(tags=["explainer"])
logger = structlog.get_logger(__name__)

FILES_PREFIX = "/api/v1/explainer/files"
MAX_UPLOAD_BYTES = 300 * 1024 * 1024
SANDBOX_SHARED_DIRS = frozenset({"_engine", "_mapas", "_pizarra", "_avatar", "_player", "_atlas", "_vida", "_tactico"})


def is_servable(parts: tuple[str, ...]) -> bool:
    """Valida la forma de una ruta que puede servirse desde templates."""
    if not parts or any(not part or part in {".", ".."} or part.startswith(".") for part in parts):
        return False
    if "_codex" in parts:
        return False
    if is_private_content_key("/".join(parts)):
        return False
    if parts[0] == "bundled":
        from src.config.content_paths import is_public_showcase_engine_key, is_shared_template_key
        version = layout_for_settings(settings).schema_version
        if version == 1:
            # v1 packages reference the same public, repository-owned engines.
            # The Atlas episode-assets aliases belong to an active v3 profile,
            # so they must never fall back to repository files here.
            tail = parts[1:]
            private_alias = (tail[:3] == ("nodeatlas", "atlas-en-movimiento", "assets")
                             or tail[:4] == ("sandbox", "nodehistory", "atlas-en-movimiento", "assets"))
            return not private_alias and is_public_showcase_engine_key(tail)
        if version >= 3 and is_public_showcase_engine_key(parts[1:]):
            return True
        return (version >= 2 and len(parts) >= 3
                and is_shared_template_key(parts[1:]) and is_servable(parts[1:]))
    if parts[0] == "productions":
        if len(parts) > 3 and parts[3] == "languages":
            from src.core.explainer.editions.preview import public_edition_file
            return (layout_for_settings(settings).schema_version >= 2 and parts[1] in production_folders()
                    and public_edition_file(parts))
        return (layout_for_settings(settings).schema_version >= 2 and len(parts) >= 4
                and parts[1] in production_folders() and parts[3] not in {"work", "test"})
    if parts[0] == "renders":
        return layout_for_settings(settings).schema_version >= 2 and len(parts) >= 4
    if parts[:2] == ("_tools", "explainer-kit"):
        return len(parts) >= 3
    if parts[:2] == ("_tools", "player"):
        return len(parts) >= 3
    if parts[0] in explainer_folders():
        return len(parts) >= 2
    if parts[0] != "sandbox" or len(parts) < 3:
        return False
    if parts[1] == "_proto":
        return len(parts) >= 3
    if parts[1].startswith("_"):
        return False
    if parts[2] in SANDBOX_SHARED_DIRS:
        return len(parts) >= 4
    return not parts[2].startswith("_") and len(parts) >= 4


@lru_cache(maxsize=1)
def get_recorder() -> ExplainerRecorder:
    return ExplainerRecorder(publisher_getter=get_publisher_facade, thumbnail_renderer=thumbnails.render)


@lru_cache(maxsize=1)
def get_producer() -> ExplainerProducer:
    return ExplainerProducer(recorder_getter=get_recorder)


@lru_cache(maxsize=1)
def get_edition_service():
    from src.core.explainer.editions.service import EditionService
    return EditionService()


class LocalizationRequest(BaseModel):
    locale: str = Field(min_length=2, max_length=20)


class StudioEditionDelivery(BaseModel):
    source_revision: str = Field(min_length=1, max_length=100)
    source_hash: str = Field(min_length=1, max_length=128)
    output: dict


@router.get("/explainer/videos/{video_id}/localizations/{locale}/editorial-context",
            dependencies=[Depends(require_internal)])
async def studio_localization_context(video_id: str, locale: str):
    """Operator access for a Studio production without an external MCP-owned job."""
    from src.core.explainer.editions.external_editorial import editorial_context
    from src.core.explainer.editions.service import EditionError

    try:
        video, _, _, edition = get_edition_service()._prepare(video_id, locale)
        return editorial_context(video.path, edition)[0]
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.post("/explainer/videos/{video_id}/localizations/{locale}/editorial-delivery",
             dependencies=[Depends(require_internal)])
async def studio_localization_delivery(video_id: str, locale: str, body: StudioEditionDelivery):
    from src.core.explainer.editions.external_submission import submit_external
    from src.core.explainer.editions.service import EditionError

    if len(json.dumps(body.output, ensure_ascii=False)) > 1_000_000:
        raise HTTPException(status_code=413, detail="La entrega editorial excede un megabyte")
    try:
        return await submit_external(get_edition_service(), video_id, locale,
                                     body.source_revision, body.source_hash, body.output)
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.get("/explainer/videos/{video_id}/localizations/{locale}/preflight")
async def localization_preflight(video_id: str, locale: str):
    from src.core.explainer.editions.service import EditionError
    try:
        await get_edition_service().reconcile(video_id=video_id)
        return await get_edition_service().preflight(video_id, locale)
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.get("/explainer/videos/{video_id}/localizations")
async def list_localizations(video_id: str):
    from src.core.explainer.editions.service import EditionError
    try:
        await get_edition_service().reconcile(video_id=video_id)
        data = get_edition_service().list(video_id)
        for item in data["locales"]:
            if item.get("studio"):
                from src.core.explainer.editions.packaging import resolve_video, package_response
                selected = resolve_video(_video_or_404(video_id), item["locale"], item["revision"], require_current=False)
                item["studio"]["publish_package"] = package_response(selected)
                if item["studio"]["publish_package"]:
                    item["studio"]["publish_package"]["issues"] = item["studio"]["issues"]
                item["studio"]["thumbnails"] = _thumbnails(selected).model_dump()
                latest = get_recorder().latest_for_video(video_id, selected.locale, selected.revision)
                item["studio"]["last_job"] = _job_response(latest).model_dump(mode="json") if latest else None
        return data
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


class EditionApprovalRequest(BaseModel):
    revision: str = Field(pattern=r"^rev-\d{3,}$")
    artifact_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


@router.post("/explainer/videos/{video_id}/localizations/{locale}/approve")
async def approve_localization(video_id: str, locale: str, body: EditionApprovalRequest):
    from src.core.explainer.editions.packaging import resolve_video, approval_token, approve
    try:
        selected = resolve_video(_video_or_404(video_id), locale, body.revision)
        if selected.edition_path is None or approval_token(selected.edition_path) != body.artifact_sha256:
            raise ValueError("La edición cambió; vuelve a revisarla antes de aprobarla")
        approve(selected.edition_path, note="Aprobación editorial y de audio desde el estudio")
        return {"status": "approved", "locale": selected.locale, "revision": selected.revision}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/explainer/videos/{video_id}/localizations", status_code=202)
async def create_localization(video_id: str, body: LocalizationRequest):
    from src.core.explainer.editions.service import EditionError
    try:
        return await get_edition_service().submit(video_id, body.locale)
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.get("/explainer/videos/{video_id}/localizations/{locale}/usage")
async def localization_usage(video_id: str, locale: str):
    from src.core.explainer.editions.service import EditionError
    try:
        return get_edition_service().usage(video_id, locale)
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.get("/explainer/localization-jobs/{job_id}")
async def get_localization_job(job_id: str):
    from src.core.explainer.editions.service import EditionError
    try:
        await get_edition_service().reconcile(job_id=job_id)
        return get_edition_service().get_job(job_id)
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.post("/explainer/localization-jobs/{job_id}/resume", status_code=202)
async def resume_localization_job(job_id: str):
    from src.core.explainer.editions.service import EditionError
    try:
        return await get_edition_service().resume(job_id)
    except EditionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


def _video_preview_url(video: ExplainerVideo) -> str:
    rel = (content_key(video.path) if layout_for_settings(settings).schema_version >= 2
           else video.path.relative_to(TEMPLATES_DIR).as_posix())
    return f"{FILES_PREFIX}/{rel}/index.html"


def _poster_url(video: ExplainerVideo) -> str | None:
    """Portada render/poster.jpg (kit.py poster); ?v= cambia si se regenera."""
    if video.design in RECORDING_FORMATS:
        chosen = _thumbnails(video)
        if (option := next((item for item in chosen.options if item.option == chosen.chosen), None)) and option.url:
            return option.url
    poster = preview_directory(video.path) / "poster.jpg"
    if not poster.exists():
        return None
    if layout_for_settings(settings).schema_version >= 2:
        base = f"{FILES_PREFIX}/{content_key(poster)}"
    else:
        base = _video_preview_url(video).replace("/index.html", "/render/poster.jpg")
    return f"{base}?v={int(poster.stat().st_mtime)}"


def _render_video_url(video: ExplainerVideo, fmt: str) -> str | None:
    """render/<video>-<fmt>.mp4 del video, si ya se grabó."""
    from src.core.explainer.render_paths import latest_render
    path = latest_render(video.path, fmt, design=video.design)
    if path is None:
        return None
    return f"{FILES_PREFIX}/{content_key(path)}"


def _design_demo(design: KitDesign, *, catalog: list[ExplainerVideo] | None = None) -> ExplainerVideo | None:
    """Elige la demo registrada o un video terminado para previsualizar el diseño."""
    demo = get_video(f"{design.design_id}-demo")
    if demo is not None:
        return demo
    videos = [v for v in (list_videos() if catalog is None else catalog) if v.design == design.design_id]
    # Una demo principal registrada puede previsualizarse incluso si su edición
    # todavía está en preparación; eso no cambia su estado de publicación.
    for video in videos:
        if video.demo and video.path.is_relative_to(TEMPLATES_DIR):
            from src.core.explainer.production_templates import shared_demo
            if shared_demo(TEMPLATES_DIR, video.video_id) == video.path:
                return video
    ready = [v for v in videos if v.ready]
    ready.sort(key=lambda v: (v.category_path != design.category_path, not v.demo, v.video_id))
    return ready[0] if ready else None


def _design_response(design: KitDesign, *, catalog: list[ExplainerVideo] | None = None) -> DesignResponse:
    demo = _design_demo(design, catalog=catalog)
    native_preview = None
    if design.design_id in {"mapas-satelitales", "atlas-en-movimiento"} and demo is None:
        from src.presentation.api.routers.showcase import get_showcase_service
        from src.core.showcase.ports import ShowcaseInvalid, ShowcaseNotFound, ShowcaseConflict
        try:
            shared = get_showcase_service().get_design(design.design_id)
            native_preview = next((episode.preview_url for episode in shared.episodes if episode.preview_url), shared.preview_url)
        except (ShowcaseInvalid, ShowcaseNotFound, ShowcaseConflict):
            pass
    return DesignResponse(
        design_id=design.design_id,
        name=design.name,
        tagline=design.tagline,
        topics=design.topics,
        voice=design.voice,
        category_path=design.category_path,
        preview_url=_video_preview_url(demo) if demo else native_preview,
        poster_url=_poster_url(demo) if demo else None,
        video_url=_render_video_url(demo, "16x9") if demo else None,
        video_portrait_url=_render_video_url(demo, "9x16") if demo else None,
    )


def _thumbnails(video: ExplainerVideo) -> ThumbnailsResponse:
    # Agents can be writing a draft package while another request lists the catalogue.
    # Its validation issues are exposed by _publish_package; keep other videos usable.
    try:
        return _valid_thumbnails(video)
    except (ValueError, OSError):
        logger.warning("explainer_draft_thumbnail_unavailable", video_id=video.video_id)
        return ThumbnailsResponse()


def _valid_thumbnails(video: ExplainerVideo) -> ThumbnailsResponse:
    variants = thumbnails.youtube_specs(video)
    if variants:
        from src.core.explainer import static_thumbnails

        options = []
        for option, spec in variants.items():
            version = static_thumbnails.fingerprint(video, spec)
            exported = static_thumbnails.exported_path(video, option, version).is_file()
            params = {
                key: f"{FILES_PREFIX}{value}" if key in ("src", "srcAfter") and isinstance(value, str)
                and value.startswith("/") else value
                for key, value in spec["intro_params"].items()
            }
            options.append(ThumbnailOptionResponse(
                option=option, component=spec["component"], params=params, intro_ref=spec["intro_ref"],
                label=spec.get("label"),
                preview_url=static_thumbnails.url(video, option, version),
                url=static_thumbnails.url(video, option, version, exported=True) if exported else None,
            ))
        return ThumbnailsResponse(chosen=thumbnails.chosen_youtube_option(video, variants), options=options)
    specs = thumbnails.intro_specs(video)
    if not specs:
        return ThumbnailsResponse()
    base = _video_preview_url(video).replace("/index.html", "/render")
    options = []
    for option, spec in specs.items():
        path = thumbnails.thumbnail_file(video, option)
        url = None
        if thumbnails.capture_current(video, option, spec):
            if spec["component"] == "native-cover":
                url = _native_thumbnail_url(video, option)
            else:
                file_url = (f"{FILES_PREFIX}/{content_key(path)}"
                            if layout_for_settings(settings).schema_version >= 2 else f"{base}/{path.name}")
                url = f"{file_url}?v={int(path.stat().st_mtime)}"
        # la foto va con ruta desde src/templates/ ("/nodehistory/…"): para el navegador, por la API de archivos
        params = {k: (f"{FILES_PREFIX}{v}" if k in ("src", "srcAfter") and isinstance(v, str) and v.startswith("/") else v)
                  for k, v in spec["params"].items()}
        options.append(ThumbnailOptionResponse(option=option, component=spec["component"], params=params, url=url))
    return ThumbnailsResponse(chosen=thumbnails.chosen_option(video), options=options)


def _native_thumbnail_url(video: ExplainerVideo, option: str) -> str:
    stamp = thumbnails.thumbnail_file(video, option).stat().st_mtime_ns
    return f"/api/explainer/videos/{video.video_id}/covers/{option}/16x9?v={stamp}"


def _job_response(job: RecordJob) -> ExplainerJobResponse:
    return ExplainerJobResponse(
        job_id=job.job_id,
        video_id=job.video_id,
        locale=job.locale,
        revision=job.revision,
        state=job.state.value,
        category_path=job.category_path,
        duration=job.duration,
        publish=job.publish,
        privacy=job.privacy,
        account_selector=job.account_selector,
        account_selectors=job.account_selectors,
        error=job.error,
        outputs=job.outputs,
        output_dir=job.output_dir,
        publish_result=job.publish_result,
        publish_results=job.publish_results,
        scheduled_job_id=job.scheduled_job_id,
        formats=list(job.formats),
        render_seconds=job.render_seconds,
        progress=job.progress,
        progress_format=job.progress_format,
        progress_phase=job.progress_phase,
        started_at=job.started_at,
        eta_seconds=job.eta_seconds,
        title=job.title or ((video.youtube_title or video.title) if (video := get_video(job.video_id)) else None),
        poster_url=_poster_url(video) if job.locale == "es-419" and (video := get_video(job.video_id)) else None,
    )


def _publish_package(video: ExplainerVideo) -> PublishPackageResponse | None:
    """Paquete v2 + validación; un paquete o estrategia rotos se informan sin tumbar la lista."""
    try:
        result = review_package(video)
    except (ValueError, OSError) as exc:  # JSON roto, ValidationError, StrategyError
        issue = PublishIssueResponse(level="error", field="publish.json", message=f"paquete inválido: {exc}")
        return PublishPackageResponse(issues=[issue])
    if result is None:
        return None
    image = result.package.thumbnail.with_image.image
    tabloid = result.package.thumbnail.tabloid
    tabloid_image = tabloid.image if tabloid is not None else image
    title_rules = result.strategies.title
    return PublishPackageResponse(
        package=result.package,
        hook_strategy_names={n: hook.name for n, hook in title_rules.hook_strategies.items()},
        title_max_chars=title_rules.max_chars,
        issues=[PublishIssueResponse(level=i.level, field=i.field, message=i.message) for i in result.issues],
        thumbnail_image_url=(
            _video_preview_url(video).replace("/index.html", f"/assets/media/{image}") if image else None
        ),
        thumbnail_tabloid_image_url=(
            _video_preview_url(video).replace("/index.html", f"/assets/media/{tabloid_image}") if tabloid_image else None
        ),
    )


def _video_response(video: ExplainerVideo, *, catalog_item=None) -> ExplainerVideoResponse:
    preview = _video_preview_url(video)
    storyboard_file = video.path / "assets/storyboard.json"
    if storyboard_file.is_file():
        preview += f"?opening={storyboard_file.stat().st_mtime_ns}"
    if catalog_item:
        preview = catalog_item.playback.engine_url
    cards = None
    recording_formats = RECORDING_FORMATS.get(video.design, ("16x9", "9x16"))
    if video.design in RECORDING_FORMATS and video.edition_path is None and layout_for_settings(settings).schema_version >= 3:
        try:
            selection = read_cards(video)
        except (OSError, ValueError):
            logger.warning("explainer_optional_cards_unavailable", video_id=video.video_id)
        else:
            cards = OptionalCardsModel(intro=selection.intro, outro=selection.outro)
            if preview and (selection.intro or selection.outro):
                delimiter = "&" if "?" in preview else "?"
                preview += delimiter + urlencode(selection.query())
    top_id = video.category_path.split("/", 1)[0]
    top = list_categories().get(top_id)
    last = get_recorder().latest_for_video(video.video_id) if catalog_item is None else None
    return ExplainerVideoResponse(
        video_id=video.video_id,
        design=video.design,
        category_id=top_id,
        category_name=top.display_name if top else "Sin categoría",
        category_path=video.category_path,
        category_paths=video.category_paths,
        title=video.title,
        topic=video.topic,
        status=video.status,
        ready=video.ready,
        publish_ready=video.publish_ready,
        optional_cards=cards,
        recording_formats=list(recording_formats),
        rendered=video.rendered,
        duration_seconds=video.duration_seconds,
        preview_mode=video.preview_mode,
        youtube_title=video.youtube_title,
        youtube_description=video.youtube_description,
        youtube_tags=video.youtube_tags,
        instagram_title=video.instagram_title,
        instagram_description=video.instagram_description,
        script_text=video.script_text,
        script_review_required=video.script_review_required,
        facebook_title=video.facebook_title,
        facebook_description=video.facebook_description,
        tiktok_caption=video.tiktok_caption,
        tiktok_hashtags=video.tiktok_hashtags,
        design_name=(design.name if (design := load_design(video.design)) else video.design),
        demo=video.demo,
        demo_summary=video.demo_summary,
        review_requirements=video.review_requirements,
        estimated_tokens=video.estimated_tokens,
        updated_at=video.updated_at,
        narrative_id=video.narrative_id,
        narrative_label=video.narrative_label,
        quality_issues=video.quality_issues,
        preview_url=preview,
        poster_url=catalog_item.poster_url if catalog_item else _poster_url(video),
        last_job=_job_response(last) if last else None,
        publish_package=_publish_package(video) if catalog_item is None else None,
        thumbnails=_thumbnails(video) if catalog_item is None else ThumbnailsResponse(),
    )


def _in_category(path: str, category: str | None) -> bool:
    return not category or path == category or path.startswith(category + "/")


def _text_ai(provider: str | None):
    available = {row["name"]: row["available"] for row in agents_status()}
    name = provider or ("codex" if available.get("codex") else "claude")
    if name not in TEXT_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"proveedor desconocido: {name}")
    try:
        return get_text_ai(name)
    except NexaBriefError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _production_response(rec: dict, with_log: bool = False) -> ProductionResponse:
    data = {k: v for k, v in rec.items() if k in ProductionResponse.model_fields}
    if with_log:
        data["log_tail"] = get_producer().log_tail(rec["production_id"])
    return ProductionResponse(**data)


# ── Catálogo y grabación ─────────────────────────────────────────────────────

@router.get("/explainer/videos", response_model=list[ExplainerVideoResponse])
async def list_explainer_videos(category: str | None = None) -> list[ExplainerVideoResponse]:
    def collect():
        with catalog_definition_snapshot():
            return [_video_response(v) for v in list_videos()
                    if any(_in_category(path, category) for path in v.category_paths)]
    return await asyncio.to_thread(collect)


@router.get("/explainer/video-counts", response_model=dict[str, int])
async def list_explainer_video_counts() -> dict[str, int]:
    """Conteos por categoría leyendo solo manifiestos, sin cargar cada video completo."""
    from src.core.categories import category_for_design
    from src.core.explainer.catalog import UNCATEGORIZED, video_roots
    from src.core.explainer.production_templates import definitions

    counts = {category_id: 0 for category_id in list_categories()}
    seen_video_ids: set[str] = set()

    def include_manifest(video_dir: Path) -> None:
        try:
            manifest = json.loads((video_dir / "manifest.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(manifest, dict) or not manifest or video_dir.name in seen_video_ids:
            return
        seen_video_ids.add(video_dir.name)

        override = manifest.get("category")
        if isinstance(override, str) and get_category(override) is not None:
            category_path = override
        else:
            design = manifest.get("design") or "binary"
            category_path = (
                explainer_folders().get(video_dir.parent.name)
                or category_for_design(str(design))
                or UNCATEGORIZED
            )

        paths = {category_path}
        shared = manifest.get("shared_categories", [])
        if isinstance(shared, list):
            paths.update(
                path for path in shared
                if isinstance(path, str) and get_category(path) is not None
            )
        ancestors: set[str] = set()
        for path in paths:
            parts = path.split("/")
            ancestors.update("/".join(parts[:depth]) for depth in range(1, len(parts) + 1))
        for path in ancestors:
            counts[path] = counts.get(path, 0) + 1

    for root in video_roots():
        if root.is_dir():
            for video_dir in sorted(root.iterdir()):
                if video_dir.is_dir():
                    include_manifest(video_dir)
    for _, directory in definitions(TEMPLATES_DIR):
        include_manifest(directory)
    return counts


@router.post(
    "/explainer/videos/{video_id}/record",
    response_model=ExplainerJobResponse,
    status_code=202,
)
async def record_explainer_video(video_id: str, body: RecordExplainerRequest) -> ExplainerJobResponse:
    video = get_video(video_id)
    if video is None:
        raise HTTPException(status_code=404, detail=f"video no encontrado: {video_id}")
    try:
        from src.core.explainer.editions.packaging import resolve_video
        video = resolve_video(video, body.locale, body.revision)
        job = get_recorder().submit(
            video,
            duration=body.duration,
            publish=body.publish,
            privacy=body.privacy,
            account_selector=body.account_selector,
            account_selectors=body.account_selectors,
            formats=body.formats,
            account_formats=body.account_formats,
            thumbnail=body.thumbnail,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    logger.info("explainer_record_submitted", video_id=video_id, job_id=job.job_id, publish=body.publish)
    return _job_response(job)


def _video_or_404(video_id: str) -> ExplainerVideo:
    video = get_video(video_id)
    if video is None:
        raise HTTPException(status_code=404, detail=f"video no encontrado: {video_id}")
    return video


@router.put("/explainer/videos/{video_id}/optional-cards", response_model=OptionalCardsModel,
            dependencies=[Depends(require_internal)])
async def update_optional_cards(video_id: str, body: OptionalCardsModel) -> OptionalCardsModel:
    video = _video_or_404(video_id)
    if (active := get_recorder().latest_for_video(video_id)) and active.state.value in {"queued", "rendering", "publishing"}:
        raise HTTPException(409, "Espera a que termine la grabación para cambiar las tarjetas")
    try:
        save_cards(video, OptionalCards(intro=body.intro, outro=body.outro))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return body


@router.get("/explainer/videos/{video_id}/covers/{option}/{orientation}", dependencies=[Depends(require_internal)])
def native_cover(video_id: str, option: Literal["A", "B", "C"], orientation: Literal["16x9", "9x16"]):
    video = _video_or_404(video_id)
    try:
        spec = thumbnails.intro_specs(video).get(option)
        if spec and spec["component"] == "native-cover" and thumbnails.capture_current(video, option, spec, orientation):
            path = thumbnails.thumbnail_file(video, option, orientation)
            return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-cache"})
    except (OSError, ValueError):
        pass
    raise HTTPException(404, "Portada no disponible")


@router.post("/explainer/videos/{video_id}/thumbnails", response_model=ThumbnailsResponse)
async def capture_thumbnails(video_id: str, only_missing: bool = False, locale: str = "es-419", revision: str | None = None) -> ThumbnailsResponse:
    """Actualiza las vistas de Rough o captura las miniaturas de los demás diseños."""
    video = _selected_video(video_id, locale, revision)
    if thumbnails.youtube_specs(video):
        return _thumbnails(video)
    if not thumbnails.intro_specs(video):
        raise HTTPException(status_code=409, detail=f"el diseño {video.design} no tiene intros para miniaturas")
    try:
        if only_missing:
            await thumbnails.render(video, only_missing=True)
        else:
            await thumbnails.render(video)
    except thumbnails.ThumbnailError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _thumbnails(video)


@router.put("/explainer/videos/{video_id}/thumbnail", response_model=ThumbnailsResponse)
async def choose_thumbnail(video_id: str, body: ThumbnailChoiceRequest, locale: str = "es-419", revision: str | None = None) -> ThumbnailsResponse:
    """Guarda la opción para YouTube. En Rough la apertura se conserva por separado."""
    video = _selected_video(video_id, locale, revision)
    active_job = get_recorder().latest_for_video(video_id, video.locale, video.revision)
    if active_job and active_job.state.value in {"queued", "rendering", "publishing"}:
        raise HTTPException(status_code=409, detail="Espera a que termine la grabación antes de cambiar la miniatura")
    try:
        if variants := thumbnails.youtube_specs(video):
            thumbnails.choose_youtube(video, body.option, variants)
        else:
            thumbnails.choose(video, body.option)
            await thumbnails.ensure(video, body.option)
    except thumbnails.ThumbnailError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _thumbnails(video)


@router.get("/explainer/videos/{video_id}/youtube-covers/{option}", dependencies=[Depends(require_internal)])
@router.get("/explainer/videos/{video_id}/youtube-covers/{option}/jpg", dependencies=[Depends(require_internal)])
def youtube_cover(request: Request, video_id: str, option: Literal["A", "B", "C"], v: str,
                  locale: str = "es-419", revision: str | None = None):
    from src.core.explainer import static_thumbnails
    from src.core.explainer.editions.packaging import resolve_video

    try:
        video = resolve_video(_video_or_404(video_id), locale, revision, require_current=False)
        spec = thumbnails.youtube_specs(video).get(option)
        if spec is not None and static_thumbnails.fingerprint(video, spec) == v:
            if request.url.path.endswith("/jpg"):
                path = static_thumbnails.exported_path(video, option, v)
                if path.is_file():
                    return FileResponse(path, media_type="image/jpeg", filename=f"thumbnail-{option}.jpg")
            else:
                etag = f'"{v}"'
                headers = {"Cache-Control": "private, no-cache", "ETag": etag}
                if request.headers.get("if-none-match") == etag:
                    return Response(status_code=304, headers=headers)
                return Response(static_thumbnails.jpeg(video, spec), media_type="image/jpeg", headers=headers)
    except (OSError, ValueError):
        pass
    raise HTTPException(404, "Miniatura no disponible")


def _selected_video(video_id, locale, revision):
    from src.core.explainer.editions.packaging import resolve_video
    try:
        return resolve_video(_video_or_404(video_id), locale, revision)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/explainer/jobs/{job_id}", response_model=ExplainerJobResponse)
async def get_explainer_job(job_id: str) -> ExplainerJobResponse:
    job = get_recorder().get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"job no encontrado: {job_id}")
    return _job_response(job)


@router.get("/explainer/jobs", response_model=list[ExplainerJobResponse])
async def list_explainer_jobs(active: bool = True) -> list[ExplainerJobResponse]:
    """Lista jobs activos y terminados en las últimas 24 h (o todos con active=false)."""
    return [_job_response(job) for job in get_recorder().list_jobs(active=active)]


@router.post("/explainer/videos/{video_id}/publish-texts", response_model=PublishTextsResponse)
async def create_publish_texts(video_id: str, body: PublishTextsRequest) -> PublishTextsResponse:
    video = get_video(video_id)
    if video is None:
        raise HTTPException(status_code=404, detail=f"video no encontrado: {video_id}")
    video_dir = video.path
    if not any((video_dir / "assets" / f).exists() for f in ("script.json", "lyrics.json")):
        raise HTTPException(status_code=400, detail="el video todavía no tiene guion ni transcripción")
    if is_package(read_publish(video_dir)):
        raise HTTPException(
            status_code=409,
            detail="este video tiene un paquete de publicación v2: se edita su publish.json y se reconstruye "
            "con `python -m src.core.explainer.publishing build <video_id>`",
        )
    ai = _text_ai(body.provider)
    layout = layout_for_settings(settings)
    try:
        usage_content_key = video_dir.resolve().relative_to(layout.root.resolve()).as_posix()
    except ValueError:
        usage_content_key = None

    async def trace_publish(event: dict) -> None:
        await record_trace(event, content_key=usage_content_key, design_id=video.design)

    try:
        brief = await generate_publish_texts(
            ai, video_dir, category_path=video.category_path, design=load_design(video.design), on_usage=trace_publish
        )
    except NexaBriefError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    written = write_publish_json(video_dir, brief, overwrite=body.overwrite)
    return PublishTextsResponse(video_id=video_id, written=written, brief=brief.model_dump())


# ── Crear: opciones, diseños, textos, producción ─────────────────────────────

def _narrative_option(story: narrative.NarrativeStrategy) -> NarrativeOptionResponse:
    levels = story.title.levels.items() if story.title else []
    return NarrativeOptionResponse(
        id=story.id,
        label=story.label,
        name=story.name,
        description=story.description,
        status=story.status,
        acts=[NarrativeActResponse(id=a.id, name=a.name, weight=a.weight, intensity=a.intensity, spoken=a.spoken) for a in story.acts],
        title_levels=[TitleLevelResponse(id=k, name=v.name, description=v.description) for k, v in levels],
        default_title_level=story.title.default_level if story.title else None,
    )


def _narrative_options(category: str | None) -> tuple[list[NarrativeOptionResponse], str | None]:
    """Las narrativas y la default de la categoría; si el módulo falla, nada (el modal sigue sin selector)."""
    service = narrative.get_service()
    options = [_narrative_option(s) for s in service.list()]
    try:
        default = service.default_id((category or "_default").split("/", 1)[0])
    except narrative.NarrativeError as exc:
        logger.error("narrative_default_unavailable", **exc.context())
        default = None
    if default not in {o.id for o in options}:
        default = None
    return options, default


@router.get("/explainer/options", response_model=ExplainerOptionsResponse)
async def explainer_options(category: str | None = None) -> ExplainerOptionsResponse:
    agents = [ProviderStatus(**a) for a in agents_status()]
    available = {a.name: a.available for a in agents}
    text = [ProviderStatus(name=n, available=available.get(n, bool(settings.deepseek_api_key))) for n in TEXT_PROVIDERS]
    narratives, default_narrative = _narrative_options(category)
    return ExplainerOptionsResponse(
        agents=agents,
        text_providers=text,
        default_agent="codex" if available.get("codex") else "claude",
        default_text_provider="codex" if available.get("codex") else "claude",
        lengths=LengthOptionsResponse(
            presets=[LengthPresetResponse(minutes=p.minutes, id=p.id, label=p.label) for p in lengths.presets()],
            default_minutes=lengths.default_minutes(),
            min_minutes=lengths.min_minutes(),
            max_minutes=lengths.max_minutes(),
        ),
        narratives=narratives,
        default_narrative=default_narrative,
    )


@router.get("/explainer/designs", response_model=CategoryDesignsResponse)
async def list_category_designs(category: str) -> CategoryDesignsResponse:
    try:
        designs, shared = designs_for(category)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"categoría desconocida: {category}") from exc
    catalog = list_videos() if designs else []
    return CategoryDesignsResponse(
        category_path=category, shared=shared, designs=[_design_response(d, catalog=catalog) for d in designs]
    )


@router.get("/explainer/design-groups", response_model=list[DesignGroupResponse])
async def list_design_groups(first: str | None = None) -> list[DesignGroupResponse]:
    """Todos los diseños del kit agrupados por la categoría dueña; `first` (la categoría
    desde la que se crea) va primero. Es el selector visual de plantillas del modal."""
    with catalog_definition_snapshot():
        groups: dict[str, list[KitDesign]] = {}
        for design in list_designs():
            groups.setdefault(design.category_path or "sin_categoria", []).append(design)
        tree = list_categories()
        by_id = {d.design_id: d for group in groups.values() for d in group}
        for category_id, node in tree.items():
            for design_id in node.shared_designs:
                if design_id in by_id:
                    groups.setdefault(category_id, []).append(by_id[design_id])
        order = list(tree)
        first_top = (first or "").split("/", 1)[0]
        keys = sorted(groups, key=lambda k: (k != first_top, order.index(k) if k in order else 99))
        # La misma definición puede aparecer en varias categorías. Se comparte el
        # catálogo y se calcula su vista previa una sola vez por solicitud.
        catalog = list_videos() if by_id else []
        responses = {ident: _design_response(design, catalog=catalog) for ident, design in by_id.items()}
        return [
            DesignGroupResponse(
                category_path=k,
                category_name=tree[k].display_name if k in tree else "Otros",
                designs=[responses[d.design_id] for d in groups[k]],
            )
            for k in keys
        ]


@router.post("/explainer/briefs")
async def create_brief(body: BriefRequest) -> dict:
    """Genera los textos y el ángulo para un tema. No crea ni graba nada."""
    category = get_category(body.category_path)
    if category is None:
        raise HTTPException(status_code=404, detail=f"categoría desconocida: {body.category_path}")
    design = load_design(body.design) if body.design else None
    ai = _text_ai(body.provider)

    async def trace_brief(event: dict) -> None:
        await record_trace(event, design_id=body.design)

    try:
        brief = await generate_brief(
            ai,
            category_path=body.category_path,
            topic=body.topic,
            description=body.description,
            design=design,
            media_names=body.media_names,
            minutes=body.minutes,
            narrative_id=body.narrative_id,
            title_level=body.title_level,
            on_usage=trace_brief,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except NexaBriefError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return brief.model_dump()


@router.post("/explainer/productions", response_model=ProductionResponse, status_code=202)
async def create_production(
    payload: str = Form(..., description="JSON con ProductionRequest"),
    files: list[UploadFile] = File(default_factory=list),
) -> ProductionResponse:
    try:
        req = ProductionRequest.model_validate(json.loads(payload))
        brief = ExplainerBrief.model_validate(req.brief) if req.brief else None
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=f"payload inválido: {exc}") from exc
    if req.agent and req.agent not in AGENTS:
        raise HTTPException(status_code=400, detail=f"agente desconocido: {req.agent}")

    producer = get_producer()
    await producer.recover_interrupted()
    with tempfile.TemporaryDirectory() as tmp:
        media_paths: list[Path] = []
        for upload in files:
            name = Path(upload.filename or "media").name.replace(" ", "-")
            dest = Path(tmp) / name
            with dest.open("wb") as fh:
                shutil.copyfileobj(upload.file, fh)
            if dest.stat().st_size > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail=f"{name} supera {MAX_UPLOAD_BYTES // 2**20} MB")
            media_paths.append(dest)
        try:
            rec = await producer.submit(
                category_path=req.category_path,
                design=req.design,
                estilo=req.estilo,
                character_id=req.character_id,
                topic=req.topic,
                description=req.description,
                agent=req.agent,
                brief=brief,
                media_files=media_paths,
                auto_record=req.auto_record,
                plan_item_id=req.plan_item_id,
                minutes=req.minutes,
                narrative_id=req.narrative_id,
                title_level=req.title_level,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if req.plan_item_id:
        from src.core.schedule.planner import link_production

        await link_production(req.plan_item_id, rec["production_id"])
    return _production_response(rec)


@router.get("/explainer/productions", response_model=list[ProductionResponse])
async def list_productions(category: str | None = None) -> list[ProductionResponse]:
    producer = get_producer()
    await producer.recover_interrupted()
    return [_production_response(r) for r in producer.list(category)]


@router.get("/explainer/productions/{production_id}", response_model=ProductionResponse)
async def get_production(production_id: str) -> ProductionResponse:
    rec = get_producer().get(production_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"producción no encontrada: {production_id}")
    return _production_response(rec, with_log=True)


class ClearProductionHistoryRequest(BaseModel):
    updated_at: str = Field(min_length=1, max_length=128)


@router.delete("/explainer/productions/{production_id}/history", status_code=204, response_class=Response,
               dependencies=[Depends(project_deletion.require_deletion_access)])
async def clear_production_history(production_id: str, body: ClearProductionHistoryRequest):
    from src.core.explainer.production_history import clear_history
    from src.core.prepared_video_deletion import DeletionError

    try:
        await clear_history(production_id, body.updated_at)
    except DeletionError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    return Response(status_code=204)


@router.post("/explainer/productions/{production_id}/resume", response_model=ProductionResponse, status_code=202)
async def resume_production(production_id: str) -> ProductionResponse:
    try:
        rec = await get_producer().resume(production_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"producción no encontrada: {production_id}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _production_response(rec)


# ── Previsualizar ────────────────────────────────────────────────────────────

@router.post("/explainer/component-previews", response_model=ComponentPreviewBatchResponse)
async def post_component_previews(body: ComponentPreviewBatchRequest) -> ComponentPreviewBatchResponse:
    """Devuelve URLs del escenario aislado para uno o varios componentes del kit o Sandbox."""
    try:
        return ComponentPreviewBatchResponse(previews=build_component_previews(body.previews))
    except ComponentPreviewError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _preview_resource_urls(value):
    """Translate template-root resources into this API's public file namespace.

    The standalone recorder serves templates at `/`; the application serves
    the same data under FILES_PREFIX. Keep the stored storyboard portable.
    """
    if isinstance(value, dict):
        return {key: _preview_resource_urls(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_preview_resource_urls(item) for item in value]
    if isinstance(value, str) and value.startswith("/") and not value.startswith("//"):
        path = urlsplit(value).path
        if is_servable(tuple(path.lstrip("/").split("/"))):
            return FILES_PREFIX + value
    return value


# La caché guarda solo bytes comprimidos y limita tanto entradas como memoria.
_PREVIEW_GZIP_TYPES = frozenset({".json", ".geojson", ".js", ".mjs", ".css", ".html", ".svg", ".md", ".txt"})
_PREVIEW_GZIP_MIN_SIZE = 64 * 1024
_PREVIEW_GZIP_CACHE_LIMIT = 64 * 1024 * 1024
_preview_gzip_cache = OrderedDict()
_preview_gzip_lock = threading.Lock()


def _accepts_preview_gzip(header: str) -> bool:
    for coding in header.split(","):
        name, *params = coding.strip().lower().split(";")
        if name.strip() != "gzip":
            continue
        for param in params:
            key, separator, value = param.strip().partition("=")
            if key.strip() == "q" and separator:
                try:
                    return 0 < float(value.strip()) <= 1
                except ValueError:
                    return False
        return True
    return False


def _compressed_preview(target: Path, stat, etag: str, body: bytes | None) -> bytes:
    key = (str(target), stat.st_mtime_ns, stat.st_size, etag)
    with _preview_gzip_lock:
        cached = _preview_gzip_cache.get(key)
        if cached is not None:
            _preview_gzip_cache.move_to_end(key)
            return cached
    compressed = gzip.compress(body if body is not None else target.read_bytes(), compresslevel=6, mtime=0)
    if len(compressed) <= _PREVIEW_GZIP_CACHE_LIMIT:
        with _preview_gzip_lock:
            _preview_gzip_cache[key] = compressed
            _preview_gzip_cache.move_to_end(key)
            while (len(_preview_gzip_cache) > 32 or
                   sum(map(len, _preview_gzip_cache.values())) > _PREVIEW_GZIP_CACHE_LIMIT):
                _preview_gzip_cache.popitem(last=False)
    return compressed


def _translated_preview_json(target: Path) -> bytes | None:
    try:
        original = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    translated = _preview_resource_urls(original)
    if translated != original:
        return json.dumps(translated, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return None


@router.get("/explainer/stencil-library/{asset_id}/file")
def get_stencil_library_file(asset_id: str) -> Response:
    import re
    from src.core.content_registry import resolve_resource

    match = re.fullmatch(r"nodevisual-sil-([a-z0-9][a-z0-9-]{0,79})", asset_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Recurso no encontrado")
    base = layout_for_settings(settings).resources_dir / "siluetas"
    ident = match[1]
    expected = base / ("catalogo-nodevisual.json" if ident == "catalog" else f"png/{ident}.png")
    try:
        target = resolve_resource(asset_id)
    except (KeyError, ValueError, OSError):
        target = None
    if target is None or target != expected.resolve() or not target.is_file():
        raise HTTPException(status_code=404, detail="Recurso no encontrado")
    return FileResponse(target, headers={"Cache-Control": "private, no-cache"})


@router.get("/explainer/files/{file_path:path}")
async def get_explainer_file(file_path: str, request: Request) -> Response:
    """Sirve archivos del kit, categorías y sandbox para previews de solo lectura."""
    root = TEMPLATES_DIR.resolve()
    parts = tuple(file_path.split("/"))
    if not is_servable(parts):
        raise HTTPException(status_code=404, detail="no encontrado")
    try:
        if layout_for_settings(settings).schema_version >= 2:
            target = resolve_content_key(file_path)
        else:
            # Historical engine URLs still resolve after the shared engine is
            # moved; the allowlist and root confinement remain in force.
            from src.core.explainer.engine_locations import public_engine_file
            relative = parts[1:] if parts[0] == "bundled" else parts
            atlas_legacy = ("sandbox", "nodehistory", "atlas-en-movimiento")
            if relative[:3] == atlas_legacy and len(relative) > 3 and relative[3] in {"engine", "preview"}:
                relative = ("nodeatlas", "atlas-en-movimiento", *relative[3:])
            relocated = public_engine_file(root, relative)
            target = (relocated or root.joinpath(*relative)).resolve()
    except ValueError:
        raise HTTPException(status_code=404, detail="no encontrado")
    if layout_for_settings(settings).schema_version < 2 and not target.is_relative_to(root):
        raise HTTPException(status_code=404, detail="no encontrado")
    from src.core.nodemotion.shared.content import locate_project_content
    try:
        project_content = locate_project_content(target)
        if project_content is not None:
            from src.presentation.api.nodemotion_preview import serve_project_preview
            response = serve_project_preview(project_content.root, project_content.relative, request)
            if response is None:
                raise HTTPException(status_code=404, detail="no encontrado")
            return response
    except (OSError, ValueError, KeyError):
        raise HTTPException(status_code=404, detail="no encontrado")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="no encontrado")
    if request.query_params.get("edition") and parts[-2:] == ("assets", "config.json"):
        from src.core.explainer.editions.preview import edition_config
        try:
            target = edition_config(target, request.query_params["edition"], request.query_params.get("revision"))
        except (ValueError, OSError):
            raise HTTPException(status_code=404, detail="edición no encontrada")
    # Los previews cambian durante desarrollo: revalidamos, pero un ETag válido no
    # debe volver a transferir el audio o las imágenes completas.
    stat = target.stat()
    response = FileResponse(target, stat_result=stat, headers={"Cache-Control": "no-cache"})
    body = None
    if target.suffix.lower() == ".html" and layout_for_settings(settings).schema_version >= 2:
        body = target.read_bytes().replace(b'src="/_tools/', f'src="{FILES_PREFIX}/_tools/'.encode())
        response = Response(body, media_type="text/html", headers={
            "Cache-Control": "no-cache", "ETag": '"' + hashlib.sha256(body).hexdigest() + '"',
        })
    if target.suffix.lower() == ".json":
        body = await asyncio.to_thread(_translated_preview_json, target)
        if body is not None:
            response = Response(
                body, media_type="application/json",
                headers={"Cache-Control": "no-cache", "ETag": '"' + hashlib.sha256(body).hexdigest() + '"'},
            )
    eligible = target.suffix.lower() in _PREVIEW_GZIP_TYPES and stat.st_size >= _PREVIEW_GZIP_MIN_SIZE
    use_gzip = eligible and "range" not in request.headers and _accepts_preview_gzip(
        request.headers.get("accept-encoding", "")
    )
    if eligible:
        response.headers["Vary"] = "Accept-Encoding"
    etag = response.headers.get("etag")
    if use_gzip and etag:
        etag = etag[:-1] + '-gzip"'
    if etag:
        candidates = {tag.strip() for tag in request.headers.get("if-none-match", "").split(",")}
        if "*" in candidates or etag in candidates or f"W/{etag}" in candidates:
            headers = {"Cache-Control": "no-cache", "ETag": etag}
            if eligible:
                headers["Vary"] = "Accept-Encoding"
            if use_gzip:
                headers["Content-Encoding"] = "gzip"
            last_modified = response.headers.get("last-modified")
            if last_modified:
                headers["Last-Modified"] = last_modified
            return Response(status_code=304, headers=headers)
    if use_gzip:
        compressed = await asyncio.to_thread(_compressed_preview, target, stat, etag, body)
        headers = dict(response.headers)
        headers.update({"content-encoding": "gzip", "etag": etag, "content-length": str(len(compressed))})
        return Response(compressed, headers=headers)
    return response


@router.get("/explainer/videos/{video_id}/deletion-preview", response_model=PreparedVideoDeletionPreview,
            dependencies=[Depends(project_deletion.require_deletion_access)])
async def preview_project_deletion(video_id: str):
    return await project_deletion.preview("explainer", video_id)


@router.delete("/explainer/videos/{video_id}", status_code=204, response_class=Response,
               dependencies=[Depends(project_deletion.require_deletion_access)])
async def delete_project(video_id: str, body: PreparedVideoDeletionRequest):
    await project_deletion.delete("explainer", video_id, body)
    get_recorder().forget_jobs_for_video(video_id)
    return Response(status_code=204)

"""Connect MCP-owned NodeMotion requests to the native chat and draft workflows."""

from __future__ import annotations

import hashlib
import re

from fastapi import HTTPException

from src.config.niche_config import find_niche_by_template_id
from src.config.settings import settings
from src.config.template_manifest import get_template_description, get_template_display_name
from src.core.agente.flow import StageError
from src.core.agent.registry import packages
from src.core.data import collection
from src.core.task_ownership import start_owned_task, task_is_owned

CATEGORY = "node_motion"
DRAFT_TASK = "nodemotion-draft"
JOB_KEY = re.compile(r"motion-(?:(p)-([a-f0-9]{32})|(l)-([a-f0-9]{12}))")


def catalog() -> dict:
    designs = []
    for package in packages(settings.templates_dir, content_kind="nodemotion").values():
        manifest = package.manifest
        niche = find_niche_by_template_id(package.id)
        if niche is None:
            raise ValueError("Missing native NodeMotion template")
        designs.append({
            "id": package.id,
            "nombre": get_template_display_name(package.id, niche.display_name),
            "descripcion": get_template_description(package.id, niche.display_name),
            "formato": "9:16 y 16:9",
            "requiere_personaje": False,
            "personajes": [],
            "motion": {key: manifest[key] for key in ("group", "workflow", "required_inputs", "human_approval")},
        })
    return {"id": CATEGORY, "nombre": "NodeMotion", "disenos": designs}


def matches(job_id: str) -> bool:
    return JOB_KEY.fullmatch(job_id) is not None


def _native(workflow: str, key: str) -> str:
    identity = hashlib.sha256(f"nodemotion:{workflow}:{key}".encode()).hexdigest()
    return identity[:32] if workflow == "promo" else identity[:12]


def _row(workflow: str, identity: str) -> dict | None:
    name = "promo_chat_sessions" if workflow == "promo" else "drafts"
    row = collection(name).get(identity)
    return row if row and row.get("mcp_creation") and not row.get("archived_at") else None


def _parts(job_id: str) -> tuple[str, str, dict]:
    match = JOB_KEY.fullmatch(job_id)
    if match is None:
        raise StageError([], "ERR_NOT_FOUND")
    is_promo, session_id, _, draft_id = match.groups()
    workflow = "promo" if is_promo else "lyrics"
    identity = session_id or draft_id
    row = _row(workflow, identity)
    if row is None:
        raise StageError([], "ERR_NOT_FOUND")
    return workflow, identity, row


def creation_status(key: str) -> bool:
    return any(_row(workflow, _native(workflow, key)) for workflow in ("promo", "lyrics"))


def _error(code: str, field: str | None = None, issue: str | None = None) -> StageError:
    return StageError([{"campo": field, "problema": issue}] if field else [], code)


def _thumb_options(draft) -> dict:
    if draft is None or draft.thumbnails is None:
        return {}
    return {key: item.text.strip() for key, item in draft.thumbnails.options.items() if key in ("A", "B")}


async def _draft_ready(draft_id: str | None) -> tuple[bool, dict]:
    from src.core import drafts
    from src.core.draft_thumbnails import image_path

    if not draft_id:
        return False, {}
    draft = await drafts.get(draft_id)
    job = drafts.load_job(draft_id) if draft is not None else None
    options = _thumb_options(draft)
    ready = bool(
        draft and job and not draft.auto_render and not draft.errors and draft.preview_url
        and options.get("A") and options.get("B") and options["A"].casefold() != options["B"].casefold()
        and drafts.can_render(draft, job)
        and all(image_path(job, draft.thumbnails, option).is_file() for option in ("A", "B"))
    )
    if ready and draft.template_id.startswith("lyrics-"):
        from src.core.nodemotion.service import lyrics_for_job

        transcript = lyrics_for_job(job) or {}
        ready = any(
            isinstance(segment, dict) and isinstance(segment.get("text"), str) and bool(segment["text"].strip())
            for segment in transcript.get("segments", [])
        )
    return ready, options


async def status(job_id: str) -> dict:
    workflow, identity, row = _parts(job_id)
    draft_id = row.get("draft_id") if workflow == "promo" else identity
    ready, options = await _draft_ready(draft_id)
    result = {
        "job_id": job_id, "titulo": row["mcp_creation"]["title"], "workflow": workflow,
        "listo_para_grabar": ready, "grabado": False,
    }
    if ready:
        return {
            **result, "estado": "completed", "etapa": "listo",
            "ubicacion": "NodeMotion", "thumbnails": options,
        }
    if workflow == "promo":
        ready_for_approval = row["state"] == "review" and row.get("quality", {}).get("passed") is True
        if ready_for_approval:
            return {
                **result, "estado": "needs_input", "etapa": "approval", "revision": row["revision"],
                "human_approval_required": True, "thumbnails": options,
                "instrucciones": "Open this promo in the studio, review the prepared revision, and confirm it is ready to record.",
            }
        if row["state"] in ("queued", "running"):
            return {**result, "estado": "processing", "etapa": "preparation", "siguiente": "consultar_trabajo"}
    elif task_is_owned(DRAFT_TASK, identity):
        return {**result, "estado": "processing", "etapa": "preparation", "siguiente": "consultar_trabajo"}
    elif (row.get("mcp_creation", {}).get("editorial_source") == "mcp"
          and row.get("status") == "preview_ready" and not row.get("errors")):
        return {
            **result, "estado": "needs_input", "etapa": "publicacion",
            "siguiente": "entregar_editorial_motion",
            "instrucciones": "Prepare original copy and two distinct thumbnails for the selected song.",
        }
    return {
        **result, "estado": "failed", "etapa": "preparation", "siguiente": "reintentar_trabajo",
        "error": "ERR_NEEDS_REVIEW",
    }


def _start_lyrics(draft_id: str):
    from src.core import drafts, template_original

    async def run():
        draft = await drafts.get(draft_id)
        job = drafts.load_job(draft_id)
        if draft is None or job is None:
            return
        if not draft.preview_url:
            if draft.status != "previewing":
                await drafts.restart_preview(draft_id)
            await drafts.run_preview(draft_id, job)
            draft = await drafts.get(draft_id)
            if draft is None or draft.status != "preview_ready":
                return
            job = drafts.load_job(draft_id)
        if draft.details is None:
            row = _row("lyrics", draft_id)
            if row and row["mcp_creation"].get("editorial_source") == "mcp":
                return
            saved = template_original.prepared_details_for_music(draft.template_id, draft.inputs.music_asset_id)
            if saved is not None:
                await drafts.save_details(draft_id, saved, edited=False)
        started = await drafts.start_prepare(draft_id)
        if started is not None and job is not None:
            if started.details:
                await drafts.run_thumbnails(started, job)
            else:
                await drafts.run_prepare(started, job)
            prepared = await drafts.get(draft_id)
            job = drafts.load_job(draft_id)
            if prepared and job and drafts.can_render(prepared, job):
                await drafts.ensure_thumbnail_pair(prepared, job)

    async def guarded_run():
        try:
            await run()
        except Exception:
            from structlog import get_logger
            get_logger().exception("nodemotion_draft_preparation_failed", draft_id=draft_id)

    return start_owned_task(DRAFT_TASK, draft_id, guarded_run)


async def create(body, request_key: str | None) -> dict:
    from src.core.explainer import runtime

    package = packages(settings.templates_dir, content_kind="nodemotion").get(body.design)
    if package is None:
        raise _error("ERR_NOT_FOUND")
    if not request_key or any((body.character, body.style, body.voice, body.duration_minutes)):
        raise _error("ERR_INVALID_INPUT", "diseno", "Select an enabled NodeMotion design and its required inputs.")
    workflow = package.manifest["workflow"]
    if (body.promo_plan is not None and workflow != "promo"
            or body.promo_plan is None and "promo_plan" in package.manifest["required_inputs"]):
        raise _error("ERR_INVALID_INPUT", "promo_plan", "Supply the authored plan for this Promo design.")
    if workflow == "promo" and any((body.music_asset_id, body.use_template_audio,
                                    body.image_asset_id, body.video_asset_id)):
        raise _error("ERR_INVALID_INPUT", "music_asset_id", "Select media in the promo plan for its native slots.")
    if workflow == "lyrics" and bool(body.music_asset_id) == body.use_template_audio:
        raise _error("ERR_INVALID_INPUT", "music_asset_id", "Select a NodeMotion track with synced lyrics.")
    identity = _native(workflow, request_key)
    job_id = f"motion-{'p' if workflow == 'promo' else 'l'}-{identity}"
    digest = hashlib.sha256(
        body.model_dump_json(exclude={"promo_plan"} if body.promo_plan is None else None).encode()
    ).hexdigest()
    creation = {"id": identity, "digest": digest, "title": body.topic}
    if workflow == "lyrics":
        creation["editorial_source"] = "mcp"
    async with runtime.named_lock(f"mcp-create-{request_key}"):
        existing = _row(workflow, identity)
        if existing:
            if existing["mcp_creation"]["digest"] != digest:
                raise _error("ERR_INVALID_INPUT")
            return await status(job_id)
        if workflow == "promo":
            from src.presentation.api.routers import promos

            if body.promo_plan is None:
                agents = promos.service.agents()["agents"]
                if not any(agent.get("available") for agent in agents):
                    raise _error("ERR_UNAVAILABLE", "agent", "Provide the authored promo plan or use a verified promo executor.")
            try:
                await promos.service.create(
                    body.design, "\n\n".join(part for part in (body.topic, body.details) if part),
                    agent_creation=creation,
                    authored_plan=body.promo_plan,
                )
            except (ValueError, TypeError, KeyError, AttributeError):
                raise _error("ERR_INVALID_INPUT", "promo_plan", "Use the native research, script, media and publication contracts.") from None
        else:
            from src.core.nodemotion.shared.agent_context import eligible_song, eligible_visual
            from src.core.job import SongInfo
            from src.core.template_inputs import TemplateInputs
            from src.presentation.api.routers import drafts as draft_routes
            from src.presentation.api.schemas.draft_schema import DraftCreateRequest

            if body.use_template_audio:
                raise _error("ERR_INVALID_INPUT", "music_asset_id", "Choose a NodeMotion track with synced lyrics.")
            track = eligible_song(body.music_asset_id)
            if track is None:
                raise _error("ERR_INVALID_INPUT", "music_asset_id", "Choose a track from the NodeMotion audio stage.")
            if bool(body.image_asset_id) == bool(body.video_asset_id):
                raise _error("ERR_INVALID_INPUT", "image_asset_id", "Choose one NodeMotion background image or video.")
            kind, visual_id = ("image", body.image_asset_id) if body.image_asset_id else ("video", body.video_asset_id)
            if not eligible_visual(kind, visual_id):
                raise _error("ERR_INVALID_INPUT", f"{kind}_asset_id", "Choose a matching NodeMotion library asset.")
            background = TemplateInputs(media={"background": [visual_id]}, media_kinds={"background": [kind]})
            try:
                await draft_routes._create_draft(
                    DraftCreateRequest(
                        template_id=body.design, name=body.topic[:120],
                        music_asset_id=track.asset_id,
                        template_inputs=background,
                        song_info=SongInfo(song_name=track.track_name or None, artist=track.artist or None,
                                           language=track.language or None),
                    ),
                    song_notes=body.details,
                    agent_creation=creation,
                )
            except HTTPException as err:
                if err.status_code < 500:
                    raise _error("ERR_INVALID_INPUT", "music_asset_id", "Select a valid audio asset.") from None
                raise
            _start_lyrics(identity)
    return await status(job_id)


async def retry(job_id: str) -> dict:
    workflow, identity, _ = _parts(job_id)
    current = await status(job_id)
    if current["estado"] != "failed" and not (
        workflow == "promo" and current["estado"] == "needs_input" and current["etapa"] == "approval"
    ):
        raise _error("ERR_WRONG_STAGE")
    if workflow == "promo":
        from src.presentation.api.routers import promos

        try:
            await promos.service.retry(identity)
        except ValueError:
            raise _error("ERR_WRONG_STAGE", "job", "Send a brief correction if there is no saved proposal.") from None
    elif _start_lyrics(identity) is None:
        raise _error("ERR_WRONG_STAGE")
    return await status(job_id)


async def correct(job_id: str, message: str) -> dict:
    from src.presentation.api.routers import promos

    workflow, identity, _ = _parts(job_id)
    if workflow != "promo":
        raise _error("ERR_WRONG_STAGE")
    try:
        await promos.service.send(identity, message)
    except ValueError:
        raise _error("ERR_WRONG_STAGE") from None
    return await status(job_id)


async def result(job_id: str) -> dict:
    current = await status(job_id)
    if current["estado"] != "completed":
        raise _error("ERR_NEEDS_REVIEW")
    return current


async def submit_lyrics_publication(job_id: str, body) -> dict:
    from pydantic import ValidationError
    from src.core import drafts
    from src.core.draft_details import DraftDetails, PLATFORMS, PlatformDetails, song_of
    from src.core.explainer import runtime
    from src.core.publication_text import strip_copies

    workflow, identity, _ = _parts(job_id)
    if workflow != "lyrics":
        raise _error("ERR_WRONG_STAGE")
    texts = {"A": body.thumbnail_a.strip(), "B": body.thumbnail_b.strip()}
    try:
        if set(body.copies) != set(PLATFORMS) or not all(texts.values()) or texts["A"].casefold() == texts["B"].casefold():
            raise ValueError
        copies = strip_copies({platform: PlatformDetails.model_validate(data) for platform, data in body.copies.items()})
        if any(not data.title.strip() or not data.description.strip() for data in copies.values()):
            raise ValueError
    except (ValueError, ValidationError):
        raise _error("ERR_INVALID_INPUT", "copies", "Provide complete copy for five outputs and two distinct thumbnails.") from None

    async with runtime.named_lock(f"nodemotion-publication-{identity}"):
        current = await status(job_id)
        if current["estado"] != "needs_input" or current["etapa"] != "publicacion":
            raise _error("ERR_WRONG_STAGE")
        job = drafts.load_job(identity)
        if job is None:
            raise _error("ERR_NOT_FOUND")
        title, artist = song_of(job)
        details = DraftDetails(song_name=title, artist=artist, copies=copies)
        details._thumbnail_texts = texts
        details._thumbnail_selected = body.selected
        if await drafts.save_details(identity, details, edited=False) is None or _start_lyrics(identity) is None:
            raise _error("ERR_WRONG_STAGE")
    return await status(job_id)

"""Shared, authenticated editorial entry points for the web."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from src.editorial import edition_batches, edition_scope, handoff, requests
from src.editorial.capabilities import image_catalog, video_catalog, video_design
from src.editorial.executor import editorial_capabilities, executor_path
from src.presentation.api.routers.agent_image_catalog import CreateImageJob
from src.presentation.api.routers.explainer import get_edition_service
from src.schedule.auth import require_editorial_operator, require_schedule

router = APIRouter(prefix="/editorial", tags=["editorial"], dependencies=[Depends(require_schedule)])


class JobOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=8, max_length=128)
    agent: requests.AgentOptions


class ImageRequest(JobOptions):
    image: CreateImageJob


class EditionRequest(JobOptions):
    video_id: str = Field(min_length=1, max_length=200)
    locale: str = Field(min_length=2, max_length=20)


def public(row: dict) -> dict:
    return {k: row[k] for k in ("id", "kind", "state", "stage", "revision", "post_id", "error") if k in row}


@router.get("/capabilities")
async def capabilities(request: Request, category: str, design: str | None = None):
    options = await editorial_capabilities(authorized=request.state.schedule_editorial_operator)
    video = [entry for cat, entries in video_catalog() if cat["id"] == category for entry in entries]
    return {**options, "operator": request.state.schedule_editorial_operator,
            "shared_executor": bool(executor_path()), "video_designs": video, "image_designs": image_catalog(category),
            "video_design": video_design(category, design) if design else None}


@router.get("/editions/preflight")
async def edition_preflight(request: Request, video_id: str, locale: str):
    require_editorial_operator(request)
    from src.core.explainer.editions.service import EditionError
    try:
        return await edition_scope.preflight(get_edition_service(), video_id, locale)
    except EditionError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


class HandoffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    video_id: str = Field(min_length=1, max_length=200)
    locale: str = Field(min_length=2, max_length=20)


@router.post("/editions/handoff", status_code=201)
async def issue_handoff(body: HandoffRequest, request: Request):
    check = await edition_preflight(request, body.video_id, body.locale)
    if not check["ready"]:
        raise HTTPException(422, check["issues"][0]["message"])
    if check["next_action"] not in {"create", "resume"}:
        raise HTTPException(409, "Ya existe una edición activa o lista para revisar.")
    return await handoff.issue(body.video_id, request.state.schedule_actor, check)


@router.post("/editions", status_code=202)
async def create_edition(body: EditionRequest, request: Request):
    require_editorial_operator(request)
    check = await edition_preflight(request, body.video_id, body.locale)
    if not check["ready"]:
        raise HTTPException(422, check["issues"][0]["message"])
    if check["next_action"] in {"wait", "review", "ready"}:
        return {"kind": "edition", "state": "completed", "stage": "production", "revision": check["revision"]}
    try:
        row = await requests.create(request.state.schedule_actor, body.request_id, "edition", {
            "video_id": check["video_id"], "locale": check["locale"], "source_revision": check["source_revision"],
        }, body.agent, batch_managed=check.get("native_scene", False))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return public(row)


@router.post("/edition-batches", status_code=202)
async def create_edition_batch(body: EditionRequest, request: Request):
    require_editorial_operator(request)
    from src.core.explainer.editions.service import EditionError
    if body.locale != "all_supported":
        raise HTTPException(422, "Elige todas las ediciones compatibles.")
    try:
        service = get_edition_service()
        row = edition_batches.find(body.video_id, service.source_revision(body.video_id))
        if row is None:
            await requests.check_agent(body.agent)
            row = await edition_batches.create(service, body.video_id, request.state.schedule_actor, body.agent)
    except EditionError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return edition_batches.status(row)


@router.get("/edition-batches")
async def get_edition_batch(video_id: str, request: Request):
    require_editorial_operator(request)
    from src.core.explainer.editions.service import EditionError
    try:
        get_edition_service()._video(video_id)
    except EditionError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    return edition_batches.status(edition_batches.find(video_id))


@router.post("/images", status_code=202)
async def create_image(body: ImageRequest, request: Request):
    require_editorial_operator(request)
    design = next((d for d in image_catalog(body.image.category_id) if d["id"] == body.image.design_id), None)
    if not design or body.image.format not in design["formats"] or body.image.post_type not in design["post_types"]:
        raise HTTPException(422, "La plantilla de la categoría no admite esta preparación de imagen por MCP.")
    try:
        row = await requests.create(request.state.schedule_actor, body.request_id, "image",
                                    body.image.model_dump(), body.agent)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return public(row)


@router.get("/jobs")
async def active_job(request: Request, kind: str, subject: str, locale: str = ""):
    require_editorial_operator(request)
    for row in reversed(requests.edition_requests({"actor": request.state.schedule_actor, "kind": kind})):
        if row["state"] not in requests.ACTIVE:
            continue
        payload = row["payload"]
        if kind == "edition" and payload["video_id"] == subject and payload["locale"] == locale:
            return public(row)
        if kind == "image" and payload["category_id"] == subject:
            return public(row)
    return None


@router.get("/jobs/{key}")
async def job(key: str, request: Request):
    require_editorial_operator(request)
    row = requests.requests().get(key) or requests.batches().get(key)
    if not row or row["actor"] != request.state.schedule_actor:
        raise HTTPException(404, "Encargo editorial no encontrado.")
    return public(row)

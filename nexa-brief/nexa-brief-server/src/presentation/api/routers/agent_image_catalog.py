"""Catálogo de imágenes para la pasarela de agentes."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from src.config.settings import BASE_DIR, settings
from src.core.image_posts.agent_jobs import ImageAgentJobs, ImageJobError, design_fingerprint, stage_instruction, stage_model
from src.core.image_posts.designs import list_image_designs
from src.adapters.data.publication_factory import get_publication_components

logger = logging.getLogger(__name__)


def require_image_agent(x_nexa_agent: str | None = Header(default=None, alias="X-Nexa-Agente")) -> None:
    # La credencial y su rotación pertenecen a la pasarela de agente existente.
    try:
        from src.presentation.api.routers.agente import require_agent
    except ImportError:
        raise HTTPException(status_code=503, detail={"codigo": "ERR_UNAVAILABLE"}) from None
    require_agent(x_nexa_agent)


router = APIRouter(prefix="/agente/images", tags=["agente-imagenes"],
                   dependencies=[Depends(require_image_agent)])


class CreateImageJob(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    design_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,127}$")
    topic: str = Field(min_length=5, max_length=200)
    format: str = "4:5"
    post_type: Literal["image", "carousel"] = "image"


class CreationStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(pattern=r"^[0-9a-f]{48}$")


def _error(exc: Exception) -> None:
    if isinstance(exc, HTTPException):
        raise exc
    if isinstance(exc, ImageJobError):
        status = {"ERR_NOT_FOUND": 404, "ERR_WRONG_STAGE": 409,
                  "ERR_NEEDS_REVIEW": 409, "ERR_INVALID_INPUT": 422}.get(exc.code, 503)
        fields = exc.fields or ([{"campo": "stage", "problema": str(exc)}]
                                if str(exc) != exc.code else [])
        raise HTTPException(status_code=status, detail={"codigo": exc.code, "campos": fields}) from None
    logger.exception("Error en trabajo de imagen")
    raise HTTPException(status_code=503, detail={"codigo": "ERR_UNAVAILABLE"}) from None


def _design(design_id: str):
    return next((item for item in list_image_designs(BASE_DIR / "src/designs")
                 if item.manifest["id"] == design_id), None)


def _job(job_id: str) -> tuple[dict, Any]:
    job = ImageAgentJobs().get(job_id)
    if not job:
        raise ImageJobError("ERR_NOT_FOUND")
    design = _design(job["design_id"])
    if not design or design_fingerprint(design, job.get("post_type", "image")) != job["design_fingerprint"]:
        raise ImageJobError("ERR_NEEDS_REVIEW")
    return job, design


def _job_record(job: dict):
    if not job["publication_id"]:
        return None
    from src.core.image_posts.artwork import latest_post_revision

    service = get_publication_components().service
    record = service.get(job["publication_id"])
    return latest_post_revision(service, record) if record else None


def _public_job(job: dict, design) -> dict:
    stage = design.flow.next_stage(set(job["outputs"]))
    result: dict[str, Any] = {"job_id": job["job_id"], "topic": job["topic"],
                              "format": job["format"], "post_type": job.get("post_type", "image"),
                              "revision": job["revision"],
                              "completed_stages": list(job["outputs"])}
    if stage:
        result.update({"state": "needs_input", "stage": stage.id,
                       "next_tool": "v2_submit_image_post_stage"})
    elif job["publication_id"]:
        record = _job_record(job)
        if not record:
            raise ImageJobError("ERR_NEEDS_REVIEW")
        result.update({"state": record.status.value, "post_id": record.post_id,
                       "revision": record.revision,
                       "assets": [{"asset_id": slide.asset_id, "width": slide.width,
                                   "height": slide.height, "sha256": slide.sha256}
                                  for slide in record.technical.slides]})
        if record.status.value == "failed":
            trace = get_publication_components().service.get_trace(record) or {}
            failed_qc = next((event.get("qc", {}) for event in reversed(trace.get("events", []))
                              if event.get("step") == "render_qc" and event.get("status") == "failed"), {})
            blocks = [item for item in failed_qc.get("overflow_blocks", [])
                      if item in {"stat", "headline", "headline_xl", "body", "columna completa"}]
            if failed_qc.get("overflow"):
                result["failure"] = {"code": "TEXT_OVERFLOW", "blocks": blocks,
                                     "message": "El texto no cabe. Crea otro trabajo con un texto más breve."}
                result["next_tool"] = "v2_create_image_post"
            else:
                result["failure"] = {"code": "RENDER_FAILED", "message": "El render falló; puedes reintentarlo."}
    else:
        result.update({"state": "ready_to_render", "next_tool": "v2_render_image_post"})
    return result


@router.get("/capabilities")
def image_capabilities() -> dict:
    return {"idempotent_creation": 1, "formats": ["4:5", "3:5", "9:16"],
            "media": ["typographic", "licensed_photographs"], "output": ["single_image", "carousel_5"]}


@router.post("/creation-status")
def image_creation_status(body: CreationStatus) -> dict:
    try:
        return {"state": ImageAgentJobs().creation_status(body.request_key)}
    except Exception as exc:
        _error(exc)


@router.post("/jobs", status_code=201)
async def create_image_job(body: CreateImageJob,
                           idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> dict:
    try:
        design = _design(body.design_id)
        if not design or design.manifest["category"] != body.category_id:
            raise ImageJobError("ERR_NOT_FOUND")
        if body.post_type == "carousel":
            from src.core.image_posts.carousel_jobs import supported
            if not supported(design.root):
                raise ImageJobError("ERR_INVALID_INPUT", "Este diseño todavía no admite carruseles")
        job = await ImageAgentJobs().create(design, body.topic, body.format, idempotency_key or "", body.post_type)
        return _public_job(job, design)
    except Exception as exc:
        _error(exc)


@router.get("/jobs/{job_id}")
def get_image_job(job_id: str) -> dict:
    try:
        job, design = _job(job_id)
        return _public_job(job, design)
    except Exception as exc:
        _error(exc)


@router.get("/jobs/{job_id}/instructions")
def image_job_instructions(job_id: str) -> dict:
    try:
        job, design = _job(job_id)
        stage = design.flow.next_stage(set(job["outputs"]))
        if not stage:
            raise ImageJobError("ERR_WRONG_STAGE")
        model = stage_model(job, stage.id)
        if not model:
            raise ImageJobError("ERR_NEEDS_REVIEW")
        guide = design.skill()
        if job.get("post_type", "image") == "carousel":
            guide += "\n\nEste trabajo es un carrusel de cinco láminas; usa el esquema e instrucciones de carrusel de cada etapa."
        instructions = stage_instruction(job, design, stage.id)
        if job.get("post_type", "image") == "carousel":
            if stage.id == "media":
                instructions += "\nPara Rough tipográfico, envía queries vacía. Para Rough fotográfico, busca una foto pertinente."
            if stage.id == "slides":
                instructions += "\nElige visual_style: fotografico (predeterminado; foto en las cuatro primeras láminas y cierre tipográfico) o tipografico (sin fotos; usa solo hero_text y media_index null). Créditos visibles: solo autor, licencia y fuente, sin URL."
        return {"job_id": job_id, "topic": job["topic"], "format": job["format"],
                "post_type": job.get("post_type", "image"),
                "stage": stage.id, "instructions": instructions,
                "design_guide": guide, "schema": model.model_json_schema(), "context": job["outputs"]}
    except Exception as exc:
        _error(exc)


@router.post("/jobs/{job_id}/stages/{stage_id}")
async def submit_image_stage(job_id: str, stage_id: str, body: dict[str, Any]) -> dict:
    try:
        if len(json.dumps(body, ensure_ascii=False)) > 100_000:
            raise ImageJobError("ERR_INVALID_INPUT")
        _, design = _job(job_id)
        job = await ImageAgentJobs().submit(design, job_id, stage_id, body,
                                            image_cache=get_publication_components().service.image_cache)
        return _public_job(job, design)
    except Exception as exc:
        _error(exc)


@router.post("/jobs/{job_id}/render", status_code=202)
async def render_image_job(job_id: str) -> dict:
    return await start_image_job_render(job_id)


async def start_image_job_render(job_id: str, *, rerender: bool = True) -> dict:
    try:
        from src.core.explainer.runtime import named_lock

        if not re.fullmatch(r"ijob_[a-f0-9]{32}", job_id):
            raise ImageJobError("ERR_NOT_FOUND")
        async with named_lock("image-agent-" + job_id):
            job, design = _job(job_id)
            service = get_publication_components().service
            current = _job_record(job)
            if current and not rerender:
                if current.status.value in {"rendering", "ready_for_review"}:
                    return _public_job(job, design)
                if current.status.value != "draft":
                    raise ImageJobError("ERR_WRONG_STAGE")
            if current and current.status.value == "ready_for_review":
                # A changed renderer creates an immutable revision that must be reviewed again.
                from src.core.image_posts.artwork import ImagePostArtwork

                await ImagePostArtwork(service).export(current, current.revision, current.technical.composition_plan.format)
            else:
                record = await ImageAgentJobs().build_publication(job_id, service)
                await service.start_render(record.technical.composition_plan.plan_id, review_required=True)
            return _public_job(ImageAgentJobs().get(job_id), design)
    except Exception as exc:
        _error(exc)


@router.get("/jobs/{job_id}/assets/{asset_id}")
def image_job_asset(job_id: str, asset_id: str) -> Response:
    try:
        job, _ = _job(job_id)
        service = get_publication_components().service
        record = _job_record(job)
        slide = next((item for item in record.technical.slides if item.asset_id == asset_id), None) if record else None
        if not slide:
            raise ImageJobError("ERR_NOT_FOUND")
        with service.media.get(slide.storage_key) as content:
            return Response(content=content.read(), media_type="image/jpeg",
                            headers={"Cache-Control": "private, no-store"})
    except Exception as exc:
        _error(exc)


@router.get("/catalog")
def image_catalog() -> dict:
    try:
        categories = json.loads(settings.niches_path.read_text(encoding="utf-8"))["categories"]
        designs = list_image_designs(BASE_DIR / "src/designs")
        rows = []
        for category_id, category in categories.items():
            from src.core.image_posts.carousel_jobs import supported
            entries = [{**design.public_dict(), "post_types": ["image", "carousel"] if supported(design.root)
                        else ["image"], "carousel_visual_styles": _carousel_styles(design.root) if supported(design.root) else []}
                       for design in designs if design.manifest["category"] == category_id]
            if entries:
                rows.append({"id": category_id, "name": category.get("display_name", category_id),
                             "designs": entries})
        return {"categories": rows}
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=503, detail={"codigo": "ERR_UNAVAILABLE"}) from None


def _carousel_styles(root) -> list[dict]:
    path = root / "carousel_styles.json"
    if path.is_symlink():
        raise ValueError("Invalid carousel styles")
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    styles = data.get("styles")
    if not isinstance(styles, list) or not styles:
        raise ValueError("Invalid carousel styles")
    ids = set()
    for item in styles:
        if (not isinstance(item, dict) or set(item) != {"id", "name", "default", "description"}
                or not isinstance(item["id"], str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", item["id"])
                or item["id"] in ids or not isinstance(item["name"], str) or not item["name"].strip()
                or not isinstance(item["description"], str) or type(item["default"]) is not bool):
            raise ValueError("Invalid carousel style")
        ids.add(item["id"])
    if sum(row["default"] for row in styles) != 1:
        raise ValueError("Exactly one carousel style must be the default")
    return styles


@router.get("/designs/{design_id}/stages/{stage_id}")
def image_stage_instructions(design_id: str, stage_id: str) -> dict:
    try:
        design = next((item for item in list_image_designs(BASE_DIR / "src/designs")
                       if item.manifest["id"] == design_id), None)
        if design is None:
            raise HTTPException(status_code=404, detail={"codigo": "ERR_NOT_FOUND"})
        try:
            stage = design.flow.stage(stage_id)
        except ValueError:
            raise HTTPException(status_code=404, detail={"codigo": "ERR_NOT_FOUND"}) from None
        return {"stage": stage.id, "depends_on": list(stage.depends_on),
                "design_guide": design.skill(), "instructions": design.stage_prompt(stage.id)}
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=503, detail={"codigo": "ERR_UNAVAILABLE"}) from None

"""Rutas internas /agente: la unica puerta que usa la pasarela MCP.

Solo acepta lo habilitado en `src/core/agente/enabled.json`, nunca graba ni publica
(auto_record siempre falso) y no devuelve rutas, nombres de motores ni detalle de errores:
los fallos salen como codigos fijos y el detalle va al log.
"""
from __future__ import annotations

import hmac
import hashlib
import io
import inspect
import json
import os
import re
from pathlib import Path
from typing import Annotated, Literal

import structlog
from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.core.agente import catalog, flow
from src.editorial.handoff import router as handoff_router
from src.core.agente import designs as design_adapters
from src.core.agente.designs import atlas_en_mov_catalog as atlas_motion_catalog
from src.core.agente.designs import docs as design_docs
from src.core.nodemotion.promo.models import AuthoredPromoPlan
from src.core.thumbnails import selection as thumbnail_selection
from src.presentation.api.routers import agent_motion
from src.presentation.api.routers.explainer import get_producer

logger = structlog.get_logger(__name__)

TOKEN_FILE = Path(os.environ.get("NEXA_AGENTE_TOKEN_FILE",
                                 str(Path.home() / ".config/nexabrief-render-mcp/agente.token")))
_token_cache: dict = {"mtime": None, "value": ""}


def _agent_token() -> str:
    try:
        mtime = TOKEN_FILE.stat().st_mtime
        if _token_cache["mtime"] != mtime:
            _token_cache.update(mtime=mtime, value=TOKEN_FILE.read_text(encoding="utf-8").strip())
        return _token_cache["value"]
    except OSError:
        return ""


def require_agent(x_nexa_agent: str | None = Header(default=None, alias="X-Nexa-Agente")) -> None:
    """Credencial propia de la pasarela MCP: un archivo aparte, rotable, valido solo para /agente."""
    expected = _agent_token()
    if not expected:
        raise HTTPException(status_code=503, detail={"codigo": "ERR_UNAVAILABLE"})
    if not x_nexa_agent or not hmac.compare_digest(x_nexa_agent, expected):
        raise HTTPException(status_code=403, detail={"codigo": "ERR_FORBIDDEN"})


require_agente = require_agent
_agente_token = _agent_token
router = APIRouter(prefix="/agente", tags=["agente"], dependencies=[Depends(require_agent)])
router.include_router(handoff_router)

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_FRAME = re.compile(r"^frame-(\d+)-t([0-9.]+)\.png$")


def _fail(status: int, code: str, fields: list[dict] | None = None) -> HTTPException:
    detail: dict = {"codigo": code}
    if fields:
        detail["campos"] = fields
    return HTTPException(status_code=status, detail=detail)


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    category: str = Field(alias="categoria", pattern=r"^[a-z][a-z0-9_]{1,40}$")
    design: str = Field(alias="diseno", pattern=r"^[a-z][a-z0-9-]{1,40}$")
    topic: str = Field(alias="tema", min_length=5, max_length=200)
    details: str = Field("", alias="detalles", max_length=2000)
    duration_minutes: float | None = Field(None, alias="duracion_min", ge=1, le=30)
    character: str | None = Field(None, alias="personaje", pattern=r"^[a-z][a-z0-9-]{1,40}$")
    style: str | None = Field(None, alias="estilo", pattern=r"^[a-z][a-z0-9-]{0,63}$")
    voice: str | None = Field(None, alias="voz", pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")

    locale: str | None = Field(None, pattern=r"^(en-US|es-419)$")
    music_asset_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{1,128}$")
    use_template_audio: bool = False
    image_asset_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{1,128}$")
    video_asset_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{1,128}$")
    promo_plan: AuthoredPromoPlan | None = None
    thumbnail_recipe_id: str | None = Field(None, pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")
    editions: Literal["all_supported"] | None = None
    edition_actor: str | None = Field(None, pattern=r"^[A-Za-z0-9_.+@:-]{1,200}$")

    @field_validator("topic", "details")
    @classmethod
    def _clean(cls, value: str) -> str:
        if _CONTROL.search(value) or "<" in value or ">" in value:
            raise ValueError("unsupported characters")
        return value.strip()


def _characters(design_id: str) -> list[dict]:
    module = design_adapters.optional(design_id)
    return module.characters() if module else []


def _options(module, capability: str, pattern: str) -> dict:
    """Solo se anuncian las opciones declaradas por el adaptador del diseño."""
    provider = getattr(module, capability, None) if module else None
    if not callable(provider):
        return {capability: [], "default": None}
    result = provider()
    rows = result.get(capability, [])
    public = []
    for row in rows:
        ident = row["id"]
        if not re.fullmatch(pattern, ident):
            raise ValueError("identificador de opción inválido")
        description = row.get("idea", row.get("description", ""))
        if design_docs.INTERNAL.search(description):
            description = ""
        name = row.get("name", ident)
        if design_docs.INTERNAL.search(name):
            name = ident
        public.append({"id": ident, "nombre": name, "descripcion": description})
    default = result.get("default")
    ids = [row["id"] for row in public]
    if len(ids) != len(set(ids)) or (default is not None and default not in ids):
        raise ValueError("catálogo de opciones inválido")
    return {capability: public, "default": default}


def _styles(module) -> dict:
    return _options(module, "styles", r"[a-z][a-z0-9-]{0,63}")


def _voices(module) -> dict:
    return _options(module, "voices", r"[A-Za-z][A-Za-z0-9_-]{0,63}")


@router.get("/catalogo", name="catalogo")
async def list_catalog() -> dict:
    result = []
    for category in catalog.load()["categorias"]:
        designs = []
        for design in category["disenos"]:
            item = {k: design[k] for k in ("id", "nombre", "descripcion", "requiere_personaje", "formato")}
            item["personajes"] = _characters(design["id"])
            module = design_adapters.optional(design["id"])
            if module:
                item["duracion"] = module.durations()
            styles = _styles(module)
            item["estilos"] = styles["styles"]
            item["estilo_predeterminado"] = styles["default"]
            voices = _voices(module)
            item["voces"] = voices["voices"]
            item["voz_predeterminada"] = voices["default"]
            designs.append(item)
        result.append({"id": category["id"], "nombre": category["nombre"], "disenos": designs})
    from src.config.settings import BASE_DIR
    from src.core.agente.unified_catalog import add_video_languages

    payload = add_video_languages({"categorias": result,
            "duraciones": {"prueba_corta_min": [2, 2], "normal_min": [5, 30]}}, BASE_DIR / "src/templates")
    motion = agent_motion.catalog()
    if motion["disenos"]:
        payload["motion_category"] = motion
    return payload


@router.get("/design-context/{design}/stages/{stage}")
def design_context_stage(design: str, stage: str) -> dict:
    from src.core.agent import design_context as dc
    from src.config.profile_layout import layout_for_settings
    from src.config.settings import settings

    try:
        resources = layout_for_settings(settings).resources_dir if design == "promo-silhouette" and stage == "media" else None
        return dc.stage(settings.templates_dir, design, stage, resources=resources)
    except LookupError:
        raise _fail(404, "ERR_NOT_FOUND") from None
    except (ValueError, OSError):
        raise _fail(503, "ERR_UNAVAILABLE") from None


@router.get("/design-context/{design}/components")
def design_context_components(design: str, query: str = Query(default="", max_length=100),
                              offset: int = Query(default=0, ge=0), limit: int = Query(default=24, ge=1, le=50)) -> dict:
    from src.core.agent import design_context as dc
    from src.config.settings import settings

    try:
        return dc.components(settings.templates_dir, design, query, offset, limit)
    except LookupError:
        raise _fail(404, "ERR_NOT_FOUND") from None
    except ValueError:
        raise _fail(422, "ERR_INVALID_INPUT") from None
    except OSError:
        raise _fail(503, "ERR_UNAVAILABLE") from None


@router.get("/design-context/{design}/components/{component_id}")
def design_context_component(design: str, component_id: str) -> dict:
    from src.core.agent import design_context as dc
    from src.config.settings import settings

    try:
        return dc.component(settings.templates_dir, design, component_id)
    except LookupError:
        raise _fail(404, "ERR_NOT_FOUND") from None
    except ValueError:
        raise _fail(422, "ERR_INVALID_INPUT") from None
    except OSError:
        raise _fail(503, "ERR_UNAVAILABLE") from None


@router.get("/motion/context/{design}/{stage}")
def get_motion_context(design: str, stage: Literal["audio", "brief", "research", "script", "media", "publication"],
                             query: str = Query(default="", max_length=80)) -> dict:
    from src.core.nodemotion.shared.agent_context import context

    if _CONTROL.search(query):
        raise _fail(422, "ERR_INVALID_INPUT")
    result = context(design, stage, query)
    if result is None:
        raise _fail(422, "ERR_INVALID_INPUT")
    return result


@router.get("/catalog-unified", name="catalog_unified")
async def catalog_unified(content_type: Literal["all", "video", "image_post"] = "all") -> dict:
    """Read existing catalogs and enrich video designs with declared language editions."""
    result = {}
    if content_type in {"all", "video"}:
        from src.core.agente.unified_catalog import add_video_languages

        templates = Path(__file__).resolve().parents[3] / "templates"
        videos = await list_catalog()
        motion = videos.pop("motion_category", None)
        if motion:
            videos["categorias"].append(motion)
        result["video"] = add_video_languages(videos, templates)
    if content_type in {"all", "image_post"}:
        from src.presentation.api.routers.agent_image_catalog import image_catalog

        result["image_post"] = image_catalog()
    return result


def _own(production_id: str) -> dict:
    record = get_producer().get(production_id)
    if record is None or record.get("origin") != "agente":
        raise _fail(404, "ERR_NOT_FOUND")
    return record


def _stage_guard(record: dict, stage: str) -> None:
    if record.get("agente_stage") != stage or record.get("agente_wait") != "input":
        raise _fail(409, "ERR_WRONG_STAGE")


def _atlas_catalog_pair(record: dict):
    """Load the selected style catalogs once, and require the saved revision in both formats."""
    if record.get("design") != atlas_motion_catalog.DESIGN:
        raise _fail(404, "ERR_NOT_FOUND")
    style_id = record.get("estilo")
    if not isinstance(style_id, str):
        raise flow.StageError([{"campo": "estilo", "problema": "the requested style is no longer available"}])
    adapter = design_adapters.optional(atlas_motion_catalog.DESIGN)
    if adapter is None or not callable(getattr(adapter, "_service", None)):
        raise flow.StageError([{"campo": "catalogo", "problema": "could not load the style catalog"}])
    service = adapter._service()
    catalogs = {
        orientation: atlas_motion_catalog.catalog_for_style(service, style_id, orientation)
        for orientation in atlas_motion_catalog.FORMATS
    }
    saved_revision = record.get("style_revision")
    revisions = {item.get("estilo_revision") for item in catalogs.values()}
    if not isinstance(saved_revision, str) or len(revisions) != 1 or saved_revision not in revisions:
        raise flow.StageError([{"campo": "estilo", "problema": "the style revision changed; select the style again"}])
    return service, catalogs


def _component_types(catalog: dict) -> set[str]:
    return {piece["tipo"] for piece in catalog["piezas"]}


async def _run_stage(coro):
    try:
        return await coro
    except flow.StageError as exc:
        status = {"ERR_WRONG_STAGE": 409, "ERR_NEEDS_REVIEW": 409, "ERR_NOT_FOUND": 404,
                  "ERR_UNAVAILABLE": 503}.get(exc.code, 422)
        raise _fail(status, exc.code, exc.fields) from None
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - nada interno sale al cliente
        logger.error("agente_etapa_fallo", error=repr(exc)[:400])
        raise _fail(503, "ERR_UNAVAILABLE") from None


@router.get("/capabilities", name="agent_capabilities")
async def agent_capabilities() -> dict:
    try:
        fields = inspect.signature(get_producer().submit).parameters
        if not {"mcp_creation_key", "mcp_request_digest"} <= fields.keys():
            return {"idempotent_creation": 0}
        for category in catalog.load()["categorias"]:
            for design in category["disenos"]:
                adapter = design_adapters.optional(design["id"])
                parameters = inspect.signature(adapter.create).parameters
                if not {"creation_key", "request_digest"} <= parameters.keys():
                    return {"idempotent_creation": 0}
    except (AttributeError, KeyError, TypeError, ValueError, OSError):
        return {"idempotent_creation": 0}
    return {"idempotent_creation": 1}


class CreationStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(pattern=r"^[0-9a-f]{48}$")
    motion: bool = False


@router.post("/creation-status", name="agent_creation_status")
async def agent_creation_status(body: CreationStatusRequest) -> dict:
    request_key = body.request_key
    from src.core.explainer import runtime
    async with runtime.named_lock(f"mcp-create-{request_key}"):
        if body.motion:
            return {"state": "ready" if agent_motion.creation_status(request_key) else "not_found"}
        rows = [row for row in get_producer()._col().list() if row.get("mcp_creation_key") == request_key]
        if len(rows) > 1:
            raise _fail(503, "ERR_UNAVAILABLE")
        if not rows:
            return {"state": "not_found"}
        return {"state": "ready" if rows[0].get("mcp_creation_complete") else "incomplete"}


async def _persistent_editions(body, producer, record, agent):
    from src.editorial import requests
    from src.schedule.application.workflows import WorkflowRequest, create_workflow

    workflow = await create_workflow(WorkflowRequest(
        request_id=f"mcp-all-editions:{record['production_id']}", editorial_mode="mcp_cli",
        agent_model=agent.model, reasoning_effort=agent.effort, editions="all_supported",
        preparation={"category_path": body.category, "design": body.design, "topic": body.topic,
                     "description": body.details, "agent": agent.provider, "minutes": body.duration_minutes,
                     "estilo": body.style, "character_id": body.character},
    ), producer, actor=body.edition_actor, origin="mcp", editorial_production=record)
    batch = requests.batches().get(workflow["edition_batch_id"])
    return workflow, batch


@router.post("/jobs", status_code=202, name="crear")
async def create_job(body: JobRequest, idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None) -> dict:
    if idempotency_key is not None and not re.fullmatch(r"[0-9a-f]{48}", idempotency_key):
        raise _fail(422, "ERR_INVALID_INPUT")
    if body.locale is not None and body.design != "frontline-briefing":
        raise _fail(422, "ERR_INVALID_INPUT", [{"campo": "locale", "problema": "locale is available for Frontline"}])
    if bool(body.editions) != bool(body.edition_actor):
        raise _fail(422, "ERR_INVALID_INPUT")
    requested_thumbnail = None
    if body.thumbnail_recipe_id:
        try:
            requested_thumbnail = thumbnail_selection.resolve_request(body.category, body.design, body.thumbnail_recipe_id)
        except ValueError as exc:
            raise _fail(422, "ERR_INVALID_INPUT", [{"campo": "thumbnail_recipe_id", "problema": str(exc)}]) from exc
    if body.category == agent_motion.CATEGORY:
        if body.editions:
            raise _fail(422, "ERR_INVALID_INPUT")
        return await _run_stage(agent_motion.create(body, idempotency_key))
    if any((body.music_asset_id, body.use_template_audio, body.image_asset_id, body.video_asset_id, body.promo_plan)):
        raise _fail(422, "ERR_INVALID_INPUT")
    found = catalog.find(body.category, body.design)
    if found is None:
        raise _fail(404, "ERR_NOT_FOUND")
    _category, design = found
    fields: list[dict] = []
    character = body.character
    if design["requiere_personaje"]:
        known = {c["id"] for c in _characters(design["id"])}
        if character not in known:
            fields.append({"campo": "personaje", "problema": "required; select a character from the catalog"})
    elif character:
        fields.append({"campo": "personaje", "problema": "this design does not use a character"})
    module = design_adapters.optional(design["id"])
    if module is None:
        fields.append({"campo": "diseno", "problema": "this design is not yet available in assistant mode"})
        minutes, short = body.duration_minutes, False
    else:
        minutes, short, duration_fields = module.plan_request(body.duration_minutes)
        fields += duration_fields
        if body.style is not None and body.style not in {row["id"] for row in _styles(module)["styles"]}:
            fields.append({"campo": "estilo", "problema": "style is not available for this design"})
        if body.voice is not None and body.voice not in {row["id"] for row in _voices(module)["voices"]}:
            fields.append({"campo": "voz", "problema": "voice is not available for this design"})
    if fields:
        raise _fail(422, "ERR_INVALID_INPUT", fields)
    producer = get_producer()
    agent = None
    if body.editions:
        from src.config.settings import BASE_DIR
        from src.core.agente.unified_catalog import video_languages
        from src.editorial.edition_batches import default_agent
        from src.schedule.execution import ExecutorUnavailable

        if idempotency_key is None or not video_languages(body.design, BASE_DIR / "src/templates")["editions"]:
            raise _fail(422, "ERR_INVALID_INPUT")
        try:
            agent = await default_agent()
        except ExecutorUnavailable:
            raise _fail(503, "ERR_UNAVAILABLE") from None

    async def go():
        await producer.recover_interrupted()
        options = {}
        if idempotency_key is not None:
            options = {"creation_key": idempotency_key, "request_digest": digest}
        if body.locale is not None:
            options["locale"] = body.locale
        return await flow.create(producer, category=body.category, design=body.design, topic=body.topic,
                                 description=body.details, minutes=minutes, short=short, character=character,
                                 style=body.style, voice=body.voice, **options)
    optional = {key for key in ("locale", "editions", "edition_actor") if getattr(body, key) is None}
    if body.thumbnail_recipe_id is None:
        optional.add("thumbnail_recipe_id")
    digest_payload = body.model_dump(by_alias=True, exclude=optional)
    background = {}
    digest = hashlib.sha256(json.dumps(digest_payload, sort_keys=True,
                                       separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    try:
        if idempotency_key is None:
            record = await go()
            if requested_thumbnail:
                await producer._update(record["production_id"], thumbnail_recipe_id=requested_thumbnail)
        else:
            from src.core.explainer import runtime
            async with runtime.named_lock(f"mcp-create-{idempotency_key}"):
                matches = [row for row in producer._col().list() if row.get("mcp_creation_key") == idempotency_key]
                if len(matches) > 1:
                    raise _fail(409, "ERR_NEEDS_REVIEW")
                if matches:
                    record = matches[0]
                    if record.get("mcp_request_digest") != digest:
                        raise _fail(409, "ERR_INVALID_INPUT")
                    if not record.get("mcp_creation_complete"):
                        recover = getattr(module, "recover_creation", None)
                        if recover is None:
                            raise _fail(409, "ERR_NEEDS_REVIEW", [{"campo": "job", "problema":
                                        "The previous creation was interrupted before setup completed."}])
                        record = await recover(producer, record)
                else:
                    record = await go()
                if agent:
                    _, batch = await _persistent_editions(body, producer, record, agent)
                    background = {"edition_batch": {"id": batch["id"], "state": batch["state"]}}
                if not record.get("mcp_creation_complete"):
                    preference = {"thumbnail_recipe_id": requested_thumbnail} if requested_thumbnail else {}
                    await producer._update(record["production_id"], mcp_creation_complete=True, **preference)
                    record = producer.get(record["production_id"])
                    if record is None or record.get("mcp_creation_complete") is not True:
                        raise _fail(503, "ERR_UNAVAILABLE")
    except HTTPException:
        raise
    except ValueError as exc:
        logger.warning("agente_crear_rechazado", error=str(exc)[:300])
        raise _fail(429 if "cola" in str(exc) else 422, "ERR_QUOTA" if "cola" in str(exc) else "ERR_INVALID_INPUT") from exc
    except Exception as exc:  # noqa: BLE001
        logger.error("agente_crear_fallo", error=repr(exc)[:300])
        raise _fail(503, "ERR_UNAVAILABLE") from exc
    if record.get("agente_stage") == "direccion":
        return {"job_id": record["production_id"], "estado": "processing" if background else "needs_input",
                "siguiente": "consultar_trabajo" if background else "entregar_direccion",
                **flow.brief(record, "direccion"), **background}
    return {"job_id": record["production_id"], "estado": "processing" if background else "needs_input", "etapa": "investigacion",
            "siguiente": "consultar_trabajo" if background else "entregar_investigacion",
            **flow.brief(record, "investigacion"), **background}


@router.get("/jobs/{production_id}", name="estado")
async def get_job_status(production_id: str) -> dict:
    if agent_motion.matches(production_id):
        return await _run_stage(agent_motion.status(production_id))
    record = await flow.recover_audio(get_producer(), _own(production_id))
    record = await flow.recover_media(get_producer(), record)
    record = await flow.recover_post(get_producer(), record)
    return {"job_id": production_id, **flow.public_status(record)}


@router.get("/jobs/{production_id}/instrucciones", name="instrucciones")
async def get_job_instructions(production_id: str) -> dict:
    if agent_motion.matches(production_id):
        return await _run_stage(agent_motion.status(production_id))
    record = await flow.recover_audio(get_producer(), _own(production_id))
    record = await flow.recover_media(get_producer(), record)
    record = await flow.recover_post(get_producer(), record)
    status = flow.public_status(record)
    if status["estado"] != "needs_input":
        raise _fail(409, "ERR_WRONG_STAGE")
    # Private gateway metadata; not part of either public MCP response.
    out = {"job_id": production_id, "_design_key": record["design"],
           **flow.brief(record, root=flow.root_of(get_producer(), record))}
    if record["agente_stage"] == "escenas":
        out.update(flow.scene_context(get_producer(), record))
    if record["agente_stage"] in {"medios", "publicacion"} and flow.publishes_by_stage(record):
        plan, rows = thumbnail_selection.plan(record["category_path"], record["design"],
                                              record.get("thumbnail_recipe_id"))
        if rows:
            out["thumbnail_plan"] = plan
    if record["agente_stage"] == "medios":
        out["segmentos"] = [{"id": s["id"], "texto": s["text"][:100]} for s in
                            __import__("json").loads((flow.root_of(get_producer(), record) / "assets/script.json").read_text())["segments"]]
    return out


@router.get("/jobs/{production_id}/catalogo-piezas", name="buscar_piezas_atlas")
async def search_atlas_components(
    production_id: str,
    query: str | None = Query(default=None, max_length=100),
    family: str | None = Query(default=None, alias="familia", max_length=40, pattern=r"^[a-z][a-z0-9_-]{0,39}$"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=atlas_motion_catalog.DEFAULT_PAGE_SIZE, ge=1, le=atlas_motion_catalog.MAX_PAGE_SIZE),
) -> dict:
    record = _own(production_id)
    _stage_guard(record, "escenas")

    async def read():
        _service, catalogs = _atlas_catalog_pair(record)
        common_types = _component_types(catalogs["9x16"]) & _component_types(catalogs["16x9"])
        page = atlas_motion_catalog.catalog_index(
            _service, record["estilo"], orientation="9x16", query=query, family=family,
            offset=offset, limit=limit, _catalog=catalogs["9x16"], _allowed_types=common_types,
        )
        page.pop("formato", None)
        page["formatos"] = list(atlas_motion_catalog.FORMATS)
        return {"job_id": production_id, **page}

    return await _run_stage(read())


@router.get("/jobs/{production_id}/catalogo-piezas/{tipo}", name="detalle_pieza_atlas")
async def get_atlas_component(production_id: str, tipo: str) -> dict:
    record = _own(production_id)
    _stage_guard(record, "escenas")

    async def read():
        service, catalogs = _atlas_catalog_pair(record)
        pieces = {
            orientation: atlas_motion_catalog.catalog_detail(
                service, record["estilo"], tipo, orientation, _catalog=catalogs[orientation],
            )["pieza"]
            for orientation in atlas_motion_catalog.FORMATS
        }
        return {
            "job_id": production_id,
            "diseno": atlas_motion_catalog.DESIGN,
            "estilo": record["estilo"],
            "estilo_revision": record["style_revision"],
            "formatos": list(atlas_motion_catalog.FORMATS),
            "tipo": tipo,
            "contratos_por_formato": pieces,
        }

    return await _run_stage(read())


@router.post("/jobs/{production_id}/direccion", name="direccion")
async def submit_direction(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "direccion")
    fresh = await _run_stage(flow.deliver_direction(get_producer(), record, body))
    return {"job_id": production_id, "estado": "needs_input", "siguiente": "entregar_investigacion",
            **flow.brief(fresh, "investigacion")}


@router.post("/jobs/{production_id}/investigacion", name="investigacion")
async def submit_research(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "investigacion")
    data = await _run_stage(flow.deliver_research(get_producer(), record, body.get("markdown", ""), body.get("fuentes", [])))
    return {"job_id": production_id, "estado": "needs_input", "siguiente": "entregar_guion", **flow.brief(get_producer().get(production_id), "guion"), **data}


@router.post("/jobs/{production_id}/guion", name="guion")
async def submit_script(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "guion")
    data = await _run_stage(flow.deliver_script(get_producer(), record, body.get("segmentos", []), body.get("publicacion", {})))
    fresh = get_producer().get(production_id)
    if getattr(flow.adapter(fresh), "BACKGROUND_MEDIA", False) and fresh.get("agente_audio") == "running":
        return {"job_id": production_id, "estado": "processing", "siguiente": "consultar_trabajo",
                **flow.brief(fresh, "medios"), **data}
    return {"job_id": production_id, "estado": "needs_input", "siguiente": "entregar_medios",
            **flow.brief(fresh, "medios"), **data}


@router.post("/jobs/{production_id}/medios", name="medios")
async def submit_media(production_id: str, body: dict = Body(...)) -> dict:
    record = await flow.recover_audio(get_producer(), _own(production_id))
    record = await flow.recover_media(get_producer(), record)
    record = await flow.recover_post(get_producer(), record)
    if record.get("agente_stage") not in {"medios", "escenas"} or record.get("agente_wait") != "input":
        raise _fail(409, "ERR_WRONG_STAGE")
    if getattr(flow.adapter(record), "BACKGROUND_MEDIA", False):
        data = await _run_stage(flow.start_media(get_producer(), record, body.get("imagenes", []), body.get("clips", [])))
        return {"job_id": production_id, **data}
    data = await _run_stage(flow.deliver_media(get_producer(), record, body.get("imagenes", []), body.get("clips", [])))
    return {"job_id": production_id, "siguiente": "entregar_escenas" if data["etapa"] == "escenas" else "entregar_medios", **data}


@router.post("/jobs/{production_id}/escenas", name="escenas")
async def submit_scenes(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "escenas")
    data = await _run_stage(flow.deliver_scene(get_producer(), record, body))
    return {"job_id": production_id, **data}


def _design_hook(record: dict, name: str):
    hook = getattr(flow.adapter(record), name, None)
    if hook is None:
        raise _fail(404, "ERR_NOT_FOUND")
    return hook


def _with_image(data: dict) -> dict:
    import base64
    out = dict(data)
    out["imagen_jpeg_base64"] = base64.b64encode(out.pop("imagen_jpeg")).decode("ascii")
    return out


@router.get("/jobs/{production_id}/recetas/{pagina}", name="ver_recetas")
async def get_recipe_sheet(production_id: str, pagina: int) -> dict:
    """Hoja de recetas (planos de los videos terminados del diseño), con la ficha de cada receta."""
    record = _own(production_id)
    if record.get("agente_stage") not in {"guion", "medios", "escenas", "revision"} or record.get("agente_wait") != "input":
        raise _fail(409, "ERR_WRONG_STAGE")
    hook = _design_hook(record, "recipe_sheet")
    return {"job_id": production_id, **_with_image(await _run_stage(hook(get_producer(), record, pagina)))}


@router.get("/jobs/{production_id}/musica/{asset_id}", name="ver_musica")
async def get_music_track(production_id: str, asset_id: str) -> dict:
    """Pista de la biblioteca con su licencia, pulso y golpes medidos por el servidor."""
    record = _own(production_id)
    if record.get("agente_stage") not in {"guion", "medios", "escenas", "revision"} or record.get("agente_wait") != "input":
        raise _fail(409, "ERR_WRONG_STAGE")
    hook = _design_hook(record, "music_track")

    async def read():
        import asyncio
        return await asyncio.to_thread(hook, asset_id)
    return {"job_id": production_id, **await _run_stage(read())}


@router.get("/jobs/{production_id}/revision/{formato}/{pagina}", name="ver_hojas_revision")
async def get_review_sheet(production_id: str, formato: Literal["16x9", "9x16"], pagina: int) -> dict:
    """Hoja de contacto del video armado: un cuadro por plano, numerado."""
    record = _own(production_id)
    _stage_guard(record, "revision")
    hook = _design_hook(record, "review_sheet")
    return {"job_id": production_id, **_with_image(await _run_stage(hook(get_producer(), record, formato, pagina)))}


@router.post("/jobs/{production_id}/revision", name="entregar_revision")
async def submit_review(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "revision")
    hook = _design_hook(record, "deliver_review")
    data = await _run_stage(hook(get_producer(), record, body))
    fresh = get_producer().get(production_id)
    return {"job_id": production_id, **data, **flow.brief(fresh, data["etapa"], root=flow.root_of(get_producer(), fresh))}


@router.get("/jobs/{production_id}/thumbnail-recipes")
def list_thumbnail_recipes(production_id: str, scope: Literal["auto", "own", "shared"] = "auto",
                           format: Literal["16:9", "9:16"] = "16:9") -> dict:
    from src.core.thumbnails import catalog

    record = _own(production_id)
    category = record["category_path"].split("/", 1)[0]
    plan, rows = thumbnail_selection.plan(category, record["design"], record.get("thumbnail_recipe_id"),
                                          scope=scope, format=format)
    return {
        "category_id": category, "design_id": record["design"], "scope": scope,
        **plan,
        "count": len(rows), "recipes": [catalog.agent_entry(row) for row in rows],
    }


@router.get("/jobs/{production_id}/thumbnail-recipes/{recipe_id}")
def get_thumbnail_recipe(production_id: str, recipe_id: str) -> dict:
    from src.core.thumbnails import catalog

    record = _own(production_id)
    category = record["category_path"].split("/", 1)[0]
    try:
        row = catalog.find(recipe_id)
        if row not in catalog.scoped_entries(category, record["design"], format=row["format"]):
            raise ValueError("Unavailable recipe")
        recipe = catalog.resolve(row["id"])
    except ValueError as exc:
        raise HTTPException(404, "Miniatura no disponible para este diseño") from exc
    return {
        **catalog.agent_entry(row), "revision": catalog.revision(row["id"]), "guide": recipe["guide"],
        "example_texts": recipe["inputs"]["texts"],
    }


@router.post("/jobs/{production_id}/publicacion", name="publicacion")
async def submit_publication(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "publicacion")
    return await _run_stage(flow.deliver_publication(get_producer(), record, body))


@router.post("/jobs/{production_id}/reanudar", status_code=202, name="reanudar")
async def retry_job(production_id: str) -> dict:
    if agent_motion.matches(production_id):
        return await _run_stage(agent_motion.retry(production_id))
    record = await flow.recover_audio(get_producer(), _own(production_id))
    record = await flow.recover_media(get_producer(), record)
    record = await flow.recover_post(get_producer(), record)
    data = await _run_stage(flow.retry(get_producer(), record))
    return {"job_id": production_id, "estado": "processing", **data}


class MotionCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000)


@router.post("/jobs/{production_id}/correccion", status_code=202)
async def correct_motion_job(production_id: str, body: MotionCorrection) -> dict:
    return await _run_stage(agent_motion.correct(production_id, body.message))


class MotionPublication(BaseModel):
    model_config = ConfigDict(extra="forbid")
    copies: dict[str, dict] = Field(min_length=5, max_length=5)
    thumbnail_a: str = Field(min_length=1, max_length=100)
    thumbnail_b: str = Field(min_length=1, max_length=100)
    selected: Literal["A", "B"] = "A"


@router.post("/jobs/{production_id}/motion-publication", status_code=202)
async def submit_motion_publication(production_id: str, body: MotionPublication) -> dict:
    return await _run_stage(agent_motion.submit_lyrics_publication(production_id, body))


@router.get("/jobs/{production_id}/resultado", name="resultado")
async def get_job_result(production_id: str) -> dict:
    if agent_motion.matches(production_id):
        return await _run_stage(agent_motion.result(production_id))
    record = _own(production_id)
    if record.get("design") in {"promo-silhouette", "sovereign-reel", "vida-en-escena", "frontline-briefing"} and record.get("agente_wait") == "human_review":
        return {"job_id": production_id, "estado": "needs_review", "titulo": record["topic"],
                "ubicacion": "Preparación", "listo_para_grabar": False, "grabado": False,
                "human_approval_required": True}
    if record.get("agente_stage") != "listo":
        raise _fail(409, "ERR_WRONG_STAGE")
    from src.core.explainer.catalog import get_video

    video = get_video(record["video_id"])
    if video is None or not video.ready or not video.publish_ready:
        raise _fail(409, "ERR_NEEDS_REVIEW")
    return {"job_id": production_id, "estado": "completed", "video_id": record["video_id"],
            "titulo": record["topic"], "ubicacion": "Biblioteca", "listo_para_grabar": True, "grabado": False,
            "_category_key": record["category_path"], "_design_key": record["design"]}


@router.get("/jobs/{production_id}/avance", name="avance")
async def get_job_progress(production_id: str) -> dict:
    if agent_motion.matches(production_id):
        return await _run_stage(agent_motion.status(production_id))
    record = _own(production_id)
    return {"job_id": production_id, "escenas": flow.adapter(record).progress(flow.root_of(get_producer(), record))}


def _localization_record(production_id: str, locale: str):
    from src.core.markets import get_market
    try:
        market = get_market(locale)
    except ValueError:
        raise _fail(422, "ERR_INVALID_INPUT") from None
    if market.locale == "es-419":
        raise _fail(422, "ERR_INVALID_INPUT")
    record = _own(production_id)
    if record.get("agente_stage") != "listo":
        raise _fail(409, "ERR_WRONG_STAGE")
    return record, market.locale


async def _localization_status(production_id: str, locale: str) -> dict:
    from src.presentation.api.routers.explainer import get_edition_service
    from src.core.explainer.editions.service import EditionError
    record, locale = _localization_record(production_id, locale)
    service = get_edition_service()
    try:
        await service.reconcile(video_id=record["video_id"])
        preflight = await service.preflight(record["video_id"], locale)
        entry = next((v for v in service.list(record["video_id"])["locales"] if v["locale"] == locale), None)
        if entry is None:
            raise _fail(404, "ERR_NOT_FOUND")
        job = service.get_job(entry["job_id"]) if entry.get("job_id") else None
        from src.adapters.agent.factory import get_agent
        from src.core.ports.agent_port import AgentIsolationUnavailableError
        try:
            codex_ready = get_agent("codex").available()
        except (AgentIsolationUnavailableError, OSError):
            codex_ready = False
        external_ready = not any(issue.get("level") == "error" and issue.get("field") != "agent"
                                 for issue in preflight.get("issues", []))
        external_next = {"wait": "v2_get_language_edition", "review": "review", "ready": "ready"}.get(
            preflight.get("next_action"), "v2_get_language_context")
        return {"external_editorial_ready": external_ready, "external_next_action": external_next,
                "locale": locale, "status": entry["status"], "job_status": job.get("status") if job else None,
                "stage": job.get("stage") if job else None, "percent": job.get("percent") if job else None,
                "revision": entry.get("revision"), "resumable": bool(entry.get("resumable")),
                "preflight_ready": bool(preflight.get("ready") and codex_ready), "next_action": preflight.get("next_action"),
                "provider_status": (preflight.get("provider") or {}).get("status", "not_checked"),
                "provider_quota_verified": bool((preflight.get("provider") or {}).get("quota_verified")),
                "codex_ready": bool(codex_ready), "requires_review": entry["status"] == "needs_review"}
    except EditionError as exc:
        raise _fail(404 if exc.status == 404 else 422, "ERR_NOT_FOUND" if exc.status == 404 else "ERR_INVALID_INPUT") from None


@router.get("/jobs/{production_id}/localizaciones/{locale}/contexto", name="contexto_idioma")
async def localization_context(production_id: str, locale: str) -> dict:
    from src.editorial import edition_scope
    from src.core.explainer.editions.service import EditionError
    from src.presentation.api.routers.explainer import get_edition_service
    record, canonical = _localization_record(production_id, "zh-CN" if locale == edition_scope.BOTH else locale)
    locale = edition_scope.BOTH if locale == edition_scope.BOTH else canonical
    try:
        return await edition_scope.context(get_edition_service(), record["video_id"], locale)
    except EditionError as exc:
        raise _fail(404 if exc.status == 404 else 422,
                    "ERR_NOT_FOUND" if exc.status == 404 else "ERR_INVALID_INPUT") from None
    except (ValueError, OSError):
        raise _fail(422, "ERR_INVALID_INPUT") from None


class AllEditionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: str = Field(pattern=r"^[A-Za-z0-9_.+@:-]{1,200}$")


@router.post("/jobs/{production_id}/edition-batch", status_code=202)
async def create_all_editions(production_id: str, body: AllEditionsRequest) -> dict:
    from src.core.explainer.editions.service import EditionError
    from src.editorial import edition_batches
    from src.presentation.api.routers.explainer import get_edition_service
    from src.schedule.execution import ExecutorUnavailable

    record = _own(production_id)
    if record.get("agente_stage") != "listo":
        raise _fail(409, "ERR_WRONG_STAGE")
    try:
        service = get_edition_service()
        revision = service.source_revision(record["video_id"])
        row = edition_batches.find(record["video_id"], revision)
        if row is None:
            agent = await edition_batches.default_agent()
            row = await edition_batches.create(service, record["video_id"], body.actor, agent)
        return edition_batches.status(row, external=True)
    except EditionError as exc:
        raise _fail(exc.status, "ERR_INVALID_INPUT") from None
    except ExecutorUnavailable:
        raise _fail(503, "ERR_UNAVAILABLE") from None


@router.get("/jobs/{production_id}/edition-batch")
async def all_editions_status(production_id: str) -> dict | None:
    from src.editorial import edition_batches
    return edition_batches.status(edition_batches.find(_own(production_id)["video_id"]), external=True)


class ExternalEditionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_revision: str = Field(min_length=1, max_length=100)
    source_hash: str = Field(min_length=1, max_length=128)
    output: dict


@router.post("/jobs/{production_id}/localizaciones/{locale}/entrega", name="entregar_idioma")
async def submit_localization_editorial(production_id: str, locale: str, body: ExternalEditionRequest) -> dict:
    from src.editorial import edition_scope
    from src.core.explainer.editions.service import EditionError
    from src.presentation.api.routers.explainer import get_edition_service
    record, canonical = _localization_record(production_id, "zh-CN" if locale == edition_scope.BOTH else locale)
    locale = edition_scope.BOTH if locale == edition_scope.BOTH else canonical
    if len(json.dumps(body.output, ensure_ascii=False)) > 1_000_000:
        raise _fail(422, "ERR_INVALID_INPUT")
    try:
        return await edition_scope.submit(get_edition_service(), record["video_id"], locale,
                                     body.source_revision, body.source_hash, body.output)
    except EditionError as exc:
        raise _fail(409 if exc.status == 409 else 422,
                    "ERR_WRONG_STAGE" if exc.status == 409 else "ERR_INVALID_INPUT") from None


@router.get("/jobs/{production_id}/localizaciones/{locale}", name="estado_idioma")
async def localization_status(production_id: str, locale: str) -> dict:
    from src.editorial import edition_scope
    if locale == edition_scope.BOTH:
        return {"locale": locale, "editions": [await _localization_status(production_id, target)
                                             for target in edition_scope.CHINESE]}
    return await _localization_status(production_id, locale)


@router.post("/jobs/{production_id}/localizaciones/{locale}", status_code=202, name="preparar_idioma")
async def prepare_localization(production_id: str, locale: str) -> dict:
    from src.presentation.api.routers.explainer import get_edition_service
    from src.core.explainer.editions.service import EditionError
    record, locale = _localization_record(production_id, locale)
    status = await _localization_status(production_id, locale)
    if status["next_action"] in {"wait", "review", "ready"}:
        return status
    service = get_edition_service()
    if not status["codex_ready"]:
        raise _fail(409, "ERR_UNAVAILABLE")
    try:
        if status["next_action"] == "resume":
            entry = next(v for v in service.list(record["video_id"])["locales"] if v["locale"] == locale)
            await service.resume(entry["job_id"], require_codex=True)
        else:
            if not status["preflight_ready"]:
                raise _fail(409, "ERR_UNAVAILABLE")
            await service.submit(record["video_id"], locale, require_codex=True)
        return await _localization_status(production_id, locale)
    except EditionError as exc:
        if exc.status == 409:
            current = await _localization_status(production_id, locale)
            if current["next_action"] in {"wait", "review", "ready"}:
                return current
        raise _fail(409 if exc.status == 409 else 422, "ERR_UNAVAILABLE" if exc.status == 409 else "ERR_INVALID_INPUT") from None


# Preserve historical Python imports while keeping API paths and route names stable.
catalogo, crear, estado, instrucciones = list_catalog, create_job, get_job_status, get_job_instructions
buscar_piezas_atlas, detalle_pieza_atlas = search_atlas_components, get_atlas_component
investigacion, guion, medios, escenas = submit_research, submit_script, submit_media, submit_scenes
publicacion, reanudar, resultado, avance = submit_publication, retry_job, get_job_result, get_job_progress

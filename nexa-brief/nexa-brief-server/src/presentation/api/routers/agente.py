"""Rutas internas /agente: la unica puerta que usa la pasarela MCP.

Solo acepta lo habilitado en `src/core/agente/enabled.json`, nunca graba ni publica
(auto_record siempre falso) y no devuelve rutas, nombres de motores ni detalle de errores:
los fallos salen como codigos fijos y el detalle va al log.
"""
from __future__ import annotations

import hmac
import io
import os
import re
from pathlib import Path

import structlog
from fastapi import APIRouter, Body, Depends, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.core.agente import catalog, flow
from src.core.agente import designs as design_adapters
from src.presentation.api.routers.explainer import get_producer

logger = structlog.get_logger(__name__)

TOKEN_FILE = Path(os.environ.get("NEXA_AGENTE_TOKEN_FILE",
                                 str(Path.home() / ".config/nexabrief-render-mcp/agente.token")))
_token_cache: dict = {"mtime": None, "value": ""}


def _agente_token() -> str:
    try:
        mtime = TOKEN_FILE.stat().st_mtime
        if _token_cache["mtime"] != mtime:
            _token_cache.update(mtime=mtime, value=TOKEN_FILE.read_text(encoding="utf-8").strip())
        return _token_cache["value"]
    except OSError:
        return ""


def require_agente(x_nexa_agente: str | None = Header(default=None, alias="X-Nexa-Agente")) -> None:
    """Credencial propia de la pasarela MCP: un archivo aparte, rotable, valido solo para /agente."""
    expected = _agente_token()
    if not expected:
        raise HTTPException(status_code=503, detail={"codigo": "ERR_UNAVAILABLE"})
    if not x_nexa_agente or not hmac.compare_digest(x_nexa_agente, expected):
        raise HTTPException(status_code=403, detail={"codigo": "ERR_FORBIDDEN"})


router = APIRouter(prefix="/agente", tags=["agente"], dependencies=[Depends(require_agente)])

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_FRAME = re.compile(r"^frame-(\d+)-t([0-9.]+)\.png$")


def _fail(status: int, code: str, fields: list[dict] | None = None) -> HTTPException:
    detail: dict = {"codigo": code}
    if fields:
        detail["campos"] = fields
    return HTTPException(status_code=status, detail=detail)


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    categoria: str = Field(pattern=r"^[a-z][a-z0-9_]{1,40}$")
    diseno: str = Field(pattern=r"^[a-z][a-z0-9-]{1,40}$")
    tema: str = Field(min_length=5, max_length=200)
    detalles: str = Field("", max_length=2000)
    duracion_min: float | None = Field(None, ge=1, le=30)
    personaje: str | None = Field(None, pattern=r"^[a-z][a-z0-9-]{1,40}$")

    @field_validator("tema", "detalles")
    @classmethod
    def _clean(cls, value: str) -> str:
        if _CONTROL.search(value) or "<" in value or ">" in value:
            raise ValueError("caracteres no permitidos")
        return value.strip()


def _characters(design_id: str) -> list[dict]:
    module = design_adapters.optional(design_id)
    return module.characters() if module else []


@router.get("/catalogo")
async def catalogo() -> dict:
    result = []
    for category in catalog.load()["categorias"]:
        designs = []
        for design in category["disenos"]:
            item = {k: design[k] for k in ("id", "nombre", "descripcion", "requiere_personaje", "formato")}
            item["personajes"] = _characters(design["id"])
            module = design_adapters.optional(design["id"])
            if module:
                item["duracion"] = module.durations()
            designs.append(item)
        result.append({"id": category["id"], "nombre": category["nombre"], "disenos": designs})
    return {"categorias": result,
            "duraciones": {"prueba_corta_min": [2, 2], "normal_min": [5, 30]}}


def _own(production_id: str) -> dict:
    record = get_producer().get(production_id)
    if record is None or record.get("origin") != "agente":
        raise _fail(404, "ERR_NOT_FOUND")
    return record


def _stage_guard(record: dict, stage: str) -> None:
    if record.get("agente_stage") != stage or record.get("agente_wait") != "input":
        raise _fail(409, "ERR_WRONG_STAGE")


async def _run_stage(coro):
    try:
        return await coro
    except flow.StageError as exc:
        status = 409 if exc.code == "ERR_WRONG_STAGE" else 422
        raise _fail(status, exc.code, exc.fields) from None
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - nada interno sale al cliente
        logger.error("agente_etapa_fallo", error=repr(exc)[:400])
        raise _fail(503, "ERR_UNAVAILABLE") from None


@router.post("/jobs", status_code=202)
async def crear(body: JobRequest) -> dict:
    found = catalog.find(body.categoria, body.diseno)
    if found is None:
        raise _fail(404, "ERR_NOT_FOUND")
    _category, design = found
    fields: list[dict] = []
    character = body.personaje
    if design["requiere_personaje"]:
        known = {c["id"] for c in _characters(design["id"])}
        if character not in known:
            fields.append({"campo": "personaje", "problema": "obligatorio y debe ser uno del catalogo"})
    elif character:
        fields.append({"campo": "personaje", "problema": "este diseno no usa personaje"})
    module = design_adapters.optional(design["id"])
    if module is None:
        fields.append({"campo": "diseno", "problema": "este diseno aun no esta disponible en modo asistente"})
        minutes, short = body.duracion_min, False
    else:
        minutes, short, duration_fields = module.plan_request(body.duracion_min)
        fields += duration_fields
    if fields:
        raise _fail(422, "ERR_INVALID_INPUT", fields)
    producer = get_producer()

    async def go():
        await producer.recover_interrupted()
        return await flow.create(producer, category=body.categoria, design=body.diseno, topic=body.tema,
                                 description=body.detalles, minutes=minutes, short=short, character=character)
    try:
        record = await go()
    except ValueError as exc:
        logger.warning("agente_crear_rechazado", error=str(exc)[:300])
        raise _fail(429 if "cola" in str(exc) else 422, "ERR_QUOTA" if "cola" in str(exc) else "ERR_INVALID_INPUT") from exc
    except Exception as exc:  # noqa: BLE001
        logger.error("agente_crear_fallo", error=repr(exc)[:300])
        raise _fail(503, "ERR_UNAVAILABLE") from exc
    return {"job_id": record["production_id"], "estado": "needs_input", "etapa": "investigacion",
            "siguiente": "entregar_investigacion", **flow.brief(record, "investigacion")}


@router.get("/jobs/{production_id}")
async def estado(production_id: str) -> dict:
    record = await flow.recover_audio(get_producer(), _own(production_id))
    record = await flow.recover_media(get_producer(), record)
    record = await flow.recover_post(get_producer(), record)
    return {"job_id": production_id, **flow.public_status(record)}


@router.get("/jobs/{production_id}/instrucciones")
async def instrucciones(production_id: str) -> dict:
    record = await flow.recover_audio(get_producer(), _own(production_id))
    record = await flow.recover_media(get_producer(), record)
    record = await flow.recover_post(get_producer(), record)
    status = flow.public_status(record)
    if status["estado"] != "needs_input":
        raise _fail(409, "ERR_WRONG_STAGE")
    out = {"job_id": production_id, **flow.brief(record, root=flow.root_of(get_producer(), record))}
    if record["agente_stage"] == "escenas":
        out.update(flow.scene_context(get_producer(), record))
    if record["agente_stage"] == "medios":
        out["segmentos"] = [{"id": s["id"], "texto": s["text"][:100]} for s in
                            __import__("json").loads((flow.root_of(get_producer(), record) / "assets/script.json").read_text())["segments"]]
    return out


@router.post("/jobs/{production_id}/investigacion")
async def investigacion(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "investigacion")
    data = await _run_stage(flow.deliver_research(get_producer(), record, body.get("markdown", ""), body.get("fuentes", [])))
    return {"job_id": production_id, "estado": "needs_input", "siguiente": "entregar_guion", **flow.brief(get_producer().get(production_id), "guion"), **data}


@router.post("/jobs/{production_id}/guion")
async def guion(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "guion")
    data = await _run_stage(flow.deliver_script(get_producer(), record, body.get("segmentos", []), body.get("publicacion", {})))
    fresh = get_producer().get(production_id)
    if getattr(flow.adapter(fresh), "BACKGROUND_MEDIA", False) and fresh.get("agente_audio") == "running":
        return {"job_id": production_id, "estado": "processing", "siguiente": "consultar_trabajo",
                **flow.brief(fresh, "medios"), **data}
    return {"job_id": production_id, "estado": "needs_input", "siguiente": "entregar_medios",
            **flow.brief(fresh, "medios"), **data}


@router.post("/jobs/{production_id}/medios")
async def medios(production_id: str, body: dict = Body(...)) -> dict:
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


@router.post("/jobs/{production_id}/escenas")
async def escenas(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "escenas")
    data = await _run_stage(flow.deliver_scene(get_producer(), record, body))
    return {"job_id": production_id, **data}


@router.post("/jobs/{production_id}/publicacion")
async def publicacion(production_id: str, body: dict = Body(...)) -> dict:
    record = _own(production_id)
    _stage_guard(record, "publicacion")
    return await _run_stage(flow.deliver_publication(get_producer(), record, body))


@router.post("/jobs/{production_id}/reanudar", status_code=202)
async def reanudar(production_id: str) -> dict:
    record = await flow.recover_audio(get_producer(), _own(production_id))
    record = await flow.recover_media(get_producer(), record)
    record = await flow.recover_post(get_producer(), record)
    data = await _run_stage(flow.retry(get_producer(), record))
    return {"job_id": production_id, "estado": "processing", **data}


@router.get("/jobs/{production_id}/resultado")
async def resultado(production_id: str) -> dict:
    record = _own(production_id)
    if record.get("agente_stage") != "listo":
        raise _fail(409, "ERR_WRONG_STAGE")
    return {"job_id": production_id, "estado": "completed", "video_id": record["video_id"],
            "titulo": record["topic"], "ubicacion": "Biblioteca", "grabado": False}


@router.get("/jobs/{production_id}/avance")
async def avance(production_id: str) -> dict:
    record = _own(production_id)
    return {"job_id": production_id, "escenas": flow.adapter(record).progress(flow.root_of(get_producer(), record))}

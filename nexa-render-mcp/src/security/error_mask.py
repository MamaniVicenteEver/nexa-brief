"""Return generic English error messages and keep exception details in private logs."""
from __future__ import annotations

import functools
import json
import logging
import re
import secrets

from mcp.server.fastmcp.exceptions import ToolError

log = logging.getLogger("nexa_render_mcp")

CODES = {
    "ERR_INVALID_INPUT": "Some input is invalid.",
    "ERR_NOT_FOUND": "The requested item was not found.",
    "ERR_CONFLICT": "The request conflicts with the current state.",
    "ERR_WRONG_STAGE": "This job is not at that stage yet.",
    "ERR_QUOTA": "The request limit has been reached.",
    "ERR_RATE_LIMIT": "Too many requests in a short time. Wait 60 seconds before retrying.",
    "ERR_FORBIDDEN": "You do not have permission to do this.",
    "ERR_RENDER_FAILED": "The request could not be processed.",
    "ERR_NEEDS_REVIEW": "This job needs manual review.",
    "ERR_UNAVAILABLE": "The service is temporarily unavailable.",
}


class ApiError(Exception):
    def __init__(self, code: str, fields: list[dict] | None = None):
        super().__init__(code)
        self.code = code if code in CODES else "ERR_UNAVAILABLE"
        self.fields = fields or []


def to_tool_error(code: str, fields: list[dict] | None = None) -> ToolError:
    body = {"codigo": code, "mensaje": CODES[code], "correlation_id": f"c_{secrets.token_hex(3)}"}
    if fields:
        body["campos"] = fields
    return ToolError(json.dumps(body, ensure_ascii=False))


_ERROR_KEY_NAMES = {
    "codigo": "code",
    "mensaje": "message",
    "campos": "fields",
    "campo": "field",
    "problema": "issue",
    "motivo": "reason",
}
_ERROR_FIELD_NAMES = {
    "categoria_id": "category_id",
    "diseno_id": "design_id",
    "personaje_id": "character_id",
    "categoria": "category",
    "diseno": "design",
    "personaje": "character",
    "tema": "topic",
    "detalles": "details",
    "duracion_min": "duration_minutes",
    "estilo": "style_id",
    "voz": "voice_id",
    "fuentes": "sources",
    "segmentos": "segments",
    "publicacion": "publication",
    "imagenes": "images",
    "clips": "clips",
    "escenas": "scenes",
    "titulo": "title",
    "texto": "text",
    "fecha": "date",
    "actuacion": "act",
    "tono": "tone",
    "intensidad": "intensity",
    "pregunta_en_pantalla": "on_screen_question",
    "nota_de_entrega": "delivery_note",
    "capitulo": "chapter",
    "hechos": "fact_ids",
    "intencion_visual": "visual_intent",
    "afirmaciones": "claim_ids",
    "bucle": "loop",
    "muestra": "subject",
    "licencia": "license",
    "credito": "credit",
}


def v2_error_field_path(value: str) -> str:
    """Translate known Spanish field names throughout an indexed field path."""
    if not isinstance(value, str):
        return value
    return re.sub(
        r"[A-Za-z_][A-Za-z0-9_]*",
        lambda match: _ERROR_FIELD_NAMES.get(match.group(0), match.group(0)),
        value,
    )


def _v2_error_fields(fields: list[dict]) -> list[dict]:
    translated = []
    for item in fields:
        if not isinstance(item, dict):
            translated.append(item)
            continue
        entry = {}
        for key, value in item.items():
            target = _ERROR_KEY_NAMES.get(key, key)
            if key == "campo" and isinstance(value, str):
                value = v2_error_field_path(value)
            entry[target] = value
        translated.append(entry)
    return translated


def to_v2_tool_error(code: str, fields: list[dict] | None = None) -> ToolError:
    """Encode the same safe error in the v2 English envelope."""
    body = {"code": code, "message": CODES[code], "correlation_id": f"c_{secrets.token_hex(3)}"}
    if fields:
        body["fields"] = _v2_error_fields(fields)
    return ToolError(json.dumps(body, ensure_ascii=False))


def masked(fn):
    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except ToolError:
            raise
        except ApiError as exc:
            raise to_tool_error(exc.code, exc.fields) from None
        except Exception as exc:  # noqa: BLE001
            err = to_tool_error("ERR_UNAVAILABLE")
            log.error("tool_failed tool=%s id=%s error=%r", fn.__name__, json.loads(str(err))["correlation_id"], exc)
            raise err from None
    return wrapper


def masked_v2(fn):
    """Mask exceptions using the English v2 error envelope."""
    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except ToolError:
            raise
        except ApiError as exc:
            raise to_v2_tool_error(exc.code, exc.fields) from None
        except Exception as exc:  # noqa: BLE001
            err = to_v2_tool_error("ERR_UNAVAILABLE")
            log.error("tool_failed tool=%s id=%s error=%r", fn.__name__, json.loads(str(err))["correlation_id"], exc)
            raise err from None
    return wrapper

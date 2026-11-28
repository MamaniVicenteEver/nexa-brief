"""Errores genericos: al cliente solo llega un codigo fijo; el detalle va al log privado."""
from __future__ import annotations

import functools
import json
import logging
import secrets

from mcp.server.fastmcp.exceptions import ToolError

log = logging.getLogger("nexabrief_render_mcp")

CODES = {
    "ERR_INVALID_INPUT": "Algun dato no es valido.",
    "ERR_NOT_FOUND": "No se encontro lo solicitado.",
    "ERR_WRONG_STAGE": "Ese trabajo todavia no esta en esa etapa.",
    "ERR_QUOTA": "Se alcanzo el limite de pedidos.",
    "ERR_RATE_LIMIT": "Demasiadas solicitudes seguidas.",
    "ERR_FORBIDDEN": "No tienes permiso para esto.",
    "ERR_RENDER_FAILED": "No se pudo procesar la solicitud.",
    "ERR_NEEDS_REVIEW": "El trabajo necesita revision manual.",
    "ERR_UNAVAILABLE": "El servicio no esta disponible por ahora.",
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

"""Owner-scoped access to the Atlas en Movimiento component catalog routes."""
from __future__ import annotations

import re
from urllib.parse import quote

from ..context import RequestContext
from ..security.error_mask import ApiError
from ..security.validators import alias_ok

_PRODUCTION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_COMPONENT_TYPE = re.compile(r"^[a-z][a-z0-9_.-]{1,79}$")


def _job_route(ctx: RequestContext, job_id: str) -> str:
    owner = ctx.user("video:read")
    if not alias_ok("job", job_id):
        raise ApiError("ERR_INVALID_INPUT", [{"campo": "job_id", "problema": "invalid format"}])
    row = ctx.store.job(job_id, owner)
    if row is None:
        raise ApiError("ERR_NOT_FOUND")
    production_id = row.get("production_id")
    if not isinstance(production_id, str) or not _PRODUCTION_ID.fullmatch(production_id):
        raise ApiError("ERR_NOT_FOUND")
    return f"/jobs/{quote(production_id, safe='')}/catalogo-piezas"


async def search_components(
    ctx: RequestContext,
    job_id: str,
    *,
    query: str | None,
    family: str | None,
    offset: int,
    limit: int,
) -> dict:
    path = _job_route(ctx, job_id)
    return await ctx.backend.json("GET", path, params={
        "query": query,
        "familia": family,
        "offset": offset,
        "limit": limit,
    })


async def component_detail(ctx: RequestContext, job_id: str, component_type: str) -> dict:
    path = _job_route(ctx, job_id)
    if not isinstance(component_type, str) or not _COMPONENT_TYPE.fullmatch(component_type):
        raise ApiError("ERR_INVALID_INPUT", [{"campo": "tipo", "problema": "use a canonical component type"}])
    return await ctx.backend.json("GET", f"{path}/{quote(component_type, safe='')}")

"""Permission-scoped access to the backend's read-only visual identity API."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.auth.middleware.auth_context import get_access_token
from pydantic import Field

from ..context import RequestContext
from ..gateway.backend_client import VISUAL_CATEGORY_PATH
from ..security.error_mask import ApiError, masked_v2
from ..security.leak_scan import leaks

_READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_ID = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$"
IdentityId = Annotated[str, Field(pattern=_ID)]
IdentityIds = Annotated[list[IdentityId], Field(min_length=1, max_length=128)]
_PRIVATE_FIELDS = {"ficha_fuente", "fuente", "referencia", "src", "path", "archivo", "instrucciones"}


def _visible_template(row: dict, scopes: set[str]) -> bool:
    kind = row.get("plantilla", row).get("tipo")
    if kind == "image_post":
        return "image:read" in scopes
    return kind in {"video", "nodemotion"} and "video:read" in scopes


def _limit_to_scopes(data: dict, scopes: set[str], requested: list[str]) -> dict:
    if "plantilla" in data:
        if not _visible_template(data, scopes):
            raise ApiError("ERR_NOT_FOUND")
        return data
    groups = data.get("categorias", [data])
    visible = [{**group, "plantillas": [row for row in group["plantillas"] if _visible_template(row, scopes)]}
               for group in groups]
    matched = {row.get("plantilla", row)["id"] for group in visible for row in group["plantillas"]}
    if set(requested) - matched:
        raise ApiError("ERR_NOT_FOUND")
    if "categorias" in data:
        return {**data, "categorias": [clean for original, clean in zip(groups, visible)
                                      if clean["plantillas"] or not original["plantillas"]]}
    if data["plantillas"] and not visible[0]["plantillas"]:
        raise ApiError("ERR_NOT_FOUND")
    return visible[0]


def _public(value: Any, components: bool) -> Any:
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in _PRIVATE_FIELDS or leaks(key) or (not components and key.startswith("componentes")):
                continue
            if key == "fuentes" and isinstance(item, list):
                item = [source for source in item if isinstance(source, str) and "/" not in source and "\\" not in source]
            cleaned = _public(item, components)
            if cleaned is not None or item is None:
                result[key] = cleaned
        return result
    if isinstance(value, list):
        return [item for child in value if (item := _public(child, components)) is not None]
    if isinstance(value, str) and leaks(value):
        return None
    return value


def register(mcp, ctx: RequestContext) -> None:
    @mcp.tool(name="v2_get_visual_identity", annotations=_READ)
    @masked_v2
    async def get_visual_identity(
        category_id: IdentityId | None = None,
        template_id: IdentityId | None = None,
        category_ids: IdentityIds | None = None,
        template_ids: IdentityIds | None = None,
        include_components: bool = False,
        detail: bool | None = None,
        style_id: IdentityId | None = None,
        format: Annotated[str, Field(pattern=r"^[1-9][0-9]?[:x][1-9][0-9]?$")] | None = None,
        demo_id: IdentityId | None = None,
        piece: IdentityId | None = None,
        platform: IdentityId | None = None,
        variant: IdentityId | None = None,
    ) -> dict:
        """Read Nexa visual identity. Call without filters to discover category and template IDs.

        Use the public IDs from this tool (e.g. node_atlas, atlas-en-movimiento), not video creation aliases.
        Request one category, one template, or ID lists. Template selections include full visual profiles.
        For visual identity requests, select the categories or templates the user names. Category
        selections include each template's descriptions, colors and typography by default. Use
        detail=false for a compact category listing, or detail=true to expand the entire catalog.
        Use style_id for a visual preset or piece for a specific recipe.
        Pass include_components=true only when you need the component catalogue for the chosen style and format.
        """
        token = get_access_token()
        scopes = set(token.scopes) if token else set()
        readable = next((scope for scope in ("video:read", "image:read") if scope in scopes), None)
        if readable is None:
            raise ApiError("ERR_FORBIDDEN")
        ctx.user(readable)
        if (category_id and category_ids) or (template_id and template_ids) or (not piece and (platform or variant)):
            raise ApiError("ERR_INVALID_INPUT")

        params = {key: value for key, value in {
            "diseno": style_id, "formato": format, "demo": demo_id,
            "pieza": piece, "plataforma": platform, "variante": variant,
        }.items() if value is not None}
        if include_components:
            params["componentes"] = True
        path = VISUAL_CATEGORY_PATH + "/"
        requested = template_ids or ([template_id] if template_id else [])
        if category_id and template_id:
            path += f"{category_id}/{template_id}"
        else:
            if detail is True or (detail is None and (category_id or category_ids) and not requested):
                params["detalle"] = True
            if category_id:
                path += category_id
            elif category_ids:
                params["categorias"] = category_ids
            if requested:
                params["plantillas"] = requested
        data = await ctx.backend.json("GET", path, params=params or None)
        if not isinstance(data, dict) or data.get("schema") != "nexa.visual-identity/1":
            raise ApiError("ERR_UNAVAILABLE")
        return _public(_limit_to_scopes(data, scopes, requested), include_components)

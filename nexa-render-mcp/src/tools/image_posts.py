"""Catálogo MCP de diseños para publicaciones de imagen."""
from __future__ import annotations

import hashlib
import json
import time
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import Image
from mcp.server.auth.middleware.auth_context import get_access_token
from pydantic import Field

from ..context import RequestContext
from ..security.error_mask import ApiError, masked_v2
from ..security.validators import text_ok

_READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_WRITE = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}


def _job(ctx: RequestContext, job_id: str, owner: str) -> dict:
    row = ctx.store.image_job(job_id, owner)
    if not row:
        raise ApiError("ERR_NOT_FOUND")
    return row


def _public_status(ctx: RequestContext, job_id: str, data: dict) -> dict:
    state = data.get("state")
    if not isinstance(state, str):
        raise ApiError("ERR_UNAVAILABLE")
    ctx.store.set_image_state(job_id, state)
    result = {key: data[key] for key in ("topic", "format", "post_type", "state", "stage", "revision",
                                        "completed_stages", "next_tool", "failure") if key in data}
    result["job_id"] = job_id
    if data.get("assets"):
        result["assets"] = [
            {"asset_id": ctx.store.alias_for("image_asset", f"{job_id}/{asset['asset_id']}", "iasset"),
             "width": asset["width"], "height": asset["height"], "sha256": asset["sha256"]}
            for asset in data["assets"]
        ]
        result["next_tool"] = "v2_get_image_post_asset"
    elif state in {"rendering", "draft"}:
        result["next_tool"] = "v2_get_image_post_status" if state == "rendering" else "v2_render_image_post"
    elif state == "failed" and "next_tool" not in result:
        result["next_tool"] = "v2_render_image_post"
    return result


async def _refresh_images(ctx: RequestContext, owner: str) -> int:
    active = 0
    for job_id, internal_id in ctx.store.active_image_jobs(owner):
        try:
            result = await ctx.backend.json("GET", f"/images/jobs/{internal_id}")
            state = result["state"]
            ctx.store.set_image_state(job_id, state)
            if state in {"needs_input", "ready_to_render", "draft", "rendering"}:
                active += 1
        except (ApiError, KeyError, TypeError):
            active += 1
    return active


async def _create(ctx: RequestContext, owner: str, body: dict) -> tuple[str, dict]:
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False,
                                       separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    async with ctx.store.admission(owner):
        capabilities = await ctx.backend.json("GET", "/images/capabilities")
        if not isinstance(capabilities, dict) or capabilities.get("idempotent_creation") != 1:
            raise ApiError("ERR_UNAVAILABLE")
        pending = ctx.store.image_pending_creation(owner, digest)
        if pending is None:
            limit = getattr(ctx.settings, "daily_image_limit", 0)
            since = time.time() - 86400
            if limit and (ctx.store.images_created_since(owner, since)
                          + ctx.store.image_pending_count(owner, since) >= limit):
                raise ApiError("ERR_QUOTA")
            concurrent = ctx.settings.concurrent_job_limit
            if concurrent:
                active = await ctx.refresh_active_jobs(owner) + await _refresh_images(ctx, owner)
                pending_count = ctx.store.pending_count(owner) + ctx.store.image_pending_count(owner)
                if active + pending_count >= concurrent:
                    raise ApiError("ERR_QUOTA")
        key, attempt = ctx.store.begin_image_creation(owner, digest)
        try:
            data = await ctx.backend.json("POST", "/images/jobs", body, idempotency_key=key)
        except ApiError as exc:
            if attempt == 1 and exc.code in {"ERR_INVALID_INPUT", "ERR_NOT_FOUND", "ERR_FORBIDDEN", "ERR_QUOTA"}:
                try:
                    result = await ctx.backend.json("POST", "/images/creation-status", {"request_key": key})
                    if result.get("state") == "not_found":
                        ctx.store.cancel_image_creation(owner, digest)
                except ApiError:
                    pass
            raise
        job_id = ctx.store.finish_image_creation(owner, digest, data["job_id"], data["state"])
        return job_id, data


def register(mcp, ctx: RequestContext) -> None:
    @mcp.tool(name="v2_get_catalog", annotations=_READ)
    @masked_v2
    async def unified_catalog(
        content_type: Literal["all", "video", "image_post"] = "all",
        category_id: Annotated[str | None, Field(pattern=r"^(cat|icat)_[0-9a-f]{6}$")] = None,
    ) -> dict:
        """List authorized video and image categories, designs, languages and styles."""
        token = get_access_token()
        if token is None:
            raise ApiError("ERR_FORBIDDEN")
        scopes = set(token.scopes)
        available = {kind for kind, scope in (("video", "video:read"), ("image_post", "image:read")) if scope in scopes}
        requested = available if content_type == "all" else {content_type}
        if not requested or not requested.issubset(available):
            raise ApiError("ERR_FORBIDDEN")
        ctx.user("video:read" if "video" in requested else "image:read")
        selected = "all" if len(requested) == 2 else next(iter(requested))
        data = await ctx.backend.json("GET", "/catalog-unified", params={"content_type": selected})
        from .v2 import _duration_info

        result = []
        for kind in ("video", "image_post"):
            if kind not in requested:
                continue
            categories = []
            rows = data[kind]["categorias" if kind == "video" else "categories"]
            for category in rows:
                real = category["id"]
                cat_alias = ctx.store.alias_for("category" if kind == "video" else "image_category", real,
                                                "cat" if kind == "video" else "icat")
                if category_id and category_id != cat_alias:
                    continue
                designs = []
                for row in category["disenos" if kind == "video" else "designs"]:
                    design_alias = ctx.store.alias_for("design" if kind == "video" else "image_design", real + "/" + row["id"],
                                                       "tpl" if kind == "video" else "ides")
                    if kind == "video":
                        default = row.get("estilo_predeterminado")
                        styles = [{"id": s["id"], "name": s.get("nombre", s["id"]),
                                   "description": s.get("descripcion", ""), "default": s["id"] == default}
                                  for s in row.get("estilos", [])]
                        item = {"design_id": design_alias, "name": row["nombre"],
                                "description": row["descripcion"], "format": row["formato"],
                                "languages": row["languages"], "styles": styles, "default_style_id": default,
                                "duration": _duration_info(row.get("duracion")),
                                "requires_character": row["requiere_personaje"],
                                "characters": [{"character_id": ctx.store.alias_for("character", row["id"] + "/" + p["id"], "per"),
                                                "name": p["nombre"], "theme": p["tema"]} for p in row.get("personajes", [])],
                                "voices": [{"id": v["id"], "name": v.get("nombre", v["id"])} for v in row.get("voces", [])],
                                "default_voice_id": row.get("voz_predeterminada")}
                    else:
                        styles = row.get("carousel_visual_styles", [])
                        item = {"design_id": design_alias, "name": row["name"], "state": row["state"],
                                "formats": row["formats"], "post_types": row.get("post_types", ["image"]),
                                "languages": {"status": "not_declared", "original": None, "editions": []},
                                "carousel_styles": styles}
                    if kind == "video":
                        if "motion" in row:
                            item.update(row["motion"])
                        item["styles"] = sorted(styles, key=lambda s: (not s["default"], s["name"].casefold()))
                    else:
                        item["carousel_styles"] = sorted(styles, key=lambda s: (not s["default"], s["name"].casefold()))
                    designs.append(item)
                categories.append({"category_id": cat_alias, "name": category["nombre" if kind == "video" else "name"],
                                   "designs": sorted(designs, key=lambda row: row["name"].casefold())})
            result.append({"type": kind, "create_tool": "v2_create_video" if kind == "video" else "v2_create_image_post",
                           "categories": sorted(categories, key=lambda row: row["name"].casefold())})
        if category_id and not any(part["categories"] for part in result):
            raise ApiError("ERR_NOT_FOUND")
        missing = [{"type": kind, "required_scope": scope} for kind, scope in
                   (("video", "video:read"), ("image_post", "image:read"))
                   if kind not in available]
        return {"content_types": result, "unavailable_content_types": missing}

    @mcp.tool(name="v2_list_content_types", annotations=_READ)
    @masked_v2
    async def list_content_types() -> dict:
        """Find the video and image-post workflows available to this client."""
        token = get_access_token()
        if token is None:
            raise ApiError("ERR_FORBIDDEN")
        scopes = set(token.scopes)
        definitions = [
            ("video", "video:read", "video:create", "v2_list_categories", "v2_list_designs", "v2_create_video"),
            ("image_post", "image:read", "image:create", "v2_list_image_categories", "v2_list_image_designs", "v2_create_image_post"),
        ]
        available = [item for item in definitions if item[1] in scopes]
        if not available:
            raise ApiError("ERR_FORBIDDEN")
        ctx.user(available[0][1])
        return {
            "content_types": [
                {"type": kind, "categories_tool": categories, "designs_tool": designs,
                 "create_tool": create if create_scope in scopes else None,
                 "can_create": create_scope in scopes}
                for kind, _, create_scope, categories, designs, create in available
            ],
            "unavailable_content_types": [
                {"type": kind, "required_scope": read_scope}
                for kind, read_scope, *_ in definitions if read_scope not in scopes
            ],
        }

    @mcp.tool(name="v2_list_image_categories", annotations=_READ)
    @masked_v2
    async def list_image_categories() -> dict:
        """List categories with available image-post designs."""
        ctx.user("image:read")
        catalog = await ctx.backend.json("GET", "/images/catalog")
        return {
            "categories": [
                {"category_id": ctx.store.alias_for("image_category", row["id"], "icat"),
                 "name": row["name"]}
                for row in catalog["categories"]
            ],
            "next_tool": "v2_list_image_designs",
        }

    @mcp.tool(name="v2_list_image_designs", annotations=_READ)
    @masked_v2
    async def list_image_designs(
        category_id: Annotated[str, Field(pattern=r"^icat_[0-9a-f]{6}$")],
    ) -> dict:
        """List image-post designs and supported formats in a category."""
        ctx.user("image:read")
        real = ctx.store.real_for("image_category", category_id)
        if real is None:
            raise ApiError("ERR_NOT_FOUND")
        catalog = await ctx.backend.json("GET", "/images/catalog")
        category = next((row for row in catalog["categories"] if row["id"] == real), None)
        if category is None:
            raise ApiError("ERR_NOT_FOUND")
        return {"designs": [
            {"design_id": ctx.store.alias_for("image_design", real + "/" + row["id"], "ides"),
             "name": row["name"], "formats": row["formats"], "state": row["state"],
             "post_types": row.get("post_types", ["image"]),
             "carousel_visual_styles": row.get("carousel_visual_styles", [])}
            for row in category["designs"]
        ], "next_tool": "v2_create_image_post"}

    @mcp.tool(name="v2_create_image_post", annotations=_WRITE)
    @masked_v2
    async def create_image_post(
        category_id: Annotated[str, Field(pattern=r"^icat_[0-9a-f]{6}$")],
        design_id: Annotated[str, Field(pattern=r"^ides_[0-9a-f]{6}$")],
        topic: Annotated[str, Field(min_length=5, max_length=200)],
        format: Literal["4:5", "3:5", "9:16"] = "4:5",
        post_type: Literal["image", "carousel"] = "image",
    ) -> dict:
        """Start one image or five-slide carousel. Separate stories require separate jobs."""
        owner = ctx.user("image:create")
        if not text_ok(topic):
            raise ApiError("ERR_INVALID_INPUT")
        category = ctx.store.real_for("image_category", category_id)
        design = ctx.store.real_for("image_design", design_id)
        if not category or not design or not design.startswith(category + "/"):
            raise ApiError("ERR_NOT_FOUND")
        body = {"category_id": category, "design_id": design.split("/", 1)[1],
                "topic": topic, "format": format}
        if post_type == "carousel":
            body["post_type"] = post_type
        job_id, data = await _create(ctx, owner, body)
        result = _public_status(ctx, job_id, data)
        result["next_tool"] = "v2_get_image_post_instructions"
        return result

    @mcp.tool(name="v2_get_image_post_instructions", annotations=_READ)
    @masked_v2
    async def image_post_instructions(
        job_id: Annotated[str, Field(pattern=r"^ipost_[0-9a-f]{10}$")],
    ) -> dict:
        """Get the current stage's prompt, JSON schema and completed context."""
        owner = ctx.user("image:read")
        row = _job(ctx, job_id, owner)
        data = await ctx.backend.json("GET", f"/images/jobs/{row['internal_id']}/instructions")
        return {"job_id": job_id, **{key: data[key] for key in
                ("topic", "format", "post_type", "stage", "design_guide", "instructions", "schema", "context") if key in data},
                "next_tool": "v2_submit_image_post_stage"}

    @mcp.tool(name="v2_submit_image_post_stage", annotations=_WRITE)
    @masked_v2
    async def submit_image_post_stage(
        job_id: Annotated[str, Field(pattern=r"^ipost_[0-9a-f]{10}$")],
        stage: Literal["research", "copy", "media", "slides", "publication"],
        payload: dict[str, Any],
    ) -> dict:
        """Submit one stage following its JSON schema. Replaying the same payload is safe."""
        owner = ctx.user("image:create")
        if len(json.dumps(payload, ensure_ascii=False, allow_nan=False)) > 100_000:
            raise ApiError("ERR_INVALID_INPUT")
        row = _job(ctx, job_id, owner)
        data = await ctx.backend.json("POST", f"/images/jobs/{row['internal_id']}/stages/{stage}", payload)
        result = _public_status(ctx, job_id, data)
        if result["state"] == "needs_input":
            next_stage = await ctx.backend.json("GET", f"/images/jobs/{row['internal_id']}/instructions")
            result["next_instructions"] = {key: next_stage[key] for key in
                                           ("stage", "design_guide", "instructions", "schema", "context") if key in next_stage}
            result["next_tool"] = "v2_submit_image_post_stage"
        return result

    @mcp.tool(name="v2_render_image_post", annotations=_WRITE)
    @masked_v2
    async def render_image_post(
        job_id: Annotated[str, Field(pattern=r"^ipost_[0-9a-f]{10}$")],
    ) -> dict:
        """Render the prepared image or carousel and leave it for human review."""
        owner = ctx.user("image:create")
        row = _job(ctx, job_id, owner)
        data = await ctx.backend.json("POST", f"/images/jobs/{row['internal_id']}/render", {})
        return _public_status(ctx, job_id, data)

    @mcp.tool(name="v2_get_image_post_status", annotations=_READ)
    @masked_v2
    async def image_post_status(
        job_id: Annotated[str, Field(pattern=r"^ipost_[0-9a-f]{10}$")],
    ) -> dict:
        """Check the state of an owned image job and list its rendered assets."""
        owner = ctx.user("image:read")
        row = _job(ctx, job_id, owner)
        data = await ctx.backend.json("GET", f"/images/jobs/{row['internal_id']}")
        return _public_status(ctx, job_id, data)

    @mcp.tool(name="v2_get_image_post_asset", annotations=_READ)
    @masked_v2
    async def image_post_asset(
        job_id: Annotated[str, Field(pattern=r"^ipost_[0-9a-f]{10}$")],
        asset_id: Annotated[str, Field(pattern=r"^iasset_[0-9a-f]{6}$")],
    ) -> Image:
        """View the rendered JPEG belonging to an owned image job."""
        owner = ctx.user("image:read")
        row = _job(ctx, job_id, owner)
        asset = ctx.store.real_for("image_asset", asset_id)
        if not asset or not asset.startswith(job_id + "/"):
            raise ApiError("ERR_NOT_FOUND")
        internal_id = asset.split("/", 1)[1]
        response = await ctx.backend.request("GET", f"/images/jobs/{row['internal_id']}/assets/{internal_id}")
        if response.headers.get("content-type", "").split(";")[0] != "image/jpeg" or not response.content.startswith(b"\xff\xd8"):
            raise ApiError("ERR_UNAVAILABLE")
        return Image(data=response.content, format="jpeg")

    @mcp.tool(name="v2_get_image_design_instructions", annotations=_READ)
    @masked_v2
    async def image_design_instructions(
        design_id: Annotated[str, Field(pattern=r"^ides_[0-9a-f]{6}$")],
        stage: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")],
    ) -> dict:
        """Read the image design's instructions for a production stage."""
        ctx.user("image:read")
        resolved = ctx.store.real_for("image_design", design_id)
        if resolved is None or "/" not in resolved:
            raise ApiError("ERR_NOT_FOUND")
        category_id, internal_id = resolved.split("/", 1)
        catalog = await ctx.backend.json("GET", "/images/catalog")
        category = next((row for row in catalog["categories"] if row["id"] == category_id), None)
        if category is None or not any(row["id"] == internal_id for row in category["designs"]):
            raise ApiError("ERR_NOT_FOUND")
        result = await ctx.backend.json("GET", f"/images/designs/{internal_id}/stages/{stage}")
        return {"design_id": design_id, **result}

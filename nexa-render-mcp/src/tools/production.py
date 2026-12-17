"""Video production workflow tools with legacy Spanish MCP names and payload keys."""
from __future__ import annotations

import json
import logging
from typing import Annotated, Literal

from pydantic import Field

from ..context import RequestContext
from ..schemas.stages import Clip, FinalPublication, MediaImage, ScriptPublication, Segment, Source
from ..security.error_mask import ApiError, masked
from ..security.leak_scan import leaks
from ..security.validators import alias_ok, text_ok
from .admission import create_owned_job
from .atlas_catalog import component_detail, search_components
from .legacy import legacy_arguments

_READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_WRITE = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}

log = logging.getLogger("nexa_render_mcp")
_PRIVATE_ID_FIELDS = {"video_id", "production_id", "_design_key"}


def register(mcp, ctx: RequestContext) -> None:
    def load_job(job_id: str, owner: str) -> dict:
        if not alias_ok("job", job_id):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "job_id", "problema": "invalid format"}])
        row = ctx.store.job(job_id, owner)
        if row is None:
            raise ApiError("ERR_NOT_FOUND")
        return row

    def format_job_response(job_id: str, data: dict) -> dict:
        """Return the public job alias and remove backend-only identifiers."""
        response = {key: value for key, value in data.items() if key not in _PRIVATE_ID_FIELDS}
        response["job_id"] = job_id
        found = leaks(json.dumps(response, ensure_ascii=False))
        if found:
            log.warning("response may contain a leak job=%s patterns=%s", job_id, found)
        return response

    async def call_job_stage(
        job_id: str,
        path: str,
        body: dict | None = None,
        *,
        scope: str = "video:create",
        method: str = "POST",
        params: dict | None = None,
    ) -> dict:
        owner = ctx.user(scope)
        row = load_job(job_id, owner)
        suffix = f"/{path}" if path else ""
        if params is None:
            data = await ctx.backend.json(method, f"/jobs/{row['production_id']}{suffix}", body)
        else:
            data = await ctx.backend.json(method, f"/jobs/{row['production_id']}{suffix}", body, params=params)
        if "estado" in data:
            ctx.store.set_state(job_id, data["estado"])
        return format_job_response(job_id, data)

    @mcp.tool(name="crear_video", annotations=_WRITE)
    @masked
    @legacy_arguments({"categoria_id": "category_id", "diseno_id": "design_id", "tema": "topic",
                       "detalles": "details", "duracion_min": "duration_minutes",
                       "personaje_id": "character_id", "estilo": "style_id", "voz": "voice_id"})
    async def create_video(
        category_id: Annotated[str, Field(description="From listar_categorias.", pattern=r"^cat_[0-9a-f]{6}$")],
        design_id: Annotated[str, Field(description="From listar_disenos.", pattern=r"^tpl_[0-9a-f]{6}$")],
        topic: Annotated[str, Field(description="What the video is about.", min_length=5, max_length=200)],
        details: Annotated[str, Field(description="Optional extra directions.", max_length=2000)] = "",
        duration_minutes: Annotated[float | None, Field(description="Only if the design allows it (see listar_disenos); omit otherwise.", ge=2, le=30)] = None,
        character_id: Annotated[str | None, Field(description="From listar_disenos, when the design requires one.", pattern=r"^per_[0-9a-f]{6}$")] = None,
        style_id: Annotated[str | None, Field(description="Optional style ID listed for this design.", pattern=r"^[a-z][a-z0-9-]{0,63}$")] = None,
        voice_id: Annotated[str | None, Field(description="Optional voice ID listed for this design.", pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")] = None,
    ) -> dict:
        """Start a video. You handle the creative stages; the response gives the first research instructions. It does not record or publish."""
        owner = ctx.user("video:create")
        if not (text_ok(topic) and text_ok(details)):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "tema", "problema": "contains unsupported characters"}])
        category = ctx.store.real_for("category", category_id)
        design_full = ctx.store.real_for("design", design_id)
        if not category or not design_full or not design_full.startswith(category + "/"):
            raise ApiError("ERR_NOT_FOUND")
        design = design_full.split("/", 1)[1]
        character = None
        if character_id:
            real_character = ctx.store.real_for("character", character_id)
            if not real_character or not real_character.startswith(design + "/"):
                raise ApiError("ERR_NOT_FOUND")
            character = real_character.split("/", 1)[1]
        body = {"categoria": category, "diseno": design, "tema": topic, "detalles": details}
        if duration_minutes is not None:
            body["duracion_min"] = duration_minutes
        if character:
            body["personaje"] = character
        if style_id is not None:
            body["estilo"] = style_id
        if voice_id is not None:
            body["voz"] = voice_id
        job_id, data = await create_owned_job(ctx, owner, body)
        return format_job_response(job_id, data)

    @mcp.tool(name="ver_instrucciones", annotations=_READ)
    @masked
    async def get_instructions(
        job_id: Annotated[str, Field(description="From crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Get the instructions and limits for the current stage."""
        return await call_job_stage(job_id, "instrucciones", scope="video:read", method="GET")

    @mcp.tool(name="entregar_direccion", annotations=_WRITE)
    @masked
    async def submit_direction(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        direction: Annotated[dict, Field(description="Before research compare angles and choose one audience, promise and demonstration per the stage instructions.")],
    ) -> dict:
        """Submit the editorial direction only when requested, before searching for sources."""
        return await call_job_stage(job_id, "direccion", direction)

    @mcp.tool(name="entregar_investigacion", annotations=_WRITE)
    @masked
    @legacy_arguments({"fuentes": "sources"})
    async def submit_research(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        markdown: Annotated[str, Field(description="Research document in Markdown.", min_length=600, max_length=30000)],
        sources: Annotated[list[Source], Field(min_length=3, max_length=40)],
    ) -> dict:
        """Stage 1: submit the research and its sources. The response includes script instructions."""
        return await call_job_stage(job_id, "investigacion", {
            "markdown": markdown,
            "fuentes": [source.model_dump(by_alias=True) for source in sources],
        })

    @mcp.tool(name="entregar_guion", annotations=_WRITE)
    @masked
    @legacy_arguments({"segmentos": "segments", "publicacion": "publication"})
    async def submit_script(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        segments: Annotated[list[Segment], Field(min_length=3, max_length=150)],
        publication: Annotated[ScriptPublication | None, Field(description="Only for designs that publish with the script. The news design supplies this in its publication stage.")] = None,
    ) -> dict:
        """Stage 2: submit the spoken script and publication text. The server reports field errors for correction and generates voice audio when accepted."""
        return await call_job_stage(job_id, "guion", {
            "segmentos": [segment.model_dump(exclude_none=True, by_alias=True) for segment in segments],
            "publicacion": publication.model_dump(by_alias=True) if publication else {},
        })

    @mcp.tool(name="entregar_medios", annotations=_WRITE)
    @masked
    @legacy_arguments({"imagenes": "images"})
    async def submit_media(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        images: Annotated[list[MediaImage] | None, Field(max_length=12)] = None,
        clips: Annotated[list[Clip] | None, Field(max_length=12)] = None,
    ) -> dict:
        """Submit images or clips with a direct URL, license, and credit. Some designs prepare media in the background; check the job before continuing. Multiple submissions are supported."""
        if not images and not clips:
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "medios", "problema": "submit at least one image or clip"}])
        return await call_job_stage(job_id, "medios", {
            "imagenes": [image.model_dump(by_alias=True) for image in (images or [])],
            "clips": [clip.model_dump(by_alias=True) for clip in (clips or [])],
        })

    @mcp.tool(name="entregar_escenas", annotations=_WRITE)
    @masked
    @legacy_arguments({"escenas": "scenes"})
    async def submit_scenes(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        scenes: Annotated[dict, Field(description="Scene composition in the exact shape required by this stage's instructions; each design has its own schema.")],
    ) -> dict:
        """Stage 4: submit the scene composition. The response includes validation errors and locations; accepted scenes leave the video ready for preparation."""
        if len(json.dumps(scenes, ensure_ascii=False)) > 400_000:
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "escenas", "problema": "payload is too large"}])
        return await call_job_stage(job_id, "escenas", scenes)

    @mcp.tool(name="list_thumbnail_recipes", annotations=_READ)
    @masked
    async def list_thumbnail_recipes(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        scope: Literal["auto", "own", "shared"] = "auto",
        format: Literal["16:9", "9:16"] = "16:9",
    ) -> dict:
        """Find thumbnail components for this job. Use own recipes first unless shared is requested."""
        return await call_job_stage(job_id, "thumbnail-recipes", scope="video:read", method="GET",
                                    params={"scope": scope, "format": format})

    @mcp.tool(name="get_thumbnail_recipe", annotations=_READ)
    @masked
    async def get_thumbnail_recipe(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        recipe_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")],
    ) -> dict:
        """Read the field contract and media guide for one selected thumbnail component."""
        return await call_job_stage(job_id, f"thumbnail-recipes/{recipe_id}", scope="video:read", method="GET")

    @mcp.tool(name="entregar_publicacion", annotations=_WRITE)
    @masked
    @legacy_arguments({"publicacion": "publication"})
    async def submit_publication(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        publication: Annotated[FinalPublication, Field(description="Titles, thumbnail, description, tags, and pinned comment, following the rules and components in ver_instrucciones for this stage.")],
    ) -> dict:
        """Final stage: submit the full publication package. The server validates it, renders thumbnails, and prepares the video for recording."""
        payload = publication.model_dump(by_alias=True)
        if publication.recipe_thumbnails is None:
            payload.pop("recipe_thumbnails")
        elif publication.thumbnail is None:
            payload.pop("miniatura")
        return await call_job_stage(job_id, "publicacion", payload)

    @mcp.tool(name="consultar_trabajo", annotations=_READ)
    @masked
    async def get_job_status(
        job_id: Annotated[str, Field(description="From crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Check whether a video needs input, is processing, completed, or failed. The response names the next tool to call."""
        return await call_job_stage(job_id, "", None, scope="video:read", method="GET")

    @mcp.tool(name="reintentar_trabajo", annotations=_WRITE)
    @masked
    async def retry_job(
        job_id: Annotated[str, Field(description="From crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Retry the mechanical voice and transcription stage of a failed video."""
        return await call_job_stage(job_id, "reanudar", {})

    @mcp.tool(name="resultado", annotations=_READ)
    @masked
    async def get_result(
        job_id: Annotated[str, Field(description="From crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Get the completed video data and its location."""
        return await call_job_stage(job_id, "resultado", None, scope="video:read", method="GET")

    @mcp.tool(name="ver_avance", annotations=_READ)
    @masked
    async def get_progress(
        job_id: Annotated[str, Field(description="From crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """List the parts already composed, including timestamps and headlines."""
        return await call_job_stage(job_id, "avance", None, scope="video:read", method="GET")

    @mcp.tool(name="buscar_componentes_atlas", annotations=_READ)
    @masked
    @legacy_arguments({"familia": "family"})
    async def search_atlas_components(
        job_id: Annotated[str, Field(description="Job in the Atlas en Movimiento scene stage.", pattern=r"^job_[0-9a-f]{10}$")],
        query: Annotated[str | None, Field(description="Optional case-insensitive search in component type and summary; up to 100 characters.", max_length=100)] = None,
        family: Annotated[str | None, Field(description="Optional component family.", pattern=r"^[a-z][a-z0-9_-]{0,39}$")] = None,
        offset: Annotated[int, Field(description="Zero-based page offset.", ge=0)] = 0,
        limit: Annotated[int, Field(description="Page size from 1 to 50.", ge=1, le=50)] = 24,
    ) -> dict:
        """Find Atlas en Movimiento components for this owned job, with a short paginated index."""
        data = await search_components(ctx, job_id, query=query, family=family, offset=offset, limit=limit)
        return format_job_response(job_id, data)

    @mcp.tool(name="consultar_componente_atlas", annotations=_READ)
    @masked
    @legacy_arguments({"tipo": "component_type"})
    async def get_atlas_component(
        job_id: Annotated[str, Field(description="Job in the Atlas en Movimiento scene stage.", pattern=r"^job_[0-9a-f]{10}$")],
        component_type: Annotated[str, Field(description="Canonical component type returned by buscar_componentes_atlas.", pattern=r"^[a-z][a-z0-9_.-]{1,79}$")],
    ) -> dict:
        """Get the safe field contract for one Atlas en Movimiento component in both review formats."""
        data = await component_detail(ctx, job_id, component_type)
        return format_job_response(job_id, data)

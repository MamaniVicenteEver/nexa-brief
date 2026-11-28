"""crear_video, consultar_trabajo, resultado, ver_avance."""
from __future__ import annotations

from typing import Annotated
import json
import logging

from mcp.server.fastmcp import Image
from pydantic import Field

from ..context import Ctx
from ..security.error_mask import ApiError, masked
from ..schemas.etapas import Clip, Fuente, Imagen, Publicacion, PublicacionFinal, Segmento
from ..security.leak_scan import leaks
from ..security.validators import alias_ok, text_ok

_READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_WRITE = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}


log = logging.getLogger("nexabrief_render_mcp")
_DROP = {"video_id", "production_id"}


def register(mcp, ctx: Ctx) -> None:
    def _job(job_id: str, owner: str) -> dict:
        if not alias_ok("job", job_id):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "job_id", "problema": "formato invalido"}])
        row = ctx.store.job(job_id, owner)
        if row is None:
            raise ApiError("ERR_NOT_FOUND")
        return row

    def _out(job_id: str, data: dict) -> dict:
        """Respuesta al cliente: siempre con el alias del job y sin ids internos."""
        data = {k: v for k, v in data.items() if k not in _DROP}
        data["job_id"] = job_id
        found = leaks(json.dumps(data, ensure_ascii=False))
        if found:
            log.warning("respuesta con posible fuga job=%s patrones=%s", job_id, found)
        return data

    async def _stage(job_id: str, path: str, body: dict | None = None, *, scope: str = "video:create", method: str = "POST") -> dict:
        owner = ctx.user(scope)
        row = _job(job_id, owner)
        suffix = f"/{path}" if path else ""
        data = await ctx.backend.json(method, f"/jobs/{row['production_id']}{suffix}", body)
        if "estado" in data:
            ctx.store.set_state(job_id, data["estado"])
        return _out(job_id, data)

    @mcp.tool(annotations=_WRITE)
    @masked
    async def crear_video(
        categoria_id: Annotated[str, Field(description="De listar_categorias.", pattern=r"^cat_[0-9a-f]{6}$")],
        diseno_id: Annotated[str, Field(description="De listar_disenos.", pattern=r"^tpl_[0-9a-f]{6}$")],
        tema: Annotated[str, Field(description="De que trata el video.", min_length=5, max_length=200)],
        detalles: Annotated[str, Field(description="Indicaciones extra opcionales.", max_length=2000)] = "",
        duracion_min: Annotated[float | None, Field(description="Solo si el diseno la admite (ver listar_disenos); omitir si no.", ge=2, le=30)] = None,
        personaje_id: Annotated[str | None, Field(description="De listar_disenos, si el diseno lo pide.", pattern=r"^per_[0-9a-f]{6}$")] = None,
    ) -> dict:
        """Abre un video nuevo. Tu haces el trabajo creativo por etapas: la respuesta trae las instrucciones de la primera etapa (investigacion). No se graba ni publica."""
        owner = ctx.user("video:create")
        if not (text_ok(tema) and text_ok(detalles)):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "tema", "problema": "caracteres no permitidos"}])
        category = ctx.store.real_for("categoria", categoria_id)
        design_full = ctx.store.real_for("diseno", diseno_id)
        if not category or not design_full or not design_full.startswith(category + "/"):
            raise ApiError("ERR_NOT_FOUND")
        design = design_full.split("/", 1)[1]
        character = None
        if personaje_id:
            real = ctx.store.real_for("personaje", personaje_id)
            if not real or not real.startswith(design + "/"):
                raise ApiError("ERR_NOT_FOUND")
            character = real.split("/", 1)[1]
        if ctx.settings.videos_por_dia and ctx.daily_count(owner) >= ctx.settings.videos_por_dia:
            raise ApiError("ERR_QUOTA")
        if ctx.settings.trabajos_simultaneos and await ctx.refresh_active(owner) >= ctx.settings.trabajos_simultaneos:
            raise ApiError("ERR_QUOTA")
        body = {"categoria": category, "diseno": design, "tema": tema, "detalles": detalles}
        if duracion_min is not None:
            body["duracion_min"] = duracion_min
        if character:
            body["personaje"] = character
        data = await ctx.backend.json("POST", "/jobs", body)
        job_id = ctx.store.new_job(owner, data["job_id"])
        ctx.store.set_state(job_id, data["estado"])
        return _out(job_id, data)

    @mcp.tool(annotations=_READ)
    @masked
    async def ver_instrucciones(
        job_id: Annotated[str, Field(description="De crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Instrucciones y limites de la etapa en la que esta el video (si hace falta volver a leerlas)."""
        return await _stage(job_id, "instrucciones", scope="video:read", method="GET")

    @mcp.tool(annotations=_WRITE)
    @masked
    async def entregar_investigacion(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        markdown: Annotated[str, Field(description="Documento de investigacion en Markdown.", min_length=600, max_length=30000)],
        fuentes: Annotated[list[Fuente], Field(min_length=3, max_length=40)],
    ) -> dict:
        """Etapa 1: entrega la investigacion con sus fuentes. Devuelve las instrucciones del guion."""
        return await _stage(job_id, "investigacion", {"markdown": markdown, "fuentes": [f.model_dump() for f in fuentes]})

    @mcp.tool(annotations=_WRITE)
    @masked
    async def entregar_guion(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        segmentos: Annotated[list[Segmento], Field(min_length=3, max_length=150)],
        publicacion: Annotated[Publicacion | None, Field(description="Solo los diseños que publican en el guion. El noticiero la entrega en su etapa de publicación.")] = None,
    ) -> dict:
        """Etapa 2: entrega el guion hablado por segmentos y los textos de publicacion. Si algo no cumple, devuelve los errores por campo para corregir. Al aceptarse, el servidor genera la voz."""
        return await _stage(job_id, "guion", {"segmentos": [s.model_dump(exclude_none=True) for s in segmentos],
                                              "publicacion": publicacion.model_dump() if publicacion else {}})

    @mcp.tool(annotations=_WRITE)
    @masked
    async def entregar_medios(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        imagenes: Annotated[list[Imagen] | None, Field(max_length=12)] = None,
        clips: Annotated[list[Clip] | None, Field(max_length=12)] = None,
    ) -> dict:
        """Entrega imágenes o clips con dirección directa, licencia y crédito. En NodeTech el servidor los prepara en segundo plano: consulta el trabajo antes de continuar. Admite varias llamadas."""
        if not imagenes and not clips:
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "medios", "problema": "entrega al menos una imagen o clip"}])
        return await _stage(job_id, "medios", {"imagenes": [i.model_dump() for i in (imagenes or [])],
                                               "clips": [c.model_dump() for c in (clips or [])]})

    @mcp.tool(annotations=_WRITE)
    @masked
    async def entregar_escenas(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        escenas: Annotated[dict, Field(description="Composicion de escenas con la forma exacta que indican las instrucciones de la etapa (cada diseno tiene la suya).")],
    ) -> dict:
        """Etapa 4: entrega la composicion de escenas con la forma que piden las instrucciones de la etapa. Si algo no cumple, devuelve los errores y avisos con su ubicacion para corregir. Al aceptarse el video queda listo en preparacion."""
        if len(json.dumps(escenas, ensure_ascii=False)) > 400_000:
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "escenas", "problema": "demasiado grande"}])
        return await _stage(job_id, "escenas", escenas)

    @mcp.tool(annotations=_WRITE)
    @masked
    async def entregar_publicacion(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        publicacion: Annotated[PublicacionFinal, Field(description="Títulos, miniatura, descripción, etiquetas y comentario fijado, con las reglas y los componentes que trae ver_instrucciones en esta etapa.")],
    ) -> dict:
        """Etapa final: entrega la publicación completa. El servidor arma el paquete, lo valida con las reglas de la app (devuelve los errores por campo) y, si pasa, renderiza las miniaturas y deja el video listo para grabar."""
        return await _stage(job_id, "publicacion", publicacion.model_dump())

    @mcp.tool(annotations=_READ)
    @masked
    async def consultar_trabajo(
        job_id: Annotated[str, Field(description="De crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Estado de un video: needs_input (te toca entregar algo), processing (el servidor trabaja), completed o failed. Indica la siguiente herramienta."""
        return await _stage(job_id, "", None, scope="video:read", method="GET")

    @mcp.tool(annotations=_WRITE)
    @masked
    async def reintentar_trabajo(
        job_id: Annotated[str, Field(description="De crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Reintenta la parte mecanica (voz y transcripcion) de un video que fallo."""
        return await _stage(job_id, "reanudar", {})

    @mcp.tool(annotations=_READ)
    @masked
    async def resultado(
        job_id: Annotated[str, Field(description="De crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Datos del video terminado y donde encontrarlo."""
        return await _stage(job_id, "resultado", None, scope="video:read", method="GET")

    @mcp.tool(annotations=_READ)
    @masked
    async def ver_avance(
        job_id: Annotated[str, Field(description="De crear_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Lista lo ya compuesto de un video (segundo y titular de cada plano o noticia)."""
        return await _stage(job_id, "avance", None, scope="video:read", method="GET")

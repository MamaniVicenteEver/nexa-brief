"""Catalog browsing tools. Spanish tool names and payload keys are legacy API contracts."""
from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ..context import RequestContext
from ..security.error_mask import ApiError, masked
from ..security.validators import alias_ok
from .legacy import legacy_arguments


def register(mcp, ctx: RequestContext) -> None:
    async def fetch_catalog() -> dict:
        return await ctx.backend.json("GET", "/catalogo")

    @mcp.tool(name="listar_categorias", annotations={"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False})
    @masked
    async def list_categories() -> dict:
        """List the video categories available for new requests."""
        ctx.user("video:read")
        data = await fetch_catalog()
        return {
            "categorias": [
                {"categoria_id": ctx.store.alias_for("category", category["id"], "cat"), "nombre": category["nombre"]}
                for category in data["categorias"]
            ],
            "siguiente": "listar_disenos",
        }

    @mcp.tool(name="listar_disenos", annotations={"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False})
    @masked
    @legacy_arguments({"categoria_id": "category_id"})
    async def list_designs(
        category_id: Annotated[str, Field(description="Identifier returned by listar_categorias.", pattern=r"^cat_[0-9a-f]{6}$")],
    ) -> dict:
        """List the designs in a category and the characters available for each design."""
        ctx.user("video:read")
        if not alias_ok("category", category_id):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "categoria_id", "problema": "invalid format"}])
        real_category = ctx.store.real_for("category", category_id)
        if real_category is None:
            # The alias may not have been emitted in this process yet; issue all aliases, then retry.
            for category in (await fetch_catalog())["categorias"]:
                ctx.store.alias_for("category", category["id"], "cat")
            real_category = ctx.store.real_for("category", category_id)
        if real_category is None:
            raise ApiError("ERR_NOT_FOUND")

        category = next((item for item in (await fetch_catalog())["categorias"] if item["id"] == real_category), None)
        if category is None:
            raise ApiError("ERR_NOT_FOUND")

        designs = []
        for design in category["disenos"]:
            item = {
                "diseno_id": ctx.store.alias_for("design", f"{real_category}/{design['id']}", "tpl"),
                "nombre": design["nombre"],
                "descripcion": design["descripcion"],
                "formato": design["formato"],
                "requiere_personaje": design["requiere_personaje"],
                "duracion": design.get("duracion"),
                "personajes": [
                    {
                        "personaje_id": ctx.store.alias_for("character", f"{design['id']}/{character['id']}", "per"),
                        "nombre": character["nombre"],
                        "tema": character["tema"],
                    }
                    for character in design["personajes"]
                ],
            }
            if "estilos" in design:
                item["estilos"] = [
                    {key: style[key] for key in ("id", "nombre", "descripcion") if key in style}
                    for style in design["estilos"]
                ]
            if "estilo_predeterminado" in design:
                item["estilo_predeterminado"] = design["estilo_predeterminado"]
            if "voces" in design:
                item["voces"] = [
                    {key: voice[key] for key in ("id", "nombre", "descripcion") if key in voice}
                    for voice in design["voces"]
                ]
            if "voz_predeterminada" in design:
                item["voz_predeterminada"] = design["voz_predeterminada"]
            designs.append(item)

        return {
            "disenos": designs,
            "duraciones_min": catalog_durations(await fetch_catalog()),
            "siguiente": "crear_video",
        }


def catalog_durations(catalog: dict) -> dict:
    return catalog.get("duraciones", {})

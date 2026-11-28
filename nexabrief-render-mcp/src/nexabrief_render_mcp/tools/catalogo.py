"""listar_categorias, listar_disenos."""
from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ..context import Ctx
from ..security.error_mask import ApiError, masked
from ..security.validators import alias_ok


def register(mcp, ctx: Ctx) -> None:
    async def _catalog() -> dict:
        return await ctx.backend.json("GET", "/catalogo")

    @mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False})
    @masked
    async def listar_categorias() -> dict:
        """Lista las categorias de video disponibles para pedir."""
        ctx.user("video:read")
        data = await _catalog()
        return {"categorias": [
            {"categoria_id": ctx.store.alias_for("categoria", c["id"], "cat"), "nombre": c["nombre"]}
            for c in data["categorias"]
        ], "siguiente": "listar_disenos"}

    @mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False})
    @masked
    async def listar_disenos(
        categoria_id: Annotated[str, Field(description="Identificador devuelto por listar_categorias.", pattern=r"^cat_[0-9a-f]{6}$")],
    ) -> dict:
        """Lista los disenos de una categoria, con los personajes que se pueden elegir."""
        ctx.user("video:read")
        if not alias_ok("categoria", categoria_id):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "categoria_id", "problema": "formato invalido"}])
        real = ctx.store.real_for("categoria", categoria_id)
        if real is None:
            # Puede ser un alias aun no emitido en este proceso: se emiten todos y se vuelve a buscar.
            for c in (await _catalog())["categorias"]:
                ctx.store.alias_for("categoria", c["id"], "cat")
            real = ctx.store.real_for("categoria", categoria_id)
        if real is None:
            raise ApiError("ERR_NOT_FOUND")
        category = next((c for c in (await _catalog())["categorias"] if c["id"] == real), None)
        if category is None:
            raise ApiError("ERR_NOT_FOUND")
        designs = []
        for d in category["disenos"]:
            designs.append({
                "diseno_id": ctx.store.alias_for("diseno", f"{real}/{d['id']}", "tpl"),
                "nombre": d["nombre"], "descripcion": d["descripcion"], "formato": d["formato"],
                "requiere_personaje": d["requiere_personaje"], "duracion": d.get("duracion"),
                "personajes": [
                    {"personaje_id": ctx.store.alias_for("personaje", f"{d['id']}/{p['id']}", "per"),
                     "nombre": p["nombre"], "tema": p["tema"]} for p in d["personajes"]
                ],
            })
        return {"disenos": designs, "duraciones_min": data_durations(await _catalog()), "siguiente": "crear_video"}


def data_durations(catalog: dict) -> dict:
    return catalog.get("duraciones", {})

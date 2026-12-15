"""One read-only entry point for single and batch visual identity lookups."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlencode

from src.adapters.showcase.styles import PublicStyleDefinitions
from src.core.showcase.ports import ShowcaseNotFound
from src.core.showcase.service import ShowcaseService
from src.core.visual_identity.appearance import appearance
from src.core.visual_identity.recipes import channel_identity, piece_detail, piece_summaries
from src.core.visual_identity.registry import BASE, Category, Registry, Template, contained, read_object

SCHEMA = "nexa.visual-identity/1"


class IdentityNotFound(LookupError):
    pass


class IdentityInputError(ValueError):
    pass


@dataclass(frozen=True)
class Options:
    componentes: bool = False
    diseno: str | None = None
    formato: str | None = None
    demo: str | None = None
    pieza: str | None = None
    plataforma: str | None = None
    variante: str | None = None


def _revision(data: dict) -> dict:
    digest = hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
    return {"schema": SCHEMA, "revision": digest.hexdigest()[:16], **data}


class VisualIdentity:
    def __init__(self, templates: Path, niches: Path):
        self.templates = templates
        self.registry = Registry.load(templates, niches)
        self._appearances: dict[tuple[str, str | None, str | None], tuple[dict, list[dict], dict]] = {}

    def _category(self, ident: str) -> Category:
        result = self.registry.categories.get(ident)
        if result is None:
            raise IdentityNotFound("Categoría visual no encontrada")
        return result

    @staticmethod
    def _category_summary(category: Category) -> dict:
        result = {"id": category.id, "nombre": category.nombre, "url": f"{BASE}/{category.id}"}
        if category.tema:
            result["tema"] = category.tema
        return result

    def _select_templates(self, category_id: str, identifiers: list[str]) -> list[Template]:
        found = {row.id: row for row in self.registry.for_category(category_id)}
        if not identifiers:
            return list(found.values())
        return [found[ident] for ident in identifiers if ident in found]

    def categories(self, categorias: list[str], plantillas: list[str], detail: bool, options: Options) -> dict:
        requested = [self._category(ident) for ident in categorias] if categorias else list(self.registry.categories.values())
        results = []
        seen: set[str] = set()
        for category in requested:
            rows = self._select_templates(category.id, plantillas)
            if not rows and plantillas and not categorias:
                continue
            seen.update(row.id for row in rows)
            results.append({**self._category_summary(category), "plantillas": [
                self._detail(category.id, row, options) if detail or plantillas else row.summary(category.id)
                for row in rows
            ]})
        if set(plantillas) - seen:
            raise IdentityNotFound("Una o más plantillas no figuran en las categorías pedidas")
        return _revision({"categorias": results})

    def category(self, category_id: str, plantillas: list[str], detail: bool, options: Options) -> dict:
        category = self._category(category_id)
        rows = self._select_templates(category_id, plantillas)
        if set(plantillas) - {row.id for row in rows}:
            raise IdentityNotFound("Una o más plantillas no figuran en esta categoría")
        data = {"categoria": self._category_summary(category), "plantillas": [
            self._detail(category_id, row, options) if detail or plantillas else row.summary(category_id) for row in rows
        ]}
        if category.subcategorias:
            data["categoria"]["subcategorias"] = list(category.subcategorias)
        brand = channel_identity(self.templates, category_id)
        if brand:
            data["marca"] = brand
        if options.pieza and not (detail or plantillas):
            data["piezas"] = [self._piece(category_id, None, options)]
        else:
            pieces = piece_summaries(self.templates, category_id, None)
            if pieces:
                data["piezas"] = pieces
        return _revision(data)

    def template(self, category_id: str, template_id: str, options: Options) -> dict:
        self._category(category_id)
        row = self.registry.templates.get(template_id)
        if row is None or category_id not in (row.owner, *row.shared):
            raise IdentityNotFound("Plantilla visual no encontrada en esta categoría")
        return self._detail(category_id, row, options)

    def _piece(self, category_id: str, template_id: str | None, options: Options) -> dict:
        result = piece_detail(self.templates, category_id, template_id, pieza=options.pieza,
                              plataforma=options.plataforma, variante=options.variante)
        if result is None:
            raise IdentityNotFound("Receta visual no encontrada")
        return result

    def _detail(self, category_id: str, row: Template, options: Options) -> dict:
        key = (row.id, options.formato, options.demo)
        try:
            if key not in self._appearances:
                self._appearances[key] = appearance(self.templates, row, options.formato, options.demo)
            summary, styles, default = self._appearances[key]
        except LookupError as exc:
            raise IdentityNotFound(str(exc)) from exc
        if options.diseno:
            styles = [style for style in styles if style["id"] == options.diseno]
            if not styles:
                raise IdentityNotFound("Diseño visual no encontrado para esta plantilla y formato")
        if not styles:
            raise IdentityInputError("Ningún diseño visual admite el formato solicitado")
        template = {**row.summary(category_id), **summary, "pertenencia": {
            "estado": "registrada" if row.demo else "provisional",
            "origen_categoria": "demo_principal" if row.demo else "categoria_declarada",
            "demo_principal_id": row.demo_id,
            "categorias_referencia": list(row.shared),
        }}
        if row.preview_url:
            template["preview_url"] = row.preview_url
        data = {"url_canonica": row.canonical_url,
                "categoria": self._category_summary(self._category(category_id)),
                "plantilla": template, "diseno_predeterminado": default or None, "disenos": styles}
        pieces = [self._piece(row.owner, row.id, options)] if options.pieza else piece_summaries(self.templates, row.owner, row.id)
        if pieces:
            data["piezas"] = pieces
        if options.componentes:
            selected = options.diseno or (default.get("id") if default else None)
            selected_style = next((style for style in styles if style["id"] == selected), None)
            if selected_style is None:
                raise IdentityInputError("Selecciona un diseño visual válido para consultar sus componentes")
            components, available = self._components(row, selected, options.formato, selected_style)
            data.update(componentes=components, componentes_diseno_id=selected,
                        componentes_estado="disponible" if available else "sin_catalogo")
        return _revision(data)

    def _components(self, row: Template, design: str, format: str | None, selected: dict) -> tuple[list[dict], bool]:
        if row.kind == "nodemotion":
            return self._motion_components(row)
        if row.kind == "image_post" and row.package:
            profile = read_object(contained(row.package, row.manifest.get("style_profile")))
            identifiers = profile.get("composition", {}).get("allowed_components", [])
            return [{"id": ident} for ident in identifiers], bool(identifiers)
        style = design if row.manifest.get("visual_styles") else None
        formats = selected.get("formatos") or ["16:9"]
        actual = format or ("16:9" if "16:9" in formats else formats[0])
        query = {"format": actual.replace(":", "x")}
        if style:
            query["estilo"] = style
        showcase = ShowcaseService(PublicStyleDefinitions(self.templates))
        try:
            source = showcase.catalog(row.id, style, query["format"])
        except ShowcaseNotFound:
            return [], False
        prefix = f"/api/v1/showcase/designs/{row.id}/catalog"
        return [
            {"id": entry.id, "nombre": entry.label, "tipo": entry.kind, "descripcion": entry.summary,
             "url": f"{prefix}/{quote(entry.id, safe='')}?{urlencode(query)}"}
            for entry in source.entries
        ], True

    def _motion_components(self, row: Template) -> tuple[list[dict], bool]:
        from src.templates._tools.nodemotion.shared import assemble

        ident = row.id
        directory = contained(self.templates, (row.entry or {}).get("folder"))
        if not assemble.registered(ident) and directory:
            info = read_object(contained(directory, "info.json"))
            engine = info.get("engine")
            if info.get("based_on") and isinstance(engine, str) and assemble.registered(engine):
                ident = engine
        if assemble.registered(ident):
            source = assemble.catalog(ident)["entries"]
            return [{"id": item["id"], "nombre": item["label"], "tipo": item["kind"],
                     "descripcion": item["summary"],
                     "url": f"/api/v1/templates/{ident}/components/{quote(item['id'], safe='')}"}
                    for item in source], True
        if directory:
            source = read_object(contained(directory, "showcase/components.json")).get("components", [])
            entries = [{"id": item["id"], "nombre": item.get("label", item["id"]),
                        "descripcion": item.get("summary", "")} for item in source if item.get("id")]
            return entries, bool(entries)
        return [], False

"""Identidades estables y validación del contrato de los diseños."""
from __future__ import annotations

import re
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit

from pydantic import ValidationError

from .models import Catalog, CatalogGroup, Design, DesignList, Entry, SandboxShowcaseState
from .ports import ShowcaseConflict, ShowcaseInvalid, ShowcaseNotFound, ShowcaseRepository

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_ENTRY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_BASE = "/api/v1/showcase/designs"


def _id(value: str, *, entry: bool = False) -> str:
    if not isinstance(value, str) or not (_ENTRY_ID if entry else _ID).fullmatch(value) or ".." in value:
        raise ShowcaseInvalid("Identificador inválido")
    return value


def _preview_url(design_id: str, entry_id: str | None = None) -> str:
    url = f"{_BASE}/{quote(design_id, safe='')}/preview"
    if entry_id is not None:
        url += "?" + urlencode({"entry": entry_id, "format": "9x16"})
    return url


def _safe_destination(value: str, design_id: str) -> str:
    if not isinstance(value, str) or any(ord(c) < 32 or ord(c) == 127 for c in value) or "\\" in value:
        raise ShowcaseInvalid("Vista previa inválida")
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise ShowcaseInvalid("Vista previa inválida") from exc
    if parsed.scheme or parsed.netloc or parsed.fragment or not parsed.path.startswith("/"):
        raise ShowcaseInvalid("Vista previa inválida")
    parts = parsed.path.split("/")
    if any(part in {".", ".."} or "%" in part or part.startswith(".") for part in parts):
        raise ShowcaseInvalid("Vista previa inválida")
    allowed = ("/api/v1/explainer/files/", f"{_BASE}/{design_id}/files/")
    if not parsed.path.startswith(allowed) or "//" in parsed.path:
        raise ShowcaseInvalid("Vista previa inválida")
    for key, val in parse_qsl(parsed.query, keep_blank_values=True):
        if any(ord(c) < 32 or ord(c) == 127 for c in key + val) or "\\" in key + val:
            raise ShowcaseInvalid("Vista previa inválida")
        # A loaded script must remain a relative file reference, never a remote URL.
        if key == "js":
            try:
                script = urlsplit(val)
                resolved = urlsplit(urljoin(parsed.path, val))
            except ValueError as exc:
                raise ShowcaseInvalid("Vista previa inválida") from exc
            if (script.scheme or script.netloc or "?" in val or "#" in val or "%" in val
                    or not resolved.path.startswith("/api/v1/explainer/files/")
                    or not resolved.path.endswith(".js")):
                raise ShowcaseInvalid("Vista previa inválida")
    return value


class ShowcaseService:
    def __init__(self, repository: ShowcaseRepository):
        self.repository = repository

    def sandbox_visibility(self) -> list[SandboxShowcaseState]:
        method = getattr(self.repository, "sandbox_visibility", None)
        if method is None:
            raise ShowcaseConflict("Este perfil no admite la selección de proyectos Sandbox")
        return [SandboxShowcaseState.model_validate(row) for row in method()]

    def set_sandbox_visibility(self, folder: str, project_id: str, visible: bool) -> SandboxShowcaseState:
        _id(folder)
        _id(project_id)
        if type(visible) is not bool:
            raise ShowcaseInvalid("La visibilidad debe ser un booleano")
        method = getattr(self.repository, "set_sandbox_visibility", None)
        if method is None:
            raise ShowcaseConflict("Este perfil no admite la selección de proyectos Sandbox")
        return SandboxShowcaseState.model_validate(method(folder, project_id, visible))

    def _design(self, raw: dict) -> Design:
        try:
            design = Design.model_validate(raw)
            _id(design.id)
            if any(episode.design_id != design.id for episode in design.episodes):
                raise ShowcaseInvalid("Un episodio pertenece a otro diseño")
            for episode in design.episodes:
                _id(episode.id)
                if episode.preview_url:
                    _safe_destination(episode.preview_url, design.id)
            if design.preview_url:
                _safe_destination(design.preview_url, design.id)
                design.preview_url = _preview_url(design.id)
            design.catalog_url = f"{_BASE}/{design.id}/catalog"
            return design
        except (ValidationError, ValueError, TypeError) as exc:
            raise ShowcaseInvalid("Ficha de diseño inválida") from exc

    def list_designs(self) -> DesignList:
        designs = [self._design(raw) for raw in self.repository.list_designs()]
        if len({design.id for design in designs}) != len(designs):
            raise ShowcaseConflict("Hay diseños con identidades duplicadas")
        return DesignList(designs=designs)

    def get_design(self, design_id: str) -> Design:
        _id(design_id)
        raw = self.repository.get_design(design_id)
        if raw is None:
            raise ShowcaseNotFound("Diseño no encontrado")
        design = self._design(raw)
        if design.id != design_id:
            raise ShowcaseInvalid("Identidad de diseño incoherente")
        return design

    def styles(self, design_id: str, folder: str | None = None, episode: str | None = None) -> dict:
        _id(design_id)
        method = getattr(self.repository, "get_styles", None)
        if method is None:
            self.get_design(design_id)
            return {"design_id": design_id, "default": None, "styles": [], "options": []}
        return method(design_id, folder, episode)

    def style(self, design_id: str, estilo: str, format: str = "16x9") -> dict:
        _id(design_id)
        _id(estilo)
        method = getattr(self.repository, "get_style", None)
        if method is None:
            raise ShowcaseInvalid("Este diseño no declara estilos")
        return method(design_id, estilo, format)

    def catalog(self, design_id: str, estilo: str | None = None, format: str = "16x9") -> Catalog:
        design = self.get_design(design_id)
        raw = self.repository.get_catalog(design_id)
        if raw is None:
            raise ShowcaseNotFound("Catálogo no encontrado")
        try:
            catalog = Catalog.model_validate(raw)
        except ValidationError as exc:
            raise ShowcaseInvalid("Catálogo inválido") from exc
        if catalog.design_id != design_id or catalog.revision != design.revision:
            raise ShowcaseConflict("El catálogo no coincide con el diseño")
        seen = set()
        for item in catalog.entries:
            _id(item.id, entry=True)
            if item.id in seen:
                raise ShowcaseConflict("El catálogo contiene identidades duplicadas")
            seen.add(item.id)
            if item.preview_url:
                _safe_destination(item.preview_url, design_id)
                item._poster_source = item.preview_url
                item.preview_url = _preview_url(design_id, item.id)
        excluded = {"node_motion", "nodemotion", "node_actualidad", "nodeactualidad"}
        category = (design.category_path or design.category).split("/", 1)[0]
        if category not in excluded:
            from src.core.explainer.static_thumbnails import showcase_covers

            _, covers = showcase_covers(design_id, category)
            if design_id == 'rough':
                covers = {key: value for key, value in covers.items() if key == 'rough.thumbnailTabloid'}
            for component, spec in covers.items():
                family, _ = component.split(".", 1)
                catalog.entries.append(Entry(
                    id=component, name=component, label=spec["layout"]["label"], kind="component",
                    family=family, summary="Composición estática 16:9 para YouTube.",
                    tags=["Miniaturas 16:9", "Heredado de Rough" if family == "rough" and design_id != "rough"
                          else "Compartido" if family == "common" else "Propio del diseño"],
                    params={"text": "Titular", "image": "Imagen", "accent": "Texto destacado",
                            "colors": "Fondo, texto y acento"},
                    example={"component": component, "params": spec["params"]},
                    preview_kind="image",
                    preview_url=f"{_BASE}/{design_id}/cover-samples/{component}",
                    data={"static_cover": True, "intro_ref": (
                        spec["intro_ref"] if design_id == "rough" else
                        next((item.id for item in catalog.entries if item.id == (
                            f"{design_id}.introv1" if component.endswith("V1") else
                            f"{design_id}.introv2" if component.endswith("V2") else "common.tabloid"
                        )), None)
                    )},
                ))
            catalog.groups[:0] = [
                CatalogGroup(id="youtube-covers", label="Miniaturas 16:9", components=list(covers)),
                CatalogGroup(id="shared-components", label="Compartidos", families=["common"]),
            ]
        if estilo:
            from src.core.showcase.style_contract import styled_entry
            from urllib.parse import quote
            style = self.style(design_id, estilo, format)
            unavailable = set(style.get("unavailable_components", []))
            catalog.entries = [styled_entry(item, style) for item in catalog.entries if item.name not in unavailable]
            for item in catalog.entries:
                if item.preview_url and f"{_BASE}/{design_id}/cover-samples/" not in item.preview_url:
                    item.preview_url += "&estilo=" + quote(estilo, safe="")
            catalog.estilo, catalog.estilo_revision = estilo, style["revision"]
        return catalog

    def preview(self, design_id: str, entry_id: str | None, format: str) -> str:
        self.get_design(design_id)
        if format not in {"9x16", "16x9"}:
            raise ShowcaseInvalid("Formato de vista previa inválido")
        if entry_id is not None:
            _id(entry_id, entry=True)
            entry = next((item for item in self.catalog(design_id).entries if item.id == entry_id), None)
            if entry is None:
                raise ShowcaseNotFound("Entrada no encontrada")
            sample = f"{_BASE}/{design_id}/cover-samples/{entry_id}"
            if entry.preview_url == sample and entry.preview_kind == "image":
                return sample
        target = self.repository.preview(design_id, entry_id, format)
        if target is None:
            raise ShowcaseNotFound("Vista previa no disponible")
        return _safe_destination(target, design_id)

    def entry(self, design_id: str, entry_id: str, estilo: str | None = None, format: str = "16x9") -> Entry:
        """Read one component contract without sending the complete catalog to an agent."""
        _id(entry_id, entry=True)
        for item in self.catalog(design_id, estilo, format).entries:
            if item.id == entry_id:
                return item
        raise ShowcaseNotFound("Entrada no encontrada")

    def promote(self, design_id: str, category_path: str | None = None, shared_categories: list[str] | None = None) -> Design:
        design = self.get_design(design_id)
        if design.state == "prueba" and not design.promotable:
            raise ShowcaseConflict(design.promote_blocker or "Este diseño no se puede promover")
        if category_path is None:
            promoted = self.repository.promote(design_id)
        else:
            promoted = self.repository.promote(design_id, category_path, shared_categories or [])
        result = self._design(promoted)
        if result.id != design_id or result.state != "produccion":
            raise ShowcaseConflict("La promoción no conservó la identidad del diseño")
        return result

    def file(self, design_id: str, path: str):
        self.get_design(design_id)
        if not path or any(not p or p.startswith(".") or "%" in p or "\\" in p for p in path.split("/")):
            raise ShowcaseInvalid("Ruta de recurso inválida")
        result = self.repository.resolve_file(design_id, path)
        if result is None or not result.is_file():
            raise ShowcaseNotFound("Recurso no encontrado")
        return result

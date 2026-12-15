"""Join the existing category, template and principal-demo registries once per query."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from src.core.agent.registry import packages

ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}\Z")
BASE = "/api/v1/visual-identity/categories"
KIT = Path("_tools/explainer-kit/designs")


def contained(root: Path, value: object) -> Path | None:
    if not isinstance(value, str) or not value or "\\" in value or "\0" in value:
        return None
    relative = PurePosixPath(value)
    if relative.is_absolute() or any(part.startswith(".") for part in relative.parts):
        return None
    path = root
    for part in relative.parts:
        path /= part
        if path.is_symlink():
            return None
    return path


def read_object(path: Path | None) -> dict:
    if path is None or not path.is_file():
        return {}
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise ValueError(f"Expected an object in {path.name}")
    return result


def _fold(value: str) -> str:
    return value.replace("_", "").replace("-", "").casefold()


def _primary_demo(templates: Path, ident: str, manifest: dict) -> tuple[Path, dict] | None:
    marker = manifest.get("production_template")
    if not isinstance(marker, dict) or marker.get("demo") is not True:
        return None
    directory = contained(templates, marker.get("folder"))
    if directory is None or len(directory.relative_to(templates).parts) != 2:
        raise ValueError(f"Invalid principal demo for {ident}")
    demo = read_object(contained(directory, "manifest.json"))
    if demo.get("demo") is not True or demo.get("design") != ident:
        raise ValueError(f"Invalid principal demo for {ident}")
    return directory, demo


@dataclass(frozen=True)
class Category:
    id: str
    nombre: str
    tema: str = ""
    subcategorias: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Template:
    id: str
    name: str
    kind: str
    state: str
    description: str
    owner: str
    shared: tuple[str, ...]
    manifest: dict[str, Any]
    package: Path | None = None
    entry: dict[str, Any] | None = None
    engine: Path | None = None
    demo: Path | None = None
    demo_id: str | None = None
    preview_url: str | None = None

    @property
    def canonical_url(self) -> str:
        return f"{BASE}/{self.owner}/{self.id}"

    def summary(self, category_id: str) -> dict:
        result = {
            "id": self.id,
            "nombre": self.name,
            "tipo": self.kind,
            "estado": self.state,
            "categoria_duena_id": self.owner,
            "relacion": "propia" if category_id == self.owner else "referencia",
            "origen_categoria": "demo_principal" if self.demo else "categoria_declarada",
            "url": f"{BASE}/{category_id}/{self.id}",
            "url_canonica": self.canonical_url,
        }
        if self.entry and self.entry.get("category_id"):
            result["subcategoria"] = self.entry["category_id"]
        return result


@dataclass(frozen=True)
class Registry:
    categories: dict[str, Category]
    templates: dict[str, Template]

    def for_category(self, category_id: str) -> list[Template]:
        return [row for row in self.templates.values() if category_id in (row.owner, *row.shared)]

    @classmethod
    def load(cls, templates: Path, niches: Path) -> Registry:
        public = read_object(templates / "templates.json")
        taxonomy = read_object(niches).get("categories", {})
        enabled = read_object(templates.parent / "core/agente/enabled.json").get("categorias", [])
        categories: dict[str, Category] = {}
        folders: dict[str, str] = {}
        declarations: dict[str, list[str]] = {}
        owners: dict[str, str] = {}

        def register(ident: str, name: str | None = None) -> str:
            if not isinstance(ident, str) or not ID.fullmatch(ident):
                raise ValueError("Invalid public category ID")
            existing = folders.get(_fold(ident), ident)
            categories.setdefault(existing, Category(existing, name or existing.replace("_", " ").title()))
            folders.setdefault(_fold(existing), existing)
            return existing

        def declare(category: str, ident: str) -> None:
            if ID.fullmatch(ident) and category not in declarations.setdefault(ident, []):
                declarations[ident].append(category)

        for ident, row in taxonomy.items():
            name = row.get("display_name") or ident
            register(ident, name)
            categories[ident] = Category(ident, name, row.get("topic", ""), tuple(
                {"id": key, "nombre": value.get("display_name", key)}
                for key, value in row.get("children", {}).items()
            ))
            if row.get("folder"):
                folders[_fold(row["folder"])] = ident
            for design in row.get("designs", []):
                owners[design] = ident
                declare(ident, design)
            for design in row.get("shared_designs", []):
                declare(ident, design)
        for row in enabled:
            ident = register(row["id"], row.get("nombre"))
            for design in row.get("disenos", []):
                declare(ident, design["id"])

        packaged = packages(templates, content_kind=None)
        legacy_root = templates / "_tools/design-definitions"
        definitions = {p.parent.name: read_object(p) for p in sorted(legacy_root.glob("*/design.json"))
                       if not p.is_symlink() and not p.parent.is_symlink() and ID.fullmatch(p.parent.name)}
        duplicates = set(definitions) & packaged.keys()
        if duplicates:
            raise ValueError(f"Duplicate visual template definitions: {', '.join(sorted(duplicates))}")
        definitions.update({ident: package.manifest for ident, package in packaged.items()})
        entries = public.get("templates", {})
        agent_index = public.get("agent_designs", {})
        builtin = read_object(templates / "_tools/explainer-kit/showcase/designs.json").get("designs", [])
        rows: dict[str, Template] = {}
        for ident in sorted(set(definitions) | set(entries) | set(agent_index) | set(builtin) | set(declarations)):
            if not ID.fullmatch(ident):
                raise ValueError("Invalid public template ID")
            entry = entries.get(ident)
            manifest = definitions.get(ident, {})
            indexed = agent_index.get(ident, {})
            group = declarations.get(ident, [])
            if (entry or {}).get("status") == "disabled" or manifest.get("state") == "disabled":
                continue
            package = packaged.get(ident)
            directory = contained(templates, (entry or {}).get("folder"))
            declared_kind = manifest.get("content_kind")
            motion = declared_kind == "nodemotion" or bool(directory and directory.relative_to(templates).parts[:1] == ("nodemotion",))
            kind = declared_kind or ("nodemotion" if motion else "video")
            kit_path = contained(templates, (KIT / ident / "design.json").as_posix())
            kit = read_object(kit_path) if ident in builtin or (manifest.get("engine_id") == "explainer-kit") else {}
            primary = _primary_demo(templates, ident, manifest)
            demo = primary[0] if primary else None
            demo_data = primary[1] if primary else {}
            if primary:
                physical = demo.parent.name
                declared = str(demo_data.get("category", "")).partition("/")[0]
                physical_id = folders.get(_fold(physical), physical)
                if not declared or _fold(declared) != _fold(physical_id):
                    raise ValueError(f"Principal demo category disagrees with its folder for {ident}")
                owner = register(declared)
                references = (register(other) for other in demo_data.get("shared_categories") or [])
                shared = tuple(dict.fromkeys(other for other in references if other != owner))
            else:
                fallback = ("node_motion" if motion else owners.get(ident) or manifest.get("agent_category_id")
                            or indexed.get("category_id") or (group[0] if group else None)
                            or manifest.get("category") or (entry or {}).get("category_id"))
                if not fallback:
                    continue
                owner = register(fallback)
                shared = tuple(other for other in group if other != owner)
            if motion and directory is None and package:
                directory = contained(templates, manifest.get("template_folder"))
            engine = contained(templates, manifest.get("engine_root"))
            if kit and kit_path:
                engine = kit_path.parent
            name = (entry or {}).get("display_name") or manifest.get("name") or indexed.get("title") or kit.get("name") or ident
            description = (entry or {}).get("description") or manifest.get("description") or indexed.get("description") or kit.get("tagline") or ""
            state = manifest.get("state") or (entry or {}).get("status") or "documentado"
            preview = manifest.get("preview_url") or indexed.get("preview_url")
            if demo:
                preview = manifest["production_template"].get("preview_url") or preview
            if not preview and directory and motion:
                preview = f"/api/v1/templates/{ident}/showcase/index.html"
            if not isinstance(preview, str) or not preview.startswith("/api/v1/") or "/sandbox/" in preview:
                preview = None
            rows[ident] = Template(ident, name, kind, state, description, owner, shared, manifest,
                                   package.root if package else None, entry, engine, demo,
                                   (demo_data.get("video_id") or demo.name) if demo else None, preview)
        return cls(categories, rows)

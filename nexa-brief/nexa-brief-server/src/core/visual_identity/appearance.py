"""Build the compact identity projection from each renderer's authoritative data."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

from src.adapters.showcase.styles import get_style, list_styles
from src.core.visual_identity import native
from src.core.visual_identity.editorial_native import editorial_native_identity
from src.core.visual_identity.motion import motion_identity
from src.core.visual_identity.registry import Template, contained, read_object

_HEADERS = re.compile(r"^#{1,6}\s+(.+)$")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_SIZE_FAMILY = re.compile(r"(?:(\d{3})\s+)?\d+(?:\.\d+)?px\s+(.+)")
_COLOR = re.compile(r"^(?:#[0-9a-fA-F]{3,8}(?:@[.\d]+)?|rgba?\([\d,. %]+\)|transparent)$")
_ROLES = {"bg": "fondo", "bg2": "fondo_secundario", "ink": "tinta", "muted": "texto_secundario",
          "accent": "acento", "accentInk": "tinta_sobre_acento"}
_FONT_ROLES = {"main": "principal", "title": "titular", "titulo": "titular", "headline": "titular",
               "body": "texto", "text": "texto", "mono": "rotulo_tecnico", "decorative": "nota_manuscrita"}
_FORMATS = {"movil": "9:16", "escritorio": "16:9", "9x16": "9:16", "16x9": "16:9"}


def _path_label(templates: Path, path: Path) -> str:
    return path.relative_to(templates.parent).as_posix()


def _palette(value: object) -> dict:
    if not isinstance(value, dict):
        return {}
    return {_ROLES.get(key, key): color for key, color in value.items()
            if isinstance(color, str) and _COLOR.fullmatch(color)}


def _fonts(value: object) -> dict:
    if not isinstance(value, dict):
        return {}
    fonts = {}
    for role, item in value.items():
        spec = {"family": item} if isinstance(item, str) else item
        if not isinstance(spec, dict):
            continue
        family = spec.get("family") or spec.get("familia")
        if not isinstance(family, str) or not family or any(c in family for c in ("/", "\\", ":", "\n")):
            continue
        font: dict = {"familia": family}
        weight = spec.get("weight", spec.get("peso"))
        if type(weight) is int:
            font["peso"] = weight
        fonts[_FONT_ROLES.get(role, role)] = font
    loaded = value.get("load", [])
    if isinstance(loaded, list):
        for declaration in loaded:
            match = _SIZE_FAMILY.fullmatch(declaration) if isinstance(declaration, str) else None
            if not match:
                continue
            family = match[2].strip("\"'")
            if any(font["familia"] == family for font in fonts.values()):
                continue
            font = {"familia": family}
            if match[1]:
                font["peso"] = int(match[1])
            fonts[f"disponible_{len(fonts) + 1}"] = font
    return fonts


def _from_config(config: dict) -> dict:
    palette = _palette(config.get("palette") or config.get("paleta") or config.get("colores")
                       or config.get("colors") or config.get("theme"))
    fonts = _fonts(config.get("fonts") or config.get("fuentes") or config.get("tipografia"))
    if type(config.get("font_weight")) is int and "principal" in fonts:
        fonts["principal"]["peso"] = config["font_weight"]
    result = {"paleta": palette} if palette else {}
    if fonts:
        result["tipografia"] = fonts
    return result


def _original_news(templates: Path, row: Template, tokens: dict) -> dict:
    if tokens.get("family") != "atlas-news" or tokens.get("id") != "original":
        return {}
    index = contained(templates, row.manifest["visual_styles"]["index"])
    if index is None or len(index.relative_to(templates).parts) < 4:
        return {}
    renderer = contained(index.parents[2], "hud.js")
    if renderer is None or not renderer.is_file():
        return {}
    theme = re.search(r"\bexport const DEFAULT_THEME = \{(.*?)^\};", renderer.read_text(encoding="utf-8"), re.M | re.S)
    if not theme:
        return {}
    values = {}
    for group in ("colors", "fonts"):
        match = re.search(rf"\b{group}:\s*\{{([^}}]+)\}}", theme[1])
        if match:
            values[group] = {key: value.split(",", 1)[0].strip("\"'") if group == "fonts" else value
                             for key, _, value in re.findall(r"(\w+):\s*(['\"])(.*?)\2", match[1])}
    return {**_from_config(values), "estado": "parcial", "alcance": "valores_base_del_hud",
            "fuentes": [_path_label(templates, renderer)]}


def _visual_style(templates: Path, row: Template, format: str | None, demo: str | None) -> tuple[list[dict], dict]:
    repository = SimpleNamespace(templates=templates, get_design=lambda _: row.manifest)
    index = list_styles(repository, row.id)
    default = index["default"]
    reason = "indice_de_estilos"
    if demo:
        defaults = row.manifest["visual_styles"].get("episode_defaults", {})
        if demo not in defaults and demo != row.demo_id:
            raise LookupError("Demo visual no encontrada")
        if demo in defaults:
            default = defaults[demo]
            reason = "demo"
    designs = []
    for entry in index["styles"]:
        formats = [_FORMATS.get(key, key) for key in entry["formats"]]
        effective = format or ("16:9" if "16:9" in formats else formats[0])
        if effective not in formats:
            continue
        style = get_style(repository, row.id, entry["id"], effective.replace(":", "x"))
        tokens = style["tokens"]
        identity = _from_config(tokens) or _original_news(templates, row, tokens)
        idea = tokens.get("idea") or entry.get("idea")
        if idea:
            identity["direccion_visual"] = idea
        map_config = tokens.get("mapa", {})
        environment = {}
        for label, value in (("reticula_visible", map_config.get("reticula", {}).get("visible")),
                             ("saturacion_mapa", map_config.get("grado", {}).get("saturacion")),
                             ("velos_visibles", tokens.get("velos", {}).get("visible")),
                             ("paneles_visibles", tokens.get("paneles", {}).get("visible"))):
            if type(value) in {bool, int, float}:
                environment[label] = value
        if environment:
            identity["entorno"] = environment
        designs.append({"id": style["id"], "nombre": tokens.get("nombre") or style["name"],
                        "formatos": formats, "identidad": identity, "revision": style["revision"]})
    return designs, {"id": default, "origen": reason} if default else {}


def _guide(templates: Path, row: Template) -> Path | None:
    candidates = []
    if row.package:
        candidates += [row.package / "DESIGN.md", row.package / "guides/visual-design.md"]
    if row.entry:
        directory = contained(templates, row.entry.get("folder"))
        if directory:
            candidates.append(directory / "DESIGN.md")
    if row.preview_url and "/files/bundled/" in row.preview_url:
        relative = row.preview_url.split("/files/bundled/", 1)[1].partition("?")[0]
        file = contained(templates, relative)
        if file:
            candidates.append(file.parent / "DESIGN.md")
    index = row.manifest.get("visual_styles", {}).get("index")
    style_path = contained(templates, index)
    for directory in (style_path.parent if style_path else None, row.engine, row.demo):
        if directory:
            for parent in (directory, *directory.parents):
                if not parent.is_relative_to(templates) or parent == templates:
                    break
                candidates.append(parent / "DESIGN.md")
    return next((path for path in candidates if path.is_file() and not path.is_symlink()), None)


def _plain(value: str) -> str:
    return re.sub(r"\s+", " ", _LINK.sub(r"\1", value).strip().lstrip(">-* ").replace("**", "").replace("`", "")).strip()


def _guide_text(path: Path | None) -> tuple[str, list[str]]:
    if not path:
        return "", []
    lead: list[str] = []
    points: list[str] = []
    target = lead
    pending: list[str] = []
    fenced = False

    def flush():
        clean = _plain(" ".join(pending))
        if clean and not re.search(r"#[0-9a-fA-F]{6}|(?:assets|src|profiles|/api)/|\.json\b", clean):
            target.append(clean)
        pending.clear()

    for line in path.read_text(encoding="utf-8").splitlines():
        trimmed = line.strip()
        if trimmed.startswith("```"):
            flush()
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = _HEADERS.fullmatch(trimmed)
        if heading:
            flush()
            title = re.sub(r"^\d+\.\s+", "", heading[1].casefold().strip())
            if title.startswith(("identidad", "puntos clave", "rasgos", "dirección visual", "la idea", "crear una pieza", "qué funciona")) and line.startswith("##"):
                target = points
            elif line.startswith("##"):
                target = []
            continue
        if not trimmed or trimmed.startswith(("|", "!", "<")):
            flush()
            continue
        if re.match(r"(?:[-*+] |\d+[.)] )", trimmed):
            flush()
        pending.append(trimmed)
    flush()
    description = " ".join(lead)[:1000]
    return description, list(dict.fromkeys(text for text in points if len(text) >= 24))[:4]


def _base_identity(templates: Path, row: Template) -> dict:
    metadata = row.manifest.get("visual_identity")
    path = contained(row.package, metadata) if row.package else None
    if path is None and row.package:
        path = contained(row.package, "visual/identity.json")
    config = read_object(path)
    if config:
        result = _from_config(config)
        if isinstance(config.get("direccion_visual"), str):
            result["direccion_visual"] = config["direccion_visual"]
        result["fuentes"] = [_path_label(templates, path)]
        return result
    if row.kind == "image_post" and row.package:
        style = contained(row.package, row.manifest.get("style_profile"))
        if style and style.is_file():
            return {**_from_config(read_object(style)), "fuentes": [_path_label(templates, style)]}
    if row.engine and (row.engine / "design.json").is_file():
        engine = row.engine / "design.json"
        raw = read_object(engine)
        config = raw.get("defaults", {})
        if isinstance(config, dict):
            result = _from_config(config)
            if result:
                if raw.get("tagline"):
                    result["direccion_visual"] = raw["tagline"]
                result["fuentes"] = [_path_label(templates, engine)]
                return result
    return (editorial_native_identity(templates, row.id, row.manifest, row.demo)
            or native.native_identity(templates, row.id, row.manifest, row.demo))


def appearance(templates: Path, row: Template, format: str | None, demo: str | None) -> tuple[dict, list[dict], dict]:
    guide = _guide(templates, row)
    about, points = _guide_text(guide)
    summary = {"descripcion": about if len(about) > len(row.description) else row.description or about or row.name,
               "puntos_clave": points}
    if guide:
        summary["ficha_fuente"] = _path_label(templates, guide)
    if row.manifest.get("visual_styles"):
        designs, default = _visual_style(templates, row, format, demo)
    elif row.kind == "nodemotion" and row.entry:
        designs, ident = motion_identity(templates, row.id, row.entry)
        default = {"id": ident, "origen": "unica_opcion"} if ident else {}
    else:
        if demo and demo != row.demo_id:
            raise LookupError("Demo visual no encontrada")
        designs, selected = native.native_designs(templates, row.id, row.manifest)
        if designs:
            default = {"id": selected, "origen": "preset_del_motor"} if selected else {}
        else:
            identity = _base_identity(templates, row)
            if row.description or about:
                identity.setdefault("direccion_visual", row.description or about)
            design = {"id": row.id, "nombre": row.name, "identidad": identity}
            registered_formats = row.manifest.get("formats")
            if isinstance(registered_formats, list):
                design["formatos"] = registered_formats
            designs, default = [design], {"id": row.id, "origen": "unica_opcion"}
    for design in designs:
        identity = design["identidad"]
        if "paleta" not in identity or "tipografia" not in identity:
            identity.setdefault("estado", "parcial")
            identity["faltantes"] = [field for field in ("paleta", "tipografia") if field not in identity]
    if format:
        designs = [design for design in designs if not design.get("formatos") or format in design["formatos"]]
    return summary, designs, default

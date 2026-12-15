"""Read piece recipes from their current, authoritative configuration files.

Branding may be supplied next to the checkout (or next to the server in an
image). Asset paths in Branding are references, not URLs served by this API.
"""
from __future__ import annotations

import json
from pathlib import Path

from src.core.agent.registry import definition_file
from src.core.visual_identity.registry import contained


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _branding(templates: Path) -> Path | None:
    for parent in (templates.resolve(), *templates.resolve().parents):
        candidate = parent / "nexa-branding"
        if candidate.is_dir():
            return candidate
    return None


def _channel_id(category_id: str) -> str:
    value = category_id.replace("_", "")
    return "nodeconomy" if value == "nodeeconomy" else value


def _channel(branding: Path, category_id: str) -> dict | None:
    path = branding / "src/features/channels/data/channels.json"
    if not path.is_file():
        return None
    return next((item for item in _read(path) if item.get("id") == _channel_id(category_id)), None)


def _rough_sources(templates: Path) -> tuple[Path, Path, Path, Path]:
    kit = templates / "_tools/explainer-kit/designs"
    return (kit / "common/thumbnails.json", kit / "rough/components/thumbnails.json",
            kit / "rough/design.json", definition_file(templates, "rough"))


def channel_identity(templates: Path, category_id: str) -> dict | None:
    root = _branding(templates)
    channel = _channel(root, category_id) if root else None
    if channel:
        result = {"id": channel["id"], "nombre": channel.get("name"), "acento": channel.get("accent")}
        for role, key in (("descripcion", "description"), ("proposito", "purpose"), ("temas", "topics")):
            if isinstance(channel.get(key), dict) and channel[key].get("es"):
                result[role] = channel[key]["es"]
        return result
    return None


def piece_summaries(templates: Path, category_id: str, template_id: str | None) -> list[dict]:
    """Return compact entries; never load thumbnail layouts or banner data."""
    result = []
    branding = _branding(templates)
    if template_id is None and branding:
        channel = _channel(branding, category_id)
        if channel and (channel.get("medallion") or channel.get("symbol")):
            result.append({"tipo": "logo", "ambito": "canal", "estado": "documentado"})
    if category_id == "node_tech" and template_id == "rough":
        if branding and all((branding / p).is_file() for p in (
            "banners/youtube/plantillas/v4.json", "banners/youtube/plataformas.json"
        )):
            result.append({"tipo": "banner", "ambito": "canal", "plataforma": "youtube",
                           "variante": "v4", "estado": "implementado"})
        if all(path.is_file() for path in _rough_sources(templates)):
            result.append({"tipo": "thumbnail", "ambito": "diseno", "plataforma": "youtube",
                           "estado": "implementado"})
            result.append({"tipo": "intro", "ambito": "diseno", "estado": "implementado"})
    return result


def _logo(branding: Path, category_id: str) -> dict | None:
    channel = _channel(branding, category_id)
    if not channel:
        return None
    resources = [{"id": key, "referencia": channel[key], "url": None}
                 for key in ("medallion", "symbol") if channel.get(key)]
    if not resources:
        return None
    return {"tipo": "logo", "ambito": "canal", "estado": "documentado",
            "recursos": resources, "fuentes": ["brand-node"]}


def _banner(branding: Path, templates: Path) -> dict:
    base = branding / "banners/youtube"
    template = _read(base / "plantillas/v4.json")
    attributes = dict(template.get("attributes", {}))
    if tokens := template.get("attribute_tokens"):
        prefix = "nexa-brief/nexa-brief-server/src/"
        relative = tokens["source"]
        if not relative.startswith(prefix) or not relative.endswith(".json"):
            raise ValueError("Fuente de tokens del banner inválida")
        directory, _, filename = relative.removeprefix(prefix).partition("/")
        root = {"templates": templates, "designs": templates.parent / "designs"}.get(directory)
        path = contained(root, filename) if root is not None else None
        if path is None:
            raise ValueError("Fuente de tokens del banner inválida")
        palette = _read(path)
        for key in tokens["path"]:
            palette = palette[key]
        attributes.update({attribute: palette[role] for attribute, role in tokens["roles"].items()})
    platforms = _read(base / "plataformas.json")
    platform = next(item for item in platforms["platforms"] if item["id"] == "youtube")
    asset = next(item for item in platform["assets"] if item["id"] == "banner")
    safe = next((guide["region"] for guide in platform.get("guides", []) if "segura" in guide["label"].casefold()), None)
    # Only metadata for resources used by this banner, with no implied public URL.
    rights_path = base / "licencias.json"
    rights = _read(rights_path) if rights_path.is_file() else {}
    images = {entry["archivo"]: entry for entry in rights.get("imagenes_nodetech_generadas", [])}
    panels = [{**panel, "url": None, "derechos": images.get(panel.get("src"))}
              for panel in template.get("panels", [])]
    fonts = [{**font, "url": None} for font in template.get("fonts", [])]
    return {"tipo": "banner", "ambito": "canal", "plataforma": "youtube",
            "variante": template["id"], "estado": "implementado", "nombre": template.get("name"),
            "atributos": attributes, "paneles": panels, "tipografias": fonts,
            "lienzo": {"ancho": asset["width"], "alto": asset["height"]}, "zona_segura": safe,
            "formato": platform, "fuentes": ["banner-v4", "banner-platforms", "banner-rights"]
            + (["rough-engine"] if template.get("attribute_tokens") else [])}


def _thumbnails(templates: Path, variante: str | None) -> dict | None:
    from src.core.explainer.static_thumbnails import default_layout, definitions

    if not all(path.is_file() for path in _rough_sources(templates)):
        return None
    common, rough, choices, palette = definitions(templates)
    options = {}
    for option, choice in choices.items():
        if option not in common:
            continue
        layout = default_layout(option, common, rough, choices, palette)
        options[option] = {"componente": layout["id"], "intro_ref": choice.get("intro_ref"), "layout": layout}
    if variante is not None and variante not in options:
        return None
    return {"tipo": "thumbnail", "ambito": "diseno", "plataforma": "youtube",
            "estado": "implementado", "variante": variante,
            "lienzo": {"ancho": 1280, "alto": 720},
            "variantes": {variante: options[variante]} if variante else options,
            "fuentes": ["rough-thumbnails", "rough-engine", "rough-package"]}


def piece_detail(templates: Path, category_id: str, template_id: str | None, *,
                 pieza: str, plataforma: str | None, variante: str | None) -> dict | None:
    """Return a supported recipe or None for an unsupported combination."""
    branding = _branding(templates)
    if pieza == "logo" and template_id is None and plataforma is None and variante is None:
        return _logo(branding, category_id) if branding else None
    if category_id != "node_tech" or template_id != "rough":
        return None
    if pieza == "intro" and plataforma is None:
        choices = _read(definition_file(templates, "rough")).get("youtube_thumbnails", {})
        variants = {key: {"componente": data["intro_ref"]} for key, data in choices.items() if data.get("intro_ref")}
        if variante is not None and variante not in variants:
            return None
        return {"tipo": "intro", "ambito": "diseno", "estado": "implementado",
                "variantes": {variante: variants[variante]} if variante else variants, "fuentes": ["rough-package"]}
    if pieza == "banner" and plataforma in (None, "youtube") and variante in (None, "v4"):
        if branding and all((branding / p).is_file() for p in (
            "banners/youtube/plantillas/v4.json", "banners/youtube/plataformas.json"
        )):
            return _banner(branding, templates)
    if pieza == "thumbnail" and plataforma in (None, "youtube"):
        return _thumbnails(templates, variante)
    return None

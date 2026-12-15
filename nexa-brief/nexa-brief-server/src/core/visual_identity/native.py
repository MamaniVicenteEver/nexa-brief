"""Identidad parcial de motores nativos sin índice visual de Showcase.

Sólo valores base del motor; las escenas y sus overrides no se atribuyen al diseño.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def _read(templates: Path, relative: str) -> dict:
    path = templates / relative
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _text(templates: Path, relative: str) -> str:
    try:
        return (templates / relative).read_text(encoding="utf-8")
    except OSError:
        return ""


def _literal(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1) if match else None


def _engine_details(templates: Path, template_id: str) -> dict:
    """Lee literales de alcance limitado y conserva procedencia por campo."""
    prefix = "nexa-brief/nexa-brief-server/src/templates/"
    out: dict = {}
    if template_id in {"vida-en-escena", "sovereign-reel"}:
        root = ("node_action/vida-en-escena/_vida/" if template_id == "vida-en-escena"
                else "node_visual/sovereign-reel/_engine/")
        relative = root + "player.js"
        player = _text(templates, relative)
        match = re.search(r"new FontFace\('([^']+)'\s*,\s*`url\(\$\{new URL\('([^']+)'", player)
        if match:
            out["tipografia"] = {"motor": {"familia": match.group(1), "archivo": match.group(2), "fuente": prefix + relative}}
        if template_id == "vida-en-escena":
            relative = root + "engine/rig/draw.js"
            ink = _literal(_text(templates, relative), r"character\.ink\?\.color\s*\?\?\s*'([^']+)'")
            if ink:
                out["paleta"] = {"trazo_fallback": ink}
                out["fuente"] = prefix + relative
                out["estado"] = "parcial: el personaje puede sobrescribir el trazo"
    elif template_id == "frontline-briefing":
        relative = "node_visual/frontline-briefing/_engine/core/world.js"
        js = _text(templates, relative)
        block = _literal(js, r"export const GLOBE_DEFAULTS\s*=\s*\{([\s\S]*?)\n\};") or ""
        colors = {key: value for key, value in re.findall(r"\b(ocean|land|space):\s*'([^']+)'", block)}
        if colors:
            out["paleta"] = {"globo." + key: value for key, value in colors.items()}
            out["estado"] = "parcial: valores del globo, sustituibles por escena"
            out["fuente"] = prefix + relative
    elif template_id == "atlas-cinematico":
        relative = "nodeatlas/atlas-cinematico/_atlas/overlays.js"
        family = _literal(_text(templates, relative), r"family\s*=\s*env\.font\s*\|\|\s*'([^']+)'")
        if family:
            out["tipografia"] = {"overlays_fallback": {"familia": family.split(",")[0].strip(), "fuente": prefix + relative}}
    elif template_id == "promo-silhouette":
        # Sólo una fuente cargada; config.json decide si es la fuente efectiva.
        relative = "node_visual/promo-silhouette/index.html"
        url = _literal(_text(templates, relative), r"fonts\.googleapis\.com/css2\?family=([^:&\"]+)")
        if url:
            out["tipografia"] = {"cargada": {"familia": url.replace("+", " "), "fuente": prefix + relative}}
            out["estado"] = "parcial: la familia efectiva se selecciona en config.json"
            out["fuente"] = prefix + relative
    return out


def native_identity(templates: Path, template_id: str, manifest: dict, demo: Path | None) -> dict:
    """Lee el valor inicial del motor; ignora overrides de demo y estilos indexados.

    Los motores con variantes nativas precisan un contrato adicional para listar y
    seleccionar sus opciones. Este lector devuelve sólo el valor inicial verificable.
    """
    if manifest.get("visual_styles"):
        return {}
    if template_id in {"atlas", "imperio"}:
        relative = f"_tools/explainer-kit/designs/{template_id}/design.json"
        data = _read(templates, relative)
        defaults = data.get("defaults", {})
        if not isinstance(defaults, dict):
            return {}
        palette, fonts = defaults.get("palette"), defaults.get("fonts")
        result = {}
        if isinstance(palette, dict):
            result["paleta"] = dict(palette)
        if isinstance(fonts, dict) and isinstance(fonts.get("main"), str):
            result["tipografia"] = {"principal": {"familia": fonts["main"]}}
        if isinstance(data.get("tagline"), str):
            result["direccion_visual"] = data["tagline"]
    elif template_id == "sovereign-reel":
        relative = "node_visual/sovereign-reel/_engine/presets/palettes.json"
        data = _read(templates, relative)
        palette = data.get("default")
        result = {"paleta": dict(palette)} if isinstance(palette, dict) else {}
    elif template_id == "frontline-briefing":
        relative = "node_visual/frontline-briefing/_engine/presets/fonts.json"
        data = _read(templates, relative)
        fonts = {key: {"familia": value["family"], "fuente": "nexa-brief/nexa-brief-server/src/templates/" + relative, **({"peso": value["weight"]} if isinstance(value.get("weight"), int) else {})}
                 for key, value in data.items() if isinstance(value, dict) and isinstance(value.get("family"), str)}
        result = {"tipografia": fonts} if fonts else {}
    elif template_id == "atlas-cinematico":
        relative = "nodeatlas/atlas-cinematico/_atlas/looks/satelite-realista.json"
        data = _read(templates, relative)
        palette = {key: value for key, value in {"background": data.get("background"), **(data.get("sky") if isinstance(data.get("sky"), dict) else {})}.items() if isinstance(value, str) and value.startswith("#")}
        result = {"paleta": palette} if palette else {}
        if data:
            result["entorno"] = {key: data[key] for key in ("projection", "sat", "terrain") if key in data}
    elif template_id == "promo-silhouette":
        relative = "node_visual/promo-silhouette/data/config.json"
        data = _read(templates, relative)
        themes = data.get("themes")
        default = data.get("defaultTheme")
        palette = themes.get(default) if isinstance(themes, dict) and isinstance(default, str) else None
        result = {"paleta": dict(palette)} if isinstance(palette, dict) else {}
        typography = data.get("typography")
        if isinstance(typography, dict) and isinstance(typography.get("family"), str):
            result["tipografia"] = {"principal": {"familia": typography["family"]}}
    elif template_id == "vida-en-escena":
        relative = "node_action/vida-en-escena/_vida/player.js"
        result = {}
    else:
        return {}
    details = _engine_details(templates, template_id)
    result.update(details)
    if result and "fuente" not in result:
        result["fuente"] = f"nexa-brief/nexa-brief-server/src/templates/{relative}"
    return result


def native_designs(templates: Path, template_id: str, manifest: dict) -> tuple[list[dict], str | None]:
    """Enumera variantes seleccionables desde registros consumidos por cada motor."""
    if manifest.get("visual_styles"):
        return [], None
    prefix = "nexa-brief/nexa-brief-server/src/templates/"
    if template_id == "sovereign-reel":
        relative = "node_visual/sovereign-reel/_engine/presets/palettes.json"
        data = _read(templates, relative)
        entries = [
            {"id": key, "nombre": key, "identidad": {"paleta": dict(value), "fuente": prefix + relative}}
            for key, value in data.items()
            if not key.startswith("_") and isinstance(value, dict) and value
        ]
        # El renderer selecciona la clave literal default si scene.palette falta.
        details = _engine_details(templates, template_id)
        for item in entries:
            if details.get("tipografia"):
                item["identidad"]["tipografia"] = details["tipografia"]
        return entries, "default" if any(item["id"] == "default" for item in entries) else None
    if template_id == "atlas-cinematico":
        root = "nodeatlas/atlas-cinematico/_atlas/"
        catalog = _read(templates, root + "components.json")
        components = catalog.get("components", [])
        choices = []
        if isinstance(components, list):
            for component in components:
                if not isinstance(component, dict) or component.get("target") != "looks":
                    continue
                params = component.get("params", {})
                look = params.get("look", {}) if isinstance(params, dict) else {}
                if isinstance(look, dict) and isinstance(look.get("values"), list):
                    choices = look["values"]
                    break
        orchestration = _read(templates, root + "orchestration.json")
        # orchestration.json registra el look inicial que utiliza el productor.
        default = None
        def find_default(value: object) -> None:
            nonlocal default
            if default is not None:
                return
            if isinstance(value, dict):
                if isinstance(value.get("look"), str) and value["look"] in choices:
                    default = value["look"]
                    return
                for child in value.values():
                    find_default(child)
            elif isinstance(value, list):
                for child in value:
                    find_default(child)
        find_default(orchestration)
        entries = []
        for choice in choices:
            if not isinstance(choice, str) or not choice or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in choice):
                continue
            relative = root + "looks/" + choice + ".json"
            data = _read(templates, relative)
            if not data:
                continue
            sky = data.get("sky") if isinstance(data.get("sky"), dict) else {}
            palette = {key: value for key, value in {"background": data.get("background"), **sky}.items()
                       if isinstance(value, str) and value.startswith("#")}
            identity = {"fuente": prefix + relative}
            if palette:
                identity["paleta"] = palette
            environment = {key: data[key] for key in ("projection", "sat", "terrain") if key in data}
            if environment:
                identity["entorno"] = environment
            details = _engine_details(templates, template_id)
            if details.get("tipografia"):
                identity["tipografia"] = details["tipografia"]
            entries.append({"id": choice, "nombre": choice, "identidad": identity})
        return entries, default if any(item["id"] == default for item in entries) else None
    if template_id == "promo-silhouette":
        relative = "node_visual/promo-silhouette/data/config.json"
        data = _read(templates, relative)
        themes = data.get("themes")
        if not isinstance(themes, dict):
            return [], None
        typography = data.get("typography")
        entries = []
        for key, value in themes.items():
            if not isinstance(key, str) or not isinstance(value, dict):
                continue
            palette = {role: color for role, color in value.items()
                       if isinstance(color, str) and color.startswith("#")}
            identity = {"fuente": prefix + relative}
            if palette:
                identity["paleta"] = palette
            if isinstance(typography, dict) and isinstance(typography.get("family"), str):
                identity["tipografia"] = {"principal": {"familia": typography["family"]}}
            entries.append({"id": key, "nombre": key, "identidad": identity})
        default = data.get("defaultTheme")
        return entries, default if any(item["id"] == default for item in entries) else None
    return [], None

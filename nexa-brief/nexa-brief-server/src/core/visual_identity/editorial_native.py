"""Identidad verificable del perfil que carga el renderer de Cara a Cara."""
from __future__ import annotations

import json
import re
from pathlib import Path


_COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\Z")
_PROFILE = "sandbox/nodeaction/_pizarra/profiles/leo.json"


def editorial_native_identity(templates: Path, template_id: str, manifest: dict, demo: Path | None) -> dict:
    """Proyecta el perfil base activo; el contenido y las tarjetas pueden variar.

    El renderer comparacion.js carga este perfil fijo y exige su versión e ID.
    Se omiten colores literales del renderer, medios y opciones por escena.
    """
    if template_id != "cara-a-cara" or manifest.get("visual_styles"):
        return {}
    try:
        root = templates.resolve()
        path = (root / _PROFILE).resolve()
        if not path.is_relative_to(root):
            return {}
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    if not isinstance(profile, dict) or profile.get("schema_version") != 1 or profile.get("id") != "leo-comparaciones-v1":
        return {}
    video = profile.get("video") if isinstance(profile.get("video"), dict) else {}
    typography = profile.get("typography") if isinstance(profile.get("typography"), dict) else {}
    captions = typography.get("captions") if isinstance(typography.get("captions"), dict) else {}
    palette = {}
    for role, value in (("fondo", video.get("background")), ("acento", video.get("accent")), ("subtitulos", captions.get("color"))):
        if isinstance(value, str) and _COLOR.fullmatch(value):
            palette[role] = value
    fonts = {}
    for role, key in (("titular", "headline"), ("rotulos", "labels"), ("subtitulos", "captions"), ("interfaz", "ui")):
        spec = typography.get(key)
        family = spec.get("font") if isinstance(spec, dict) else spec
        if not isinstance(family, str) or not family.strip():
            continue
        item = {"familia": family.split(",", 1)[0].strip().strip("\"'")}
        if isinstance(spec, dict) and type(spec.get("weight")) is int:
            item["peso"] = spec["weight"]
        fonts[role] = item
    result = {}
    if palette:
        result["paleta"] = palette
    if fonts:
        result["tipografia"] = fonts
    dimensions = {key: video[key] for key in ("width", "height", "reference_mobile_width") if type(video.get(key)) is int and video[key] > 0}
    if dimensions:
        result["entorno"] = {"lienzo": dimensions}
    if result:
        result["fuente"] = f"nexa-brief/nexa-brief-server/src/templates/{_PROFILE}"
    return result

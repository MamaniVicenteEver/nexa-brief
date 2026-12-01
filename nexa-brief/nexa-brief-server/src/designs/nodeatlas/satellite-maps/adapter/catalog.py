"""Satellite maps catalog responsibilities."""

from __future__ import annotations

import json
import math
from typing import Any
from src.core.agente.flow import StageError, clean, root_of

from .config import DESIGN, _SUPPORTED_EXACT, _SUPPORTED_PREFIXES
from .runtime import _showcase, styles


def capabilities(style: str | None = None) -> dict:
    """Capacidades disponibles para un estilo, leídas del catálogo del Showcase."""
    listing = styles()
    selected = style or listing.get("default")
    if selected not in {row["id"] for row in listing.get("styles", [])}:
        raise StageError([{"campo": "estilo", "problema": "select an available style"}])
    catalog = _showcase().catalog(DESIGN, selected, format="16x9")
    entries = [_entry_view(entry) for entry in catalog.entries if _supported(entry)]
    return {"estilo": selected, "revision": catalog.estilo_revision, "piezas": entries}

def _entry_id(entry) -> str:
    return str(getattr(entry, "id", ""))

def _entry_name(entry) -> str:
    return str(getattr(entry, "name", ""))

def _entry_data(entry) -> dict:
    data = getattr(entry, "data", None)
    return data if isinstance(data, dict) else {}

def _supported(entry) -> bool:
    name = _entry_name(entry)
    return name in _SUPPORTED_EXACT or name.startswith(_SUPPORTED_PREFIXES)

def _params(entry) -> dict:
    value = getattr(entry, "params", None)
    return value if isinstance(value, dict) else {}

def _entry_view(entry) -> dict:
    """Proyección sin rutas ni metadatos internos del Showcase."""
    from src.core.agente.designs import docs

    def safe(value):
        if isinstance(value, str):
            return None if docs.INTERNAL.search(value) else value
        if isinstance(value, list):
            return [cleaned for item in value if (cleaned := safe(item)) is not None]
        if isinstance(value, dict):
            return {key: cleaned for key, item in value.items() if (cleaned := safe(item)) is not None}
        return value

    params = {}
    for key, spec in _params(entry).items():
        if not isinstance(spec, dict):
            continue
        view = {"tipo": spec.get("type"), "requerido": bool(spec.get("required")),
                "por_defecto": spec.get("default"), "opciones": spec.get("options"),
                "minimo": spec.get("min"), "maximo": spec.get("max"), "descripcion": spec.get("doc", "")}
        params[key] = safe(view)
    example = getattr(entry, "example", {}) or {}
    if _entry_id(entry) == "map.layer.photo" and isinstance(example, dict):
        example = {**example, "src": "id-de-imagen-entregada"}
    if _entry_id(entry) == "map.satellite":
        params.pop("src", None)
        params["id"] = {"tipo": "string", "requerido": True,
                         "descripcion": "Identificador de una imagen entregada y aceptada"}
        example = {"id": "id-de-imagen-entregada", "bounds": [-71.0, -66.0, -25.0, -17.0]}
    if _entry_id(entry) == "proto.media-window":
        params.pop("overlaysUrl", None)
        example = {"items": [{"id": "id-de-imagen-entregada", "at": "@frase exacta",
                               "dur": 7, "kind": "photo", "aspect": "4:5",
                               "caption": "Pie breve"}]}
    return {
        "pieza": _entry_id(entry), "nombre": safe(getattr(entry, "label", _entry_name(entry))),
        "para_que": safe(getattr(entry, "summary", "")),
        "etiquetas": safe(list(getattr(entry, "tags", []) or [])),
        "campos": params, "ejemplo": safe(example),
    }

def _catalog(style: str):
    catalog = _showcase().catalog(DESIGN, style, format="16x9")
    return { _entry_id(entry): entry for entry in catalog.entries if _supported(entry) }

def _entry_for(catalog: dict, piece: Any, field: str):
    if not isinstance(piece, str) or piece not in catalog:
        raise StageError([{"campo": field, "problema": "component is not available in the selected style"}])
    return catalog[piece]

def _value_matches(value: Any, declared: str) -> bool:
    types = {part.strip() for part in declared.split("|")}
    if "string" in types and isinstance(value, str):
        return True
    if "bool" in types and isinstance(value, bool):
        return True
    if "number" in types and isinstance(value, (int, float)) and not isinstance(value, bool):
        return math.isfinite(float(value))
    if "array" in types and isinstance(value, list):
        return True
    if "object" in types and isinstance(value, dict):
        return True
    if "enum" in types and isinstance(value, str):
        return True
    return False

def _validate_params(entry, values: Any, field: str, *, supplied_by_server: set[str] | None = None) -> dict:
    if not isinstance(values, dict):
        raise StageError([{"campo": field, "problema": "must be an object of fields"}])
    specs = _params(entry)
    reserved = supplied_by_server or set()
    errors = []
    unknown = sorted(set(values) - set(specs))
    for key in unknown:
        errors.append({"campo": f"{field}.{key}", "problema": "field is not allowed by the catalog"})
    for key, spec in specs.items():
        if key not in values:
            if spec.get("required") and key not in reserved:
                errors.append({"campo": f"{field}.{key}", "problema": "required field"})
            continue
        value = values[key]
        if key in reserved:
            errors.append({"campo": f"{field}.{key}", "problema": "reserved field; the server fills it"})
            continue
        if not _value_matches(value, str(spec.get("type") or "")):
            errors.append({"campo": f"{field}.{key}", "problema": "invalid data type"})
            continue
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            minimum, maximum = spec.get("min"), spec.get("max")
            if minimum is not None and value < minimum:
                errors.append({"campo": f"{field}.{key}", "problema": f"must be at least {minimum}"})
            if maximum is not None and value > maximum:
                errors.append({"campo": f"{field}.{key}", "problema": f"must not exceed {maximum}"})
        options = spec.get("options")
        if options and value not in options:
            errors.append({"campo": f"{field}.{key}", "problema": "value is not among the catalog options"})
        if isinstance(value, str):
            try:
                clean(value, f"{field}.{key}", max_len=1000)
            except StageError as exc:
                errors.extend(exc.fields)
        try:
            json.dumps(value, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError):
            errors.append({"campo": f"{field}.{key}", "problema": "value is not serializable"})
    if errors:
        raise StageError(errors[:30])
    return dict(values)

"""Catálogo MCP dinámico desde Showcase y el registro canónico de Atlas.

No duplica una lista de tipos: publica solo entradas nativas canónicas presentes
para el estilo y formato elegidos. Los contratos pasan por validación pública; el
índice paginado y la consulta por identidad permiten cargar esquemas bajo demanda.
"""
from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping

from src.core.agente.flow import StageError
from src.core.agente.designs import docs

DESIGN = "atlas-en-movimiento"
FORMAT = "9x16"
FORMATS = ("9x16", "16x9")
DEFAULT_PAGE_SIZE = 24
MAX_PAGE_SIZE = 50

# Estos grupos declaran el contrato de medios de Atlas: todo src del catálogo
# canónico en estas familias es una foto o documento entregado por el usuario.
_MEDIA_FAMILIES = {"callout", "document", "editorial", "image", "portrait"}
_UNSET = object()

_IDENT = re.compile(r"^[a-z][a-z0-9_.-]{1,79}$")
_FIELD = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,39}$")
_INTERNAL_VALUE = re.compile(r"(?:assets/|work/|_tools/|/home/|\.\./|https?://|file:)", re.I)
_RESERVED_PARAMS = {"id", "type", "t", "out", "dur", "fade", "segment", "offset", "hasta", "ancla", "tipo", "media_id"}


def _value(obj, key, default=None):
    return obj.get(key, default) if isinstance(obj, Mapping) else getattr(obj, key, default)


def _resolve_legacy_argument(value, legacy_kwargs: dict, legacy_name: str, *, default=_UNSET,
                             function_name: str) -> object:
    if legacy_name in legacy_kwargs:
        if value is not _UNSET:
            raise TypeError(f"{function_name}() got multiple values for argument '{legacy_name}'")
        value = legacy_kwargs.pop(legacy_name)
    if value is _UNSET:
        if default is _UNSET:
            raise TypeError(f"{function_name}() missing required argument: '{legacy_name}'")
        return default
    return value


def _reject_unexpected_arguments(function_name: str, legacy_kwargs: dict) -> None:
    if legacy_kwargs:
        unexpected = next(iter(legacy_kwargs))
        raise TypeError(f"{function_name}() got an unexpected keyword argument '{unexpected}'")


def _entry_key(entry) -> str:
    name = _value(entry, "name", "")
    if not isinstance(name, str) or not _IDENT.fullmatch(name):
        raise StageError([{"campo": "catalogo", "problema": "Showcase contains a component with an invalid identity"}])
    return name


def _type(spec: Mapping, example=None) -> str:
    kind = spec.get("type")
    if kind:
        return str(kind)
    sample = example
    if sample is None:
        sample = spec.get("default")
    if isinstance(sample, bool):
        return "boolean"
    if isinstance(sample, (int, float)):
        return "number"
    if isinstance(sample, list):
        return "array"
    if isinstance(sample, dict):
        return "object"
    if isinstance(sample, str):
        return "string"
    return "dato"


def _public_params(entry) -> dict:
    raw = _value(entry, "params", {}) or {}
    if not isinstance(raw, Mapping):
        raise StageError([{"campo": "catalogo", "problema": "a component has invalid parameters"}])
    params = {}
    family = _entry_key(entry).split(".", 1)[0]
    for key, spec in raw.items():
        if not isinstance(key, str) or not _FIELD.fullmatch(key) or not isinstance(spec, Mapping):
            raise StageError([{"campo": "catalogo", "problema": "a component has an invalid field"}])
        if key in _RESERVED_PARAMS:
            continue
        kind = _type(spec)
        is_media = key == "src" and (kind in {"image", "video"} or family in _MEDIA_FAMILIES)
        public_key = "medio_id" if is_media else key
        public_kind = "media-id" if public_key == "medio_id" else kind
        view = {"tipo": public_kind}
        if spec.get("required") is True or is_media:
            view["requerido"] = True
        if spec.get("values") or spec.get("options"):
            view["opciones"] = list(spec.get("values") or spec.get("options"))
        for bound in ("min", "max"):
            if isinstance(spec.get(bound), (int, float)) and not isinstance(spec.get(bound), bool):
                view[bound] = spec[bound]
        description = spec.get("description") or spec.get("doc")
        if is_media:
            view["descripcion"] = "ID de imagen aceptada en la etapa de medios."
        elif isinstance(description, str) and not docs.INTERNAL.search(description):
            view["descripcion"] = description[:180]
        params[public_key] = view
    return params


def _public_entry(entry) -> dict:
    name = _entry_key(entry)
    summary = _value(entry, "summary", "")
    if not isinstance(summary, str) or docs.INTERNAL.search(summary):
        summary = "Pieza visual para acompañar la narración."
    params = _public_params(entry)
    return {
        "tipo": name,
        "para_que": summary[:180],
        "familia": name.split(".", 1)[0],
        "campos": params,
    }


def _canonical_component(entry) -> bool:
    """Acepta solo filas nativas canónicas; nunca aliases ni muestras de Showcase."""
    if _value(entry, "kind") != "component":
        return False
    name = _entry_key(entry)
    ident = _value(entry, "id")
    data = _value(entry, "data", {})
    native_name = _value(data, "native_name")
    return ident == name == native_name


def catalog_for_style(service, style_id: str | object = _UNSET,
                      orientation: str | object = _UNSET, **legacy_kwargs) -> dict:
    """Valida el catálogo Showcase elegido y devuelve contratos públicos canónicos."""
    style_id = _resolve_legacy_argument(style_id, legacy_kwargs, "estilo", function_name="catalog_for_style")
    orientation = _resolve_legacy_argument(orientation, legacy_kwargs, "formato", default=FORMAT,
                                           function_name="catalog_for_style")
    _reject_unexpected_arguments("catalog_for_style", legacy_kwargs)
    if orientation not in {"9x16", "16x9"}:
        raise StageError([{"campo": "formato", "problema": "use 9x16 or 16x9"}])
    try:
        styles = service.styles(DESIGN)
        listed = {row.get("id") for row in styles.get("styles", []) if isinstance(row, dict)}
        if style_id not in listed:
            raise StageError([{"campo": "estilo", "problema": "the style is not available for this design"}])
        style = service.style(DESIGN, style_id, orientation)
        catalog = service.catalog(DESIGN, style_id, orientation)
    except StageError:
        raise
    except Exception as exc:  # errores internos de datos se convierten en un rechazo legible
        raise StageError([{"campo": "catalogo", "problema": "could not load the style catalog"}]) from exc

    entries = _value(catalog, "entries", None)
    if _value(catalog, "design_id") != DESIGN or not isinstance(entries, list):
        raise StageError([{"campo": "catalogo", "problema": "the catalog does not belong to Atlas en Movimiento"}])
    style_revision = _value(style, "revision")
    if _value(catalog, "estilo") != style_id or _value(catalog, "estilo_revision") != style_revision:
        raise StageError([{"campo": "catalogo", "problema": "the catalog does not match the style revision"}])

    ids, by_name = set(), {}
    for entry in entries:
        ident = _value(entry, "id")
        if not isinstance(ident, str) or not _IDENT.fullmatch(ident) or ident in ids:
            raise StageError([{"campo": "catalogo", "problema": "Showcase contains duplicate or invalid identities"}])
        ids.add(ident)
        if not _canonical_component(entry):
            continue
        name = _entry_key(entry)
        if name in by_name:
            raise StageError([{"campo": "catalogo", "problema": "Showcase repeats a canonical component"}])
        by_name[name] = entry

    public = [_public_entry(by_name[name]) for name in sorted(by_name)]
    if not public:
        raise StageError([{"campo": "catalogo", "problema": "the catalog contains no usable MCP components"}])
    serialized = json.dumps(public, ensure_ascii=False)
    if docs.INTERNAL.search(serialized) or _INTERNAL_VALUE.search(serialized):
        raise StageError([{"campo": "catalogo", "problema": "the catalog contains internal data"}])
    return {
        "diseno": DESIGN,
        "estilo": style_id,
        "estilo_revision": style_revision,
        "formato": orientation,
        "piezas": public,
    }


def catalog_index(
    service,
    style_id: str | object = _UNSET,
    *,
    orientation: str | object = _UNSET,
    query: str | None = None,
    family: str | object = _UNSET,
    offset: int = 0,
    limit: int = DEFAULT_PAGE_SIZE,
    _catalog: dict | None = None,
    _allowed_types: set[str] | frozenset[str] | None = None,
    **legacy_kwargs,
) -> dict:
    """Devuelve un índice breve paginado para descubrir piezas sin cargar esquemas."""
    style_id = _resolve_legacy_argument(style_id, legacy_kwargs, "estilo", function_name="catalog_index")
    orientation = _resolve_legacy_argument(orientation, legacy_kwargs, "formato", default=FORMAT,
                                           function_name="catalog_index")
    family = _resolve_legacy_argument(family, legacy_kwargs, "familia", default=None,
                                      function_name="catalog_index")
    _reject_unexpected_arguments("catalog_index", legacy_kwargs)
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise StageError([{"campo": "offset", "problema": "use an integer greater than or equal to zero"}])
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_PAGE_SIZE:
        raise StageError([{"campo": "limit", "problema": f"use an integer between 1 and {MAX_PAGE_SIZE}"}])
    if query is not None and (not isinstance(query, str) or len(query) > 100):
        raise StageError([{"campo": "query", "problema": "use up to 100 characters"}])
    if family is not None and (not isinstance(family, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", family)):
        raise StageError([{"campo": "familia", "problema": "use a valid family identifier"}])

    catalog = _catalog if _catalog is not None else catalog_for_style(service, style_id, orientation)
    if (catalog.get("diseno") != DESIGN or catalog.get("estilo") != style_id
            or catalog.get("formato") != orientation or not isinstance(catalog.get("piezas"), list)):
        raise StageError([{"campo": "catalogo", "problema": "invalid public catalog"}])
    pieces = catalog["piezas"]
    if _allowed_types is not None:
        pieces = [piece for piece in pieces if piece["tipo"] in _allowed_types]
    if family:
        pieces = [piece for piece in pieces if piece["familia"] == family]
    if query:
        needle = query.casefold()
        pieces = [piece for piece in pieces if needle in (piece["tipo"] + " " + piece["para_que"]).casefold()]
    total = len(pieces)
    page = pieces[offset:offset + limit]
    next_offset = offset + len(page)
    return {
        "diseno": DESIGN,
        "estilo": catalog["estilo"],
        "estilo_revision": catalog["estilo_revision"],
        "formato": catalog["formato"],
        "total": total,
        "offset": offset,
        "limit": limit,
        "siguiente_offset": next_offset if next_offset < total else None,
        "piezas": [{key: piece[key] for key in ("tipo", "familia", "para_que")} for piece in page],
    }


def catalog_detail(service, style_id: str | object = _UNSET,
                   component_type: str | object = _UNSET,
                   orientation: str | object = _UNSET, *, _catalog: dict | None = None,
                   **legacy_kwargs) -> dict:
    """Entrega el esquema de una identidad canónica disponible para el estilo."""
    style_id = _resolve_legacy_argument(style_id, legacy_kwargs, "estilo", function_name="catalog_detail")
    component_type = _resolve_legacy_argument(component_type, legacy_kwargs, "tipo", function_name="catalog_detail")
    orientation = _resolve_legacy_argument(orientation, legacy_kwargs, "formato", default=FORMAT,
                                           function_name="catalog_detail")
    _reject_unexpected_arguments("catalog_detail", legacy_kwargs)
    if not isinstance(component_type, str) or not _IDENT.fullmatch(component_type):
        raise StageError([{"campo": "tipo", "problema": "use a canonical component identity"}])
    catalog = _catalog if _catalog is not None else catalog_for_style(service, style_id, orientation)
    if (catalog.get("diseno") != DESIGN or catalog.get("estilo") != style_id
            or catalog.get("formato") != orientation or not isinstance(catalog.get("piezas"), list)):
        raise StageError([{"campo": "catalogo", "problema": "invalid public catalog"}])
    piece = next((row for row in catalog["piezas"] if row["tipo"] == component_type), None)
    if piece is None:
        raise StageError([{"campo": "tipo", "problema": "component is unavailable for the style or format"}])
    return {
        "diseno": DESIGN,
        "estilo": catalog["estilo"],
        "estilo_revision": catalog["estilo_revision"],
        "formato": catalog["formato"],
        "pieza": piece,
    }


def component_map(catalog: dict) -> dict[str, dict]:
    """Índice validado para comprobar planes sin volver a consultar el motor."""
    pieces = catalog.get("piezas") if isinstance(catalog, dict) else None
    if not isinstance(pieces, list):
        raise StageError([{"campo": "catalogo", "problema": "invalid public catalog"}])
    out = {}
    for i, piece in enumerate(pieces):
        if not isinstance(piece, dict):
            raise StageError([{"campo": f"catalogo[{i}]", "problema": "invalid component"}])
        name = piece.get("tipo")
        if not isinstance(name, str) or not _IDENT.fullmatch(name) or name in out or not isinstance(piece.get("campos"), dict):
            raise StageError([{"campo": f"catalogo[{i}]", "problema": "component is duplicated or outside the selection"}])
        out[name] = piece
    return out


def validate_params(
    piece: dict,
    params: dict,
    field: str,
    media_files: Mapping[str, str] | None = None,
    places: Mapping[str, object] | None = None,
) -> dict:
    """Comprueba nombres/tipos/rangos y devuelve parámetros JSON seguros."""
    if not isinstance(params, dict):
        raise StageError([{"campo": field, "problema": "parameters must be an object"}])
    specs = piece["campos"]
    media_files = media_files or {}
    places = places or {}
    errors = []
    for key in params:
        if key not in specs:
            errors.append({"campo": f"{field}.{key}", "problema": "parameter is not available in the catalog"})
    clean = {}
    for key, value in params.items():
        spec = specs.get(key)
        if spec is None:
            continue
        kind = spec.get("tipo")
        if key == "medio_id":
            if not isinstance(value, str) or value not in media_files:
                errors.append({"campo": f"{field}.{key}", "problema": "select an available image ID"})
                continue
            clean["src"] = media_files[value]
            continue
        valid = (
            kind == "number" and isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
            or kind == "integer" and isinstance(value, int) and not isinstance(value, bool)
            or kind in {"string", "enum", "icon", "color"} and isinstance(value, str)
            or kind in {"boolean", "bool"} and isinstance(value, bool)
            or kind == "array" and isinstance(value, list)
            or kind == "object" and isinstance(value, dict)
            or kind == "place" and _valid_place(value, places)
            or kind == "dato" and isinstance(value, (str, int, float, bool, list, dict, type(None)))
        )
        if not valid:
            errors.append({"campo": f"{field}.{key}", "problema": f"a value of type {kind} is required"})
            continue
        options = spec.get("opciones")
        if options and value not in options:
            errors.append({"campo": f"{field}.{key}", "problema": "option is not included in the catalog"})
            continue
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if spec.get("min") is not None and value < spec["min"] or spec.get("max") is not None and value > spec["max"]:
                errors.append({"campo": f"{field}.{key}", "problema": "value is outside the catalog range"})
                continue
        try:
            _validate_json(value, f"{field}.{key}")
        except StageError as exc:
            errors.extend(exc.fields)
            continue
        clean[key] = value
    for key, spec in specs.items():
        if spec.get("requerido") and key not in params:
            errors.append({"campo": f"{field}.{key}", "problema": "field is required by the catalog"})
    if errors:
        raise StageError(errors[:30])
    return clean


def _valid_place(value, places: Mapping[str, object]) -> bool:
    if isinstance(value, str):
        return value in places
    return (
        isinstance(value, list)
        and len(value) == 2
        and all(isinstance(item, (int, float)) and not isinstance(item, bool) and math.isfinite(item) for item in value)
        and -180 <= value[0] <= 180
        and -90 <= value[1] <= 90
    )


def _validate_json(value, field: str, depth: int = 0):
    if depth > 5:
        raise StageError([{"campo": field, "problema": "structure is too deeply nested"}])
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise StageError([{"campo": field, "problema": "invalid number"}])
        return
    if isinstance(value, str):
        if len(value) > 800 or docs.INTERNAL.search(value) or _INTERNAL_VALUE.search(value):
            raise StageError([{"campo": field, "problema": "text is not allowed"}])
        return
    if isinstance(value, list) and len(value) <= 100:
        for item in value:
            _validate_json(item, field, depth + 1)
        return
    if isinstance(value, dict) and len(value) <= 100:
        for key, item in value.items():
            if not isinstance(key, str) or not _FIELD.fullmatch(key) or key in _RESERVED_PARAMS:
                raise StageError([{"campo": field, "problema": "parameter key is not allowed"}])
            _validate_json(item, f"{field}.{key}", depth + 1)
        return
    raise StageError([{"campo": field, "problema": "invalid JSON value or structure"}])

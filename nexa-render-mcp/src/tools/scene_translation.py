"""English v2 scene contracts for design-owned native scene plans.

This module translates only the structural keys accepted by the backend
backend design adapters. Field values (including text, IDs,
component types, enum choices, anchors, coordinates and native component
parameters) are opaque and are copied byte-for-byte at the JSON value level.
The adapters remain responsible for semantic validation of each scene.

The schema definitions mirror the input readers/validators in these adapters:
Atlas en Movimiento, Atlas Cinemático, Atlas noticiero, Mapas Satelitales,
Rough, Imperio and Cara a Cara. Unknown keys are retained as-is so the adapter can
reject them according to its current contract; known structural key collisions
are rejected here to avoid lossy translation.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import re
from typing import Any, Mapping


class SceneTranslationError(ValueError):
    """The scene cannot be translated reversibly using the known contract."""


@dataclass(frozen=True)
class _Object:
    fields: Mapping[str, str] = field(default_factory=dict)
    children: Mapping[str, "_Child"] = field(default_factory=dict)


@dataclass(frozen=True)
class _Array:
    item: "_Child"


@dataclass(frozen=True)
class _OpaqueObject:
    """An object whose keys/values belong to a native or user-defined domain."""


@dataclass(frozen=True)
class _OpaqueArray:
    """An array whose item contents belong to a native or user-defined domain."""


@dataclass(frozen=True)
class _DynamicMap:
    """A dictionary keyed by native IDs/parameter names, with known values."""
    value: "_Child"


@dataclass(frozen=True)
class _CinematicParameters:
    """Native parameter names with the adapter's explicit media/flag references."""


_Child = _Object | _Array | _OpaqueObject | _OpaqueArray | _DynamicMap | _CinematicParameters
_OPAQUE_OBJECT = _OpaqueObject()
_OPAQUE_ARRAY = _OpaqueArray()


def _obj(key_map: Mapping[str, str] | None = None, **children: _Child) -> _Object:
    return _Object(key_map or {}, children)


# Atlas en Movimiento. Camera coordinates/controls and every catalog-defined
# parameter are native contract fields and deliberately stay opaque.
_AEM_ITEM = _obj({
    "type": "tipo",
    "anchor": "ancla",
    "offset_seconds": "desfase_s",
    "duration_seconds": "duracion_s",
    "until": "hasta",
    "parameters": "parametros",
}, parameters=_OPAQUE_OBJECT)
_AEM_TEXT = _obj({
    "date": "fecha",
    "place": "lugar",
    "headline": "titular",
    "note": "nota",
    "jump": "salto",
})
_AEM_PLAN = _obj({
    "camera": "camara",
    "text": "texto",
    "components": "componentes",
    "media": "medios",
}, camera=_OPAQUE_OBJECT, text=_AEM_TEXT,
   components=_Array(_AEM_ITEM), media=_Array(_AEM_ITEM))
_AEM_SEGMENT = _obj({"id": "id", "plan": "plan"}, plan=_AEM_PLAN)
_ATLAS_EN_MOVIMIENTO = _obj(
    {"places": "lugares", "segments": "segmentos"},
    places=_OPAQUE_OBJECT, segments=_Array(_AEM_SEGMENT),
)


# Atlas Cinemático. Component parameter dictionaries are opaque because their
# allowed names come from the selected engine-owned component catalog.
_AC_PARAMETERS = _CinematicParameters()
_AC_CAMERA = _obj({
    "component": "componente", "anchor": "ancla", "parameters": "parametros",
    "duration": "duracion",
}, parameters=_AC_PARAMETERS)
_AC_PIECE = _obj({
    "component": "componente", "parameters": "parametros", "anchor": "ancla",
    "until": "hasta",
}, parameters=_AC_PARAMETERS)
_AC_SEGMENT = _obj({
    "id": "id", "camera": "camara", "pieces": "piezas",
}, camera=_Array(_AC_CAMERA), pieces=_Array(_AC_PIECE))
_AC_EVENT = _obj({"look": "look", "anchor": "ancla", "duration": "duracion"})
_AC_TRANSITION = _obj({"style": "estilo", "duration": "duracion"})
_AC_ANIMATION = _obj({
    "segment": "segmento", "piece": "pieza", "enter": "entrada", "exit": "salida",
    "until": "hasta",
}, enter=_AC_TRANSITION, exit=_AC_TRANSITION)
_AC_DATA = _obj({"id": "id", "fact_id": "fact_id"})
_AC_COMPONENT_BLOCK = _obj(
    {"component": "componente", "parameters": "parametros"},
    parameters=_AC_PARAMETERS,
)
_AC_CLOSING = _obj({
    "component": "componente", "title": "titulo", "duration": "duracion",
    "focus": "focus", "look": "look", "subtitle": "subtitulo",
})
_ATLAS_CINEMATICO = _obj({
    "places": "lugares", "regions": "regiones", "segments": "segmentos",
    "look_changes": "cambios_look", "animations": "animaciones", "data": "datos",
    "opening": "apertura", "captions": "subtitulos", "closing": "cierre",
}, places=_OPAQUE_OBJECT, regions=_OPAQUE_OBJECT,
   segments=_Array(_AC_SEGMENT), look_changes=_Array(_AC_EVENT),
   animations=_Array(_AC_ANIMATION), data=_Array(_AC_DATA),
   opening=_AC_COMPONENT_BLOCK, captions=_AC_COMPONENT_BLOCK, closing=_AC_CLOSING)


# Atlas noticiero. Piece fields other than `type` are flattened catalog-native
# component parameters. Camera keys and location/region registries are also
# opaque. Closing line objects carry display text and are retained verbatim.
_NEWS_PIECE = _obj({"type": "tipo"})
_NEWS_SEGMENT = _obj({
    "id": "id", "camera": "camara", "pieces": "piezas",
}, camera=_OPAQUE_ARRAY, pieces=_Array(_NEWS_PIECE))
_NEWS_CLOSING = _obj({"type": "tipo", "lines": "lineas", "meta": "meta"})
_ATLAS_NOTICIERO = _obj({
    "places": "lugares", "regions": "regiones", "closing": "cierre", "segments": "segmentos",
}, places=_OPAQUE_OBJECT, regions=_OPAQUE_OBJECT, closing=_NEWS_CLOSING,
   segments=_Array(_NEWS_SEGMENT))


# Mapas Satelitales. Only adapter-owned wrapper keys are translated. In
# particular, `fields` and `parameters` contain Showcase native component
# fields; place and region dictionaries use user/native IDs as their keys.
_MS_WRAPPER = _obj({"piece": "pieza", "parameters": "parametros"},
                   parameters=_OPAQUE_OBJECT)
_MS_CAMERA = _obj({"anchor": "ancla", "fields": "campos"}, fields=_OPAQUE_OBJECT)
_MS_LAYER = _obj({
    "piece": "pieza", "anchor": "ancla", "exit": "salida", "parameters": "parametros",
}, parameters=_OPAQUE_OBJECT)
_MS_SEGMENT = _obj({
    "id": "id", "camera": "camara", "layers": "capas",
}, camera=_Array(_MS_CAMERA), layers=_Array(_MS_LAYER))
_MAPAS_SATELITALES = _obj({
    "places": "lugares", "regions": "regiones", "satellites": "satelites",
    "windows": "ventanas", "intro": "intro", "captions": "captions", "segments": "segmentos",
}, places=_OPAQUE_OBJECT, regions=_OPAQUE_OBJECT,
   satellites=_Array(_MS_WRAPPER), windows=_MS_WRAPPER, intro=_MS_WRAPPER,
   captions=_MS_WRAPPER, segments=_Array(_MS_SEGMENT))


# Rough. The adapter's plan is a list of shots, while component parameter
# names/values come from rough_catalog and stay opaque.
_ROUGH_SHOT = _obj({
    "type": "tipo", "second": "segundo", "anchor": "ancla", "duration": "duracion",
    "until": "hasta", "layer": "capa", "parameters": "parametros", "shows": "muestra",
    "query": "busqueda", "media_review": "revision_medio", "relation": "relacion",
}, parameters=_OPAQUE_OBJECT)
_ROUGH = _obj({"shots": "planos"}, shots=_Array(_ROUGH_SHOT))


# Cara a Cara. The Pydantic adapter uses a strict three-list contract. IDs,
# enum values, time anchors and all user-written content are copied unchanged.
_CARA_SUBJECT = _obj({"id": "id", "title": "titulo", "media_id": "medio", "fit": "fit"})
_CARA_SHOT = _obj({
    "time": "t", "mode": "modo", "focus": "focus", "headline": "titular",
    "pose": "pose", "subjects": "sujetos",
}, subjects=_OPAQUE_ARRAY)
_CARA_SUPPORT = _obj({
    "subject": "sujeto", "media_id": "medio", "at": "at", "duration": "dur",
})
_CARA_A_CARA = _obj({
    "subjects": "sujetos", "shots": "planos", "supporting_media": "apoyos",
}, subjects=_Array(_CARA_SUBJECT), shots=_Array(_CARA_SHOT),
   supporting_media=_Array(_CARA_SUPPORT))


# The adapter `brief(..., "escenas")` responses do not carry a JSON Schema.
# These views translate only their explicitly identified envelope fields and
# sample plan. User-authored prose, component IDs, native field names/options,
# and catalog examples stay as supplied by the backend.
_AEM_PARAM_SPEC = _obj({
    "type": "tipo", "required": "requerido", "options": "opciones",
    "description": "descripcion", "min": "min", "max": "max",
})
_AEM_COMPONENT_META = _obj({
    "type": "tipo", "purpose": "para_que", "family": "familia", "fields": "campos",
}, fields=_DynamicMap(_AEM_PARAM_SPEC))
_AEM_STYLE_META = _obj({
    "id": "id", "name": "nombre", "idea": "idea", "revision": "revision",
    "format": "formato", "colors": "colores", "fonts": "fuentes",
}, colors=_OPAQUE_OBJECT, fonts=_OPAQUE_OBJECT)
_AEM_CONTEXT_SEGMENT = _obj({
    "segment_id": "segmento", "start_seconds": "inicio_s", "end_seconds": "fin_s",
    "script_text": "texto_guion", "transcript": "transcripcion",
})
_AEM_RULES = _obj({"ids": "ids", "visual_support": "apoyo_visual", "anchors": "anclas", "media": "medios"})
_AEM_LIMITS = _obj({
    "style": "estilo", "review_formats": "formatos_revision", "components": "piezas",
    "segments_and_voice": "segmentos_y_voz", "duration_seconds": "duracion_s",
    "available_images": "imagenes_disponibles", "scene_plan_example": "formato_del_plan",
    "rules": "reglas",
}, style=_AEM_STYLE_META, review_formats=_OPAQUE_ARRAY,
   components=_Array(_AEM_COMPONENT_META), segments_and_voice=_Array(_AEM_CONTEXT_SEGMENT),
   available_images=_OPAQUE_ARRAY, scene_plan_example=_ATLAS_EN_MOVIMIENTO, rules=_AEM_RULES)
_AEM_INSTRUCTION_CONTEXT = _obj({
    "segments": "segmentos", "duration_seconds": "duracion_s", "available_images": "imagenes_disponibles",
    "style": "estilo", "available_component_types": "tipos_disponibles",
}, segments=_Array(_AEM_CONTEXT_SEGMENT), available_images=_OPAQUE_ARRAY,
   style=_AEM_STYLE_META, available_component_types=_OPAQUE_ARRAY)


_AC_PARAM_SPEC = _obj({
    "type": "tipo", "required": "obligatorio", "values": "valores", "options": "opciones",
    "min": "min", "max": "max",
})
_AC_COMPONENT_META = _obj({
    "name": "nombre", "target": "destino", "summary": "resumen", "parameters": "parametros",
    "example": "ejemplo",
}, parameters=_DynamicMap(_AC_PARAM_SPEC))
_AC_STYLE_META = _obj({"id": "id", "name": "nombre"})
_AC_CONTEXT_SEGMENT = _obj({
    "segment_id": "segmento", "text": "texto", "fact_ids": "fact_ids",
    "visual_intent": "visual_intent", "transcript": "transcripcion",
    "start_seconds": "inicio_s", "end_seconds": "fin_s",
})
_AC_FIELD_DESCRIPTIONS = _obj({
    "anchor": "ancla", "component": "componente", "parameters": "parametros",
    "image": "imagen", "flag": "bandera", "data": "data",
})
_AC_LIMITS = _obj({
    "format": "formato", "selected_style_id": "estilo_elegido", "available_styles": "estilos_disponibles",
    "scene_plan": "plan", "components": "componentes", "available_media": "medios_disponibles",
    "fields": "campos",
}, available_styles=_Array(_AC_STYLE_META), scene_plan=_ATLAS_CINEMATICO,
   components=_Array(_AC_COMPONENT_META),
   fields=_AC_FIELD_DESCRIPTIONS)
_AC_INSTRUCTION_CONTEXT = _obj({
    "segments": "segmentos", "duration_seconds": "duracion_s",
    "closing_start_anchor": "ancla_inicio_cierre", "available_images": "imagenes_disponibles",
    "available_clips": "clips_disponibles", "style_id": "estilo", "voice_id": "voz",
}, segments=_Array(_AC_CONTEXT_SEGMENT), available_images=_OPAQUE_ARRAY,
   available_clips=_OPAQUE_ARRAY)


_NEWS_COMPONENT_META = _obj({
    "type": "tipo", "purpose": "para_que", "fields": "campos", "example": "ejemplo",
}, fields=_OPAQUE_OBJECT, example=_OPAQUE_OBJECT)
_NEWS_LIMITS = _obj({
    "scene_plan_example": "formato_del_plan", "common_fields": "campos_comunes",
    "components": "piezas", "camera_fields": "camara", "highlight_styles": "estilos_de_resaltado",
}, scene_plan_example=_ATLAS_NOTICIERO, common_fields=_OPAQUE_OBJECT,
   components=_Array(_NEWS_COMPONENT_META), camera_fields=_OPAQUE_ARRAY,
   highlight_styles=_OPAQUE_ARRAY)
_NEWS_CONTEXT_SEGMENT = _obj({
    "segment_id": "segmento", "start_seconds": "inicio_s", "end_seconds": "fin_s",
})
_NEWS_INSTRUCTION_CONTEXT = _obj({
    "segments": "segmentos", "duration_seconds": "duracion_s", "available_images": "imagenes_disponibles",
}, segments=_Array(_NEWS_CONTEXT_SEGMENT), available_images=_OPAQUE_ARRAY)


_MS_PARAM_SPEC = _obj({
    "type": "tipo", "required": "requerido", "default": "por_defecto", "options": "opciones",
    "minimum": "minimo", "maximum": "maximo", "description": "descripcion",
})
_MS_COMPONENT_META = _obj({
    "piece": "pieza", "name": "nombre", "purpose": "para_que", "tags": "etiquetas",
    "fields": "campos", "example": "ejemplo",
}, fields=_DynamicMap(_MS_PARAM_SPEC), example=_OPAQUE_OBJECT)
_MS_WINDOWS_LIMITS = _obj({
    "max": "max", "duration_seconds": "duracion_s", "type": "tipo", "aspects": "proporciones",
})
_MS_SATELLITE_LIMITS = _obj({
    "max": "max", "bounds_order": "orden_bounds", "longitude_range": "rango_longitud",
    "latitude_range": "rango_latitud",
})
_MS_CONTEXT_SEGMENT = _obj({
    "segment_id": "segmento", "text": "texto", "start_seconds": "inicio_s", "end_seconds": "fin_s",
})
_MS_RULES = _obj({"anchors": "anclas", "camera": "camara", "media": "medios"})
_MS_LIMITS = _obj({
    "style": "estilo", "components": "piezas", "windows": "ventanas", "satellites": "satelites",
    "scene_plan": "plan", "rules": "reglas",
}, components=_Array(_MS_COMPONENT_META), windows=_MS_WINDOWS_LIMITS,
   satellites=_MS_SATELLITE_LIMITS, scene_plan=_MAPAS_SATELITALES, rules=_MS_RULES)
_MS_INSTRUCTION_CONTEXT = _obj({
    "transcript": "transcripcion", "duration_seconds": "duracion_s", "available_images": "imagenes_disponibles",
}, transcript=_Array(_MS_CONTEXT_SEGMENT), available_images=_OPAQUE_ARRAY)


_ROUGH_PARAM_SPEC = _obj({
    "type": "type", "required": "required", "options": "options", "min": "min", "max": "max",
    "description": "descripcion",
})
_ROUGH_COMPONENT_META = _obj({
    "type": "tipo", "description": "descripcion", "parameters": "parametros", "example": "ejemplo",
    "is_domain_specific": "especifica", "specific_requirements": "requisitos_especificos",
}, parameters=_DynamicMap(_ROUGH_PARAM_SPEC), example=_OPAQUE_OBJECT,
   specific_requirements=_OPAQUE_OBJECT)
_ROUGH_LIMITS = _obj({
    "components": "piezas", "scene_plan_example": "formato", "rules": "reglas",
}, components=_Array(_ROUGH_COMPONENT_META), scene_plan_example=_ROUGH, rules=_obj({
    "duration_or_until": "duracion_o_hasta", "second_or_anchor": "segundo_o_ancla",
    "minimum_relation_characters": "relacion_min_caracteres",
}))
_TITANES_LAYER = _obj({
    "id": "id", "type": "tipo", "poses": "poses", "anchors": "anclas",
    "color_zones": "zonas", "animations": "animaciones", "usage": "uso",
    "license": "licencia",
}, poses=_OPAQUE_ARRAY, anchors=_OPAQUE_ARRAY, color_zones=_OPAQUE_ARRAY, animations=_OPAQUE_ARRAY)
_TITANES_LIMITS = _obj(
    {**_ROUGH_LIMITS.fields, "approved_layers": "capas_aprobadas"},
    **{**_ROUGH_LIMITS.children, "approved_layers": _Array(_TITANES_LAYER)},
)
_ROUGH_CONTEXT_SEGMENT = _obj({
    "segment_id": "segmento", "script_text": "texto_guion", "transcript": "transcripcion",
    "start_seconds": "inicio_s", "end_seconds": "fin_s",
})
_ROUGH_INSTRUCTION_CONTEXT = _obj({
    "segments": "segmentos", "duration_seconds": "duracion_s", "final_question": "pregunta_final",
    "closing_start_anchor": "ancla_inicio_cierre", "available_images": "imagenes_disponibles",
    "available_clips": "clips_disponibles",
}, segments=_Array(_ROUGH_CONTEXT_SEGMENT), available_images=_OPAQUE_ARRAY,
   available_clips=_OPAQUE_ARRAY)


_CARA_LIMITS = _obj({
    "minimum_shots": "planos_min", "mode": "modo", "focus": "focus", "poses": "poses",
    "headline": "titular", "fit": "fit", "scene_plan_example": "ejemplo",
}, mode=_OPAQUE_ARRAY, focus=_OPAQUE_ARRAY, poses=_OPAQUE_ARRAY, fit=_OPAQUE_ARRAY,
   scene_plan_example=_CARA_A_CARA)
_CARA_CONTEXT_SEGMENT = _obj({
    "segment_id": "segmento", "start_seconds": "inicio_s", "end_seconds": "fin_s", "text": "texto",
})
_CARA_INSTRUCTION_CONTEXT = _obj({
    "transcript": "transcripcion", "duration_seconds": "duracion_s", "available_images": "imagenes_disponibles",
}, transcript=_Array(_CARA_CONTEXT_SEGMENT), available_images=_OPAQUE_ARRAY)


_LIMITS_SCHEMAS: dict[str, _Object] = {
    "promo-silhouette": _obj(), "sovereign-reel": _obj(), "vida-en-escena": _obj(), "frontline-briefing": _obj(),
    "atlas-en-movimiento": _AEM_LIMITS, "atlas_en_movimiento": _AEM_LIMITS,
    "atlas-cinematico": _AC_LIMITS, "atlas_cinematico": _AC_LIMITS,
    "noticiero": _NEWS_LIMITS, "sandbox-a476d9552a6cf43f01c78eb8": _NEWS_LIMITS,
    "mapas-satelitales": _MS_LIMITS, "mapas_satelitales": _MS_LIMITS,
    "atlas": _ROUGH_LIMITS,
    "rough": _ROUGH_LIMITS,
    "imperio": _ROUGH_LIMITS,
    "titanes": _TITANES_LIMITS,
    "binary": _ROUGH_LIMITS,
    "acuarela": _ROUGH_LIMITS,
    "carta": _ROUGH_LIMITS,
    "collage": _ROUGH_LIMITS,
    "memorias": _ROUGH_LIMITS,
    "pelicula": _ROUGH_LIMITS,
    "periodico": _ROUGH_LIMITS,
    "pop": _ROUGH_LIMITS,
    "cronica": _ROUGH_LIMITS,
    "enmienda": _ROUGH_LIMITS,
    "grunge": _ROUGH_LIMITS,
    "cara-a-cara": _CARA_LIMITS, "cara_a_cara": _CARA_LIMITS,
}
_CONTEXT_SCHEMAS: dict[str, _Object] = {
    "promo-silhouette": _obj(), "sovereign-reel": _obj(), "vida-en-escena": _obj(), "frontline-briefing": _obj(),
    "atlas-en-movimiento": _AEM_INSTRUCTION_CONTEXT, "atlas_en_movimiento": _AEM_INSTRUCTION_CONTEXT,
    "atlas-cinematico": _AC_INSTRUCTION_CONTEXT, "atlas_cinematico": _AC_INSTRUCTION_CONTEXT,
    "noticiero": _NEWS_INSTRUCTION_CONTEXT, "sandbox-a476d9552a6cf43f01c78eb8": _NEWS_INSTRUCTION_CONTEXT,
    "mapas-satelitales": _MS_INSTRUCTION_CONTEXT, "mapas_satelitales": _MS_INSTRUCTION_CONTEXT,
    "atlas": _ROUGH_INSTRUCTION_CONTEXT,
    "rough": _ROUGH_INSTRUCTION_CONTEXT,
    "imperio": _ROUGH_INSTRUCTION_CONTEXT,
    "titanes": _ROUGH_INSTRUCTION_CONTEXT,
    "binary": _ROUGH_INSTRUCTION_CONTEXT,
    "acuarela": _ROUGH_INSTRUCTION_CONTEXT,
    "carta": _ROUGH_INSTRUCTION_CONTEXT,
    "collage": _ROUGH_INSTRUCTION_CONTEXT,
    "memorias": _ROUGH_INSTRUCTION_CONTEXT,
    "pelicula": _ROUGH_INSTRUCTION_CONTEXT,
    "periodico": _ROUGH_INSTRUCTION_CONTEXT,
    "pop": _ROUGH_INSTRUCTION_CONTEXT,
    "cronica": _ROUGH_INSTRUCTION_CONTEXT,
    "enmienda": _ROUGH_INSTRUCTION_CONTEXT,
    "grunge": _ROUGH_INSTRUCTION_CONTEXT,
    "cara-a-cara": _CARA_INSTRUCTION_CONTEXT, "cara_a_cara": _CARA_INSTRUCTION_CONTEXT,
}


_DESIGNS: dict[str, _Object] = {
    "promo-silhouette": _obj(), "sovereign-reel": _obj(), "vida-en-escena": _obj(), "frontline-briefing": _obj(),
    # NodeAtlas designs
    "noticiero": _ATLAS_NOTICIERO,
    "sandbox-a476d9552a6cf43f01c78eb8": _ATLAS_NOTICIERO,
    "atlas-en-movimiento": _ATLAS_EN_MOVIMIENTO,
    "atlas_en_movimiento": _ATLAS_EN_MOVIMIENTO,
    "mapas-satelitales": _MAPAS_SATELITALES,
    "mapas_satelitales": _MAPAS_SATELITALES,
    "atlas-cinematico": _ATLAS_CINEMATICO,
    "atlas_cinematico": _ATLAS_CINEMATICO,
    # Other enabled adapters whose complete scene contracts were inspected.
    "atlas": _ROUGH,
    "rough": _ROUGH,
    "imperio": _ROUGH,
    "titanes": _ROUGH,
    "binary": _ROUGH,
    "acuarela": _ROUGH,
    "carta": _ROUGH,
    "collage": _ROUGH,
    "memorias": _ROUGH,
    "pelicula": _ROUGH,
    "periodico": _ROUGH,
    "pop": _ROUGH,
    "cronica": _ROUGH,
    "enmienda": _ROUGH,
    "grunge": _ROUGH,
    "cara-a-cara": _CARA_A_CARA,
    "cara_a_cara": _CARA_A_CARA,
}


def supports_scene_translation(design_id: str) -> bool:
    """Return whether this module has an explicit adapter-owned scene schema."""
    return isinstance(design_id, str) and design_id in _DESIGNS


def translate_scene_error_path(design_id: str, path: str) -> str:
    """Translate adapter-owned path segments while leaving native parameters and IDs unchanged."""
    spec = _DESIGNS.get(design_id) if isinstance(design_id, str) else None
    if spec is None or not isinstance(path, str):
        raise SceneTranslationError("Unknown design or invalid error path.")
    parts = re.split(r"(\[[0-9]+\]|\.)", path)
    translated = []
    first = True
    for part in parts:
        if not part or part == ".":
            translated.append(part)
            continue
        if part.startswith("["):
            if isinstance(spec, _Array):
                spec = spec.item
            else:
                spec = _OPAQUE_OBJECT
            translated.append(part)
            continue
        if first and part == "escenas":
            translated.append("scenes")
            first = False
            continue
        first = False
        if isinstance(spec, _Array) and part.isdecimal():
            translated.append(part)
            spec = spec.item
        elif isinstance(spec, _DynamicMap):
            translated.append(part)
            spec = spec.value
        elif isinstance(spec, _Object):
            reverse = {wire: public for public, wire in spec.fields.items()}
            public = reverse.get(part)
            translated.append(public if public is not None else part)
            spec = spec.children.get(public, _OPAQUE_OBJECT) if public is not None else _OPAQUE_OBJECT
        else:
            translated.append(part)
            spec = _OPAQUE_OBJECT
    return "".join(translated)


def translate_scene_to_backend(design_id: str, scene: dict[str, Any]) -> dict[str, Any]:
    """Translate v2 English structural keys into the backend adapter's keys.

    This does not translate display text, IDs, enum values, catalog component
    parameter names, arbitrary native values, or unknown extension keys.
    """
    return _translate(design_id, scene, to_backend=True)


def translate_scene_from_backend(design_id: str, scene: dict[str, Any]) -> dict[str, Any]:
    """Translate known backend structural keys back to English v2 keys."""
    return _translate(design_id, scene, to_backend=False)


def translate_scene_limits_from_backend(design_id: str, limits: dict[str, Any]) -> dict[str, Any]:
    """Translate known structured keys in the scene-stage `limits` response.

    The backend provides examples/catalogs rather than formal JSON Schema.
    This function translates the example plan and adapter-owned envelopes;
    free-form descriptions, IDs, enum values, native field names and component
    examples are preserved exactly.
    """
    schema = _LIMITS_SCHEMAS.get(design_id) if isinstance(design_id, str) else None
    if schema is None:
        raise SceneTranslationError(f"No explicit scene limits contract for design {design_id!r}.")
    if not isinstance(limits, dict):
        raise SceneTranslationError("Scene limits must be a JSON object.")
    return _translate_value(limits, schema, to_backend=False, path="limits")


def translate_scene_instructions_from_backend(design_id: str, response: dict[str, Any]) -> dict[str, Any]:
    """Translate nested scene guidance before the shared response-envelope step.

    The backend's Spanish prose in `instrucciones` is intentionally left as
    supplied. Example and scene-context fields with an explicit adapter
    contract are translated. The top-level backend envelope keys (including
    `limites`, context names and private `_design_key`) remain unchanged so the
    existing shared response translator can process them afterward.
    """
    limits_schema = _LIMITS_SCHEMAS.get(design_id) if isinstance(design_id, str) else None
    context_schema = _CONTEXT_SCHEMAS.get(design_id) if isinstance(design_id, str) else None
    if limits_schema is None or context_schema is None:
        raise SceneTranslationError(f"No explicit scene instructions contract for design {design_id!r}.")
    if not isinstance(response, dict):
        raise SceneTranslationError("Scene instructions response must be a JSON object.")
    translated = deepcopy(response)
    if "limites" in response:
        translated["limites"] = _translate_value(
            response["limites"], limits_schema, to_backend=False, path="instructions.limites"
        )
    for english_key, backend_key in context_schema.fields.items():
        if backend_key not in response:
            continue
        child_schema = context_schema.children.get(english_key)
        if child_schema is not None:
            translated[backend_key] = _translate_value(
                response[backend_key], child_schema, to_backend=False,
                path=f"instructions.{backend_key}",
            )
    return translated


def _translate(design_id: str, scene: dict[str, Any], *, to_backend: bool) -> dict[str, Any]:
    schema = _DESIGNS.get(design_id) if isinstance(design_id, str) else None
    if schema is None:
        raise SceneTranslationError(f"No explicit scene translation contract for design {design_id!r}.")
    if not isinstance(scene, dict):
        raise SceneTranslationError("A scene contract must be a JSON object.")
    try:
        return _translate_value(scene, schema, to_backend=to_backend, path="scenes")
    except SceneTranslationError:
        raise


def _translate_value(value: Any, spec: _Child, *, to_backend: bool, path: str) -> Any:
    # Several adapters treat an omitted optional scene block and an explicit
    # null as equivalent. Preserve that distinction for their own validators.
    if value is None:
        return None
    if isinstance(spec, _OpaqueObject):
        if not isinstance(value, dict):
            raise SceneTranslationError(f"{path} must be an object.")
        return deepcopy(value)
    if isinstance(spec, _OpaqueArray):
        if not isinstance(value, list):
            raise SceneTranslationError(f"{path} must be an array.")
        return deepcopy(value)
    if isinstance(spec, _CinematicParameters):
        if not isinstance(value, dict):
            raise SceneTranslationError(f"{path} must be an object.")
        wrappers = {"media": "medio", "flag": "bandera"}
        if not to_backend:
            wrappers = {wire: public for public, wire in wrappers.items()}
        translated = {}
        for key, item in value.items():
            if isinstance(item, dict) and len(item) == 1:
                wrapper, content = next(iter(item.items()))
                if wrapper in wrappers:
                    translated[key] = {wrappers[wrapper]: deepcopy(content)}
                    continue
            translated[key] = deepcopy(item)
        return translated
    if isinstance(spec, _Array):
        if not isinstance(value, list):
            raise SceneTranslationError(f"{path} must be an array.")
        return [
            _translate_value(item, spec.item, to_backend=to_backend, path=f"{path}[{index}]")
            for index, item in enumerate(value)
        ]
    if isinstance(spec, _DynamicMap):
        if not isinstance(value, dict):
            raise SceneTranslationError(f"{path} must be an object.")
        translated = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise SceneTranslationError(f"{path} contains a non-string key.")
            translated[key] = _translate_value(
                item, spec.value, to_backend=to_backend, path=f"{path}.{key}"
            )
        return translated
    if not isinstance(value, dict):
        raise SceneTranslationError(f"{path} must be an object.")

    forward = dict(spec.fields)
    reverse = {wire: public for public, wire in forward.items()}
    key_map = forward if to_backend else reverse
    translated: dict[str, Any] = {}
    for source_key, child in value.items():
        if not isinstance(source_key, str):
            raise SceneTranslationError(f"{path} contains a non-string field name.")
        dest_key = key_map.get(source_key, source_key)
        canonical_key = source_key if to_backend else reverse.get(source_key, source_key)
        if dest_key in translated:
            raise SceneTranslationError(f"{path} has colliding fields after translation: {dest_key!r}.")
        child_spec = spec.children.get(canonical_key)
        if child_spec is None:
            translated[dest_key] = deepcopy(child)
        else:
            translated[dest_key] = _translate_value(
                child, child_spec, to_backend=to_backend, path=f"{path}.{source_key}"
            )
    return translated

"""Additive English public contract, version 2.

The backend and legacy MCP wire format stay Spanish. Known design-specific
scene structures are translated explicitly; native parameters and editorial
content remain in the format defined by each design.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
from typing import Annotated, Literal, get_args, get_origin

from pydantic import BaseModel, Field, ValidationError

from mcp.server.fastmcp import Image

from ..context import RequestContext
from ..gateway.backend_client import EDITION_LOCALES
from ..schemas.stages import Clip as BackendClip
from ..schemas.stages import FinalPublication as BackendFinalPublication
from ..schemas.stages import MediaImage as BackendMediaImage
from ..schemas.stages import ScriptPublication as BackendScriptPublication
from ..schemas.stages import Segment as BackendSegment
from ..schemas.stages import Source as BackendSource
from ..schemas.v2 import Clip, FinalPublication, MediaImage, ScriptPublication, Segment, Source
from ..security.error_mask import ApiError, masked_v2, v2_error_field_path
from ..security.leak_scan import leaks
from ..security.validators import alias_ok, text_ok
from ..store.uploads import UploadError
from .admission import create_owned_job
from .atlas_catalog import component_detail, search_components
from .scene_translation import (
    SceneTranslationError, supports_scene_translation,
    translate_scene_error_path, translate_scene_instructions_from_backend, translate_scene_to_backend,
)

log = logging.getLogger("nexa_render_mcp")
_READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_WRITE = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}
_PRIVATE_ID_FIELDS = {"video_id", "production_id", "_design_key", "_category_key"}
_UPLOADED_BYTES_PER_CALL = 40 * 1024 * 1024

_FIELD_NAMES = {
    "job_id": "job_id",
    "categoria_id": "category_id",
    "diseno_id": "design_id",
    "personaje_id": "character_id",
    "tema": "topic",
    "detalles": "details",
    "duracion_min": "duration_minutes",
    "estilo": "style_id",
    "estilo_revision": "style_revision",
    "voz": "voice_id",
    "categoria": "category",
    "diseno": "design",
    "personaje": "character",
    "nombre": "name",
    "descripcion": "description",
    "formato": "format",
    "requiere_personaje": "requires_character",
    "duracion": "duration",
    "duracion_s": "duration_seconds",
    "personajes": "characters",
    "estilos": "styles",
    "estilo_predeterminado": "default_style_id",
    "voces": "voices",
    "voz_predeterminada": "default_voice_id",
    "duraciones_min": "duration_options",
    "categorias": "categories",
    "disenos": "designs",
    "siguiente": "next_tool",
    "estado": "state",
    "etapa": "stage",
    "mensaje": "message",
    "instrucciones": "design_instructions",
    "esquema": "design_schema",
    "contexto": "design_context",
    "limites": "limits",
    "error": "error",
    "errores": "errors",
    "ubicaciones": "locations",
    "campo": "field",
    "problema": "issue",
    "motivo": "reason",
    "resultado": "result",
    "ubicacion": "location",
    "listo_para_grabar": "ready_to_record",
    "grabado": "recorded",
    "avance": "progress",
    "progreso": "progress",
    "guardadas": "saved_images",
    "clips_guardados": "saved_clips",
    "total_imagenes": "total_images",
    "total_clips": "total_clips",
    "rechazadas": "rejected",
    "resultado_medios": "media_result",
    "planos": "shot_count",
    "fuentes": "sources",
    "segmentos": "segments",
    "imagenes": "images",
    "imagenes_disponibles": "available_images",
    "clips_disponibles": "available_clips",
    "pregunta_final": "final_question",
    "ancla_inicio_cierre": "closing_start_anchor",
    "tipos_disponibles": "available_component_types",
    "transcripcion": "transcript",
    "clips": "clips",
    "escenas": "scene_contract",
    "publicacion": "publication",
    "muestra": "subject",
    "licencia": "license",
    "credito": "credit",
    "titulo": "title",
    "fecha": "date",
    "actuacion": "act",
    "tono": "tone",
    "intensidad": "intensity",
    "pregunta_en_pantalla": "on_screen_question",
    "nota_de_entrega": "delivery_note",
    "capitulo": "chapter",
    "hechos": "fact_ids",
    "intencion_visual": "visual_intent",
    "afirmaciones": "claim_ids",
    "bucle": "loop",
    "familia": "family",
    "para_que": "purpose",
    "campos": "fields",
    "requerido": "required",
    "opciones": "options",
    "formatos": "formats",
    "total": "total",
    "offset": "offset",
    "limit": "limit",
    "siguiente_offset": "next_offset",
    "piezas": "components",
    "contratos_por_formato": "contracts_by_format",
    "tipo": "type",
    "workflow": "workflow",
    "revision": "revision",
    "human_approval_required": "human_approval_required",
    "thumbnails": "thumbnails",
}

_NEXT_TOOLS = {
    "listar_categorias": "v2_list_categories",
    "listar_disenos": "v2_list_designs",
    "crear_video": "v2_create_video",
    "ver_instrucciones": "v2_get_stage_instructions",
    "entregar_direccion": "v2_submit_direction",
    "entregar_investigacion": "v2_submit_research",
    "entregar_guion": "v2_submit_script",
    "entregar_medios": "v2_submit_media",
    "entregar_escenas": "v2_submit_scenes",
    "entregar_publicacion": "v2_submit_publication",
    "entregar_revision": "v2_submit_review",
    "ver_recetas": "v2_get_recipe_sheet",
    "ver_hojas_revision": "v2_get_review_sheet",
    "ver_musica": "v2_get_music_track",
    "entregar_editorial_motion": "v2_submit_motion_publication",
    "consultar_trabajo": "v2_get_job_status",
    "reintentar_trabajo": "v2_retry_job",
    "resultado": "v2_get_result",
    "ver_avance": "v2_get_progress",
}

_STAGES = {
    "direccion": "direction",
    "investigacion": "research",
    "guion": "script",
    "medios": "media",
    "escenas": "scenes",
    "publicacion": "publication",
    "voz": "voice",
    "transcripcion": "transcription",
    "revision": "review",
    "miniaturas": "thumbnails",
    "listo": "ready",
}
_LOOPS_TO_BACKEND = {"open": "abre", "close": "cierra", "none": "ninguno"}
_LOOPS_FROM_BACKEND = {value: key for key, value in _LOOPS_TO_BACKEND.items()}
_VERDICTS_TO_BACKEND = {"selected": "elegida", "rejected": "descartada"}
_VERDICTS_FROM_BACKEND = {value: key for key, value in _VERDICTS_TO_BACKEND.items()}


def _catalog_character(item: dict) -> dict:
    return {
        "character_id": item["personaje_id"],
        "name": item["nombre"],
        "theme": item["tema"],
    }


def _duration_info(value):
    if not isinstance(value, dict):
        return value
    names = {"prueba_corta_min": "short_test_minutes", "normal_min": "standard_minutes",
             "fija_s": "fixed_seconds", "nota": "note"}
    result = {}
    for key, item in value.items():
        name = names.get(key, key)
        if name in result:
            raise ApiError("ERR_UNAVAILABLE")
        result[name] = item
    return result


def _catalog_design(item: dict) -> dict:
    result = {
        "design_id": item["diseno_id"],
        "name": item["nombre"],
        "description": item["descripcion"],
        "format": item["formato"],
        "requires_character": item["requiere_personaje"],
        "duration": _duration_info(item.get("duracion")),
        "characters": [_catalog_character(character) for character in item["personajes"]],
    }
    if "languages" in item:
        result["languages"] = item["languages"]
    if "estilos" in item:
        result["styles"] = [
            {key: style[source] for source, key in (("id", "id"), ("nombre", "name"), ("descripcion", "description")) if source in style}
            for style in item["estilos"]
        ]
    if "estilo_predeterminado" in item:
        result["default_style_id"] = item["estilo_predeterminado"]
    if "voces" in item:
        result["voices"] = [
            {key: voice[source] for source, key in (("id", "id"), ("nombre", "name"), ("descripcion", "description")) if source in voice}
            for voice in item["voces"]
        ]
    if "voz_predeterminada" in item:
        result["default_voice_id"] = item["voz_predeterminada"]
    return result


def _to_backend_segment(item: Segment) -> dict:
    data = item.model_dump(exclude_none=True)
    if "loop" in data:
        data["loop"] = _LOOPS_TO_BACKEND[data["loop"]]
    return BackendSegment.model_validate(data).model_dump(exclude_none=True, by_alias=True)


def _to_backend_source(item: Source) -> dict:
    return BackendSource.model_validate(item.model_dump()).model_dump(by_alias=True)


def _to_backend_image(item: MediaImage, data: bytes | None = None) -> dict:
    values = item.model_dump(exclude={"upload_id", "generated"})
    if data is not None:
        values.update(url=None, data_base64=base64.b64encode(data).decode("ascii"), generated=item.generated)
    return BackendMediaImage.model_validate(values).model_dump(by_alias=True)


def _to_backend_clip(item: Clip) -> dict:
    return BackendClip.model_validate(item.model_dump()).model_dump(by_alias=True)


def _translate_review_enums(value: dict) -> dict:
    for thumbnail_key in ("text_image", "tabloid"):
        thumbnail = value.get("thumbnail", {}).get(thumbnail_key) if "thumbnail" in value else None
        if isinstance(thumbnail, dict):
            for review in thumbnail.get("review", []):
                if isinstance(review, dict) and review.get("verdict") in _VERDICTS_TO_BACKEND:
                    review["verdict"] = _VERDICTS_TO_BACKEND[review["verdict"]]
    return value


def _to_backend_final_publication(item: FinalPublication) -> dict:
    data = _translate_review_enums(item.model_dump(exclude_none=True))
    return BackendFinalPublication.model_validate(data).model_dump(by_alias=True, exclude_none=True)


def _from_backend_segment(item: dict) -> dict:
    value = BackendSegment.model_validate(item).model_dump(exclude_none=True)
    if "loop" in value:
        value["loop"] = _LOOPS_FROM_BACKEND.get(value["loop"], value["loop"])
    return value


def _from_backend_publication(item: dict) -> dict:
    value = BackendFinalPublication.model_validate(item).model_dump(by_alias=False, exclude_none=True)
    for thumbnail_key in ("text_image", "tabloid"):
        thumbnail = value.get("thumbnail", {}).get(thumbnail_key)
        if isinstance(thumbnail, dict):
            for review in thumbnail.get("review", []):
                if isinstance(review, dict):
                    review["verdict"] = _VERDICTS_FROM_BACKEND.get(review.get("verdict"), review.get("verdict"))
    return value


def _publication_example_from_backend(value, annotation=BackendFinalPublication):
    """Translate example structure without validating illustrative placeholder values."""
    origin = get_origin(annotation)
    arguments = get_args(annotation)
    if isinstance(value, list) and origin is list and arguments:
        return [_publication_example_from_backend(item, arguments[0]) for item in value]
    if not isinstance(value, dict):
        return value
    candidates = (annotation, *arguments)
    model = next((candidate for candidate in candidates
                  if isinstance(candidate, type) and issubclass(candidate, BaseModel)), None)
    if model is None:
        return value
    fields = {field.alias or name: (name, field.annotation) for name, field in model.model_fields.items()}
    result = {}
    for key, item in value.items():
        target, child_type = fields.get(key, (key, None))
        if target in result:
            raise ApiError("ERR_UNAVAILABLE")
        if model.__name__ == "ImageReview" and target == "verdict" and isinstance(item, str):
            item = _VERDICTS_FROM_BACKEND.get(item, item)
        result[target] = _publication_example_from_backend(item, child_type) if child_type else item
    return result


def _publication_context_from_backend(context: dict) -> dict:
    """Translate the publication envelope while keeping native component parameters opaque."""
    fields = {
        "categoria": "category", "reglas": "rules", "miniaturas": "thumbnail_components",
        "medios": "media", "segmentos": "segments", "ejemplo": "example",
        "pregunta_final": "final_question", "comentario_repite_pregunta": "pinned_comment_repeats_question",
    }
    component_fields = {"opcion": "option", "componente": "component", "nombre": "name",
                        "resumen": "summary", "uso": "usage", "parametros": "parameters", "ejemplo": "example"}
    segment_fields = {"segmento": "segment_id", "inicio_s": "start_seconds", "texto": "text"}
    media_fields = {"muestra": "subject", "credito": "credit", "licencia": "license"}
    rule_groups = {"titulos": "titles", "miniaturas": "thumbnails", "descripcion": "description",
                   "plataformas": "platforms", "etiquetas": "tags", "comentario_fijado": "pinned_comment",
                   "agradecimiento": "thanks"}
    rule_fields = {
        "estrategia": "strategy", "cantidad": "count", "maximo_caracteres": "max_characters",
        "emociones_distintas": "distinct_emotions", "ganchos": "hooks", "filtro": "filter",
        "solo_texto": "text_only", "con_imagen": "with_image", "criterios_imagen": "image_criteria",
        "no_repetir_del_titular_de_pareja": "no_shared_words_with_paired_title",
        "capitulos_minimo": "minimum_chapters", "separacion_minima_segundos": "minimum_gap_seconds",
        "facebook_primera_linea_maximo": "facebook_first_line_max", "tiktok_maximo": "tiktok_max",
        "hashtags_prohibidos": "forbidden_hashtags", "youtube_tags_maximo_caracteres": "youtube_tag_max_characters",
        "hashtags_obligatorios": "required_hashtags", "hashtags_youtube": "youtube_hashtags",
        "apertura": "opener", "preguntas": "questions", "aperturas_prohibidas": "forbidden_openers",
        "tono": "tone", "variantes": "variants",
    }
    thumbnail_rule_fields = {"palabras": "words", "renglones": "lines", "maximo_por_renglon": "max_per_line"}

    def rename(item: dict, names: dict[str, str]) -> dict:
        result = {}
        for key, value in item.items():
            target = names.get(key, key)
            if target in result:
                raise ApiError("ERR_UNAVAILABLE")
            result[target] = value
        return result

    result = rename(context, fields)
    if isinstance(result.get("rules"), dict):
        rules = rename(result["rules"], rule_groups)
        for key, value in rules.items():
            if key in rule_groups.values() and isinstance(value, dict):
                rules[key] = rename(value, rule_fields)
        if isinstance(rules.get("titles"), dict) and isinstance(rules["titles"].get("hooks"), list):
            hook_fields = {"numero": "number", "nombre": "name", "emocion": "emotion", "plantilla": "template"}
            rules["titles"]["hooks"] = [rename(item, hook_fields) if isinstance(item, dict) else item
                                        for item in rules["titles"]["hooks"]]
        if isinstance(rules.get("thumbnails"), dict):
            for key in ("text_only", "with_image"):
                value = rules["thumbnails"].get(key)
                if isinstance(value, dict):
                    rules["thumbnails"][key] = rename(value, thumbnail_rule_fields)
        result["rules"] = rules
    for key, names in (("thumbnail_components", component_fields), ("segments", segment_fields), ("media", media_fields)):
        if isinstance(result.get(key), list):
            result[key] = [rename(item, names) if isinstance(item, dict) else item for item in result[key]]
    if isinstance(result.get("example"), dict):
        result["example"] = _publication_example_from_backend(result["example"])
    if isinstance(result.get("thumbnail_library"), dict):
        result["thumbnail_library"] = {
            **result["thumbnail_library"],
            "tool": "v2_list_thumbnail_recipes",
            "detail_tool": "v2_get_thumbnail_recipe",
        }
    return result


def _from_backend_known_value(key: str, value):
    """Translate fields governed by shared typed schemas; leave design blobs untouched."""
    try:
        if key == "sources" and isinstance(value, list):
            return [BackendSource.model_validate(item).model_dump(exclude_none=True) for item in value]
        if key == "segments" and isinstance(value, list):
            return [_from_backend_segment(item) for item in value]
        if key == "images" and isinstance(value, list):
            return [BackendMediaImage.model_validate(item).model_dump(exclude_none=True) for item in value]
        if key == "clips" and isinstance(value, list):
            return [BackendClip.model_validate(item).model_dump(exclude_none=True) for item in value]
        if key == "publication" and isinstance(value, dict):
            if "titulos" in value or "miniatura" in value:
                return _from_backend_publication(value)
            return BackendScriptPublication.model_validate(value).model_dump(exclude_none=True)
    except (ValidationError, TypeError, ValueError):
        # Preserve backend extensions rather than dropping or partially rewriting them.
        return value
    return value


def _field_errors_to_english(value):
    if not isinstance(value, list):
        return value
    translated = []
    for field_error in value:
        if not isinstance(field_error, dict):
            translated.append(field_error)
            continue
        error = {}
        for key, item in field_error.items():
            target = _FIELD_NAMES.get(key, key)
            if key == "campo" and isinstance(item, str):
                item = v2_error_field_path(item)
            error[target] = item
        translated.append(error)
    return translated


def _scene_field_errors(design_key: str, fields: list) -> list:
    """Preserve native field names while translating design-owned scene error paths."""
    result = []
    for item in fields:
        if not isinstance(item, dict) or not isinstance(item.get("campo"), str):
            result.append(item)
            continue
        if "field" in item:
            raise ApiError("ERR_UNAVAILABLE")
        translated = {key: value for key, value in item.items() if key != "campo"}
        translated["field"] = translate_scene_error_path(design_key, item["campo"])
        result.append(translated)
    return result


def _error_to_english(value):
    if not isinstance(value, dict):
        return value
    translated = {}
    for key, item in value.items():
        target = {"codigo": "code", "mensaje": "message", "campos": "fields"}.get(key, key)
        if key == "campos":
            item = _field_errors_to_english(item)
        translated[target] = item
    return translated


def _translate_progress(rows):
    # Translate the known progress envelope while preserving design details.
    names = {"n": "number", "segundo": "time_seconds", "titular": "headline",
             "pieza": "component", "tipo": "type", "detalle": "detail"}
    translated = []
    for row in rows:
        if not isinstance(row, dict):
            translated.append(row)
            continue
        item = {}
        for key, value in row.items():
            name = names.get(key, key)
            if name in item:
                raise ApiError("ERR_UNAVAILABLE")
            item[name] = value
        translated.append(item)
    return translated


def _translate_media_result(value):
    names = {"guardadas": "saved_images", "clips_guardados": "saved_clips",
             "total_imagenes": "total_images", "total_clips": "total_clips",
             "rechazadas": "rejected"}
    result = {}
    extensions = {}
    for key, item in value.items():
        name = names.get(key)
        if name is None:
            extensions[key] = item
            continue
        if name in result:
            raise ApiError("ERR_UNAVAILABLE")
        result[name] = _field_errors_to_english(item) if key == "rechazadas" else item
    if extensions:
        result["backend_extensions"] = extensions
    return result


def _translate_job_response(
    data: dict,
    public_job_id: str,
    *,
    field_overrides: dict[str, str] | None = None,
) -> dict:
    """Translate the shared job envelope and retain unknown backend data explicitly."""
    field_overrides = field_overrides or {}
    result = {}
    extensions = {}
    for key, value in data.items():
        if key in _PRIVATE_ID_FIELDS:
            continue
        target = field_overrides.get(key, _FIELD_NAMES.get(key))
        if key == "voz" and value == "en proceso":
            target, value = "voice_status", "processing"
        elif key == "ubicacion" and value == "Biblioteca":
            value = "Library"
        if target is None:
            extensions[key] = value
            continue
        if key == "siguiente" and isinstance(value, str):
            value = _NEXT_TOOLS.get(value, value)
        elif key == "etapa" and isinstance(value, str):
            value = _STAGES.get(value, value)
        elif key in {"errores", "rechazadas"}:
            value = _field_errors_to_english(value)
        elif key == "resultado_medios" and isinstance(value, dict):
            value = _translate_media_result(value)
        elif target == "progress" and isinstance(value, list):
            value = _translate_progress(value)
        elif key == "error":
            value = _error_to_english(value)
        else:
            value = _from_backend_known_value(target, value)
        result[target] = value
    result["job_id"] = public_job_id
    if extensions:
        result["backend_extensions"] = extensions
    found = leaks(json.dumps(result, ensure_ascii=False))
    if found:
        log.warning("response may contain a leak job=%s patterns=%s", public_job_id, found)
    return result


def _translate_component_contract(piece: dict) -> dict:
    """Translate the public Atlas catalog envelope while leaving component parameter IDs intact."""
    translated = {}
    for key, value in piece.items():
        if key == "campos" and isinstance(value, dict):
            fields = {}
            for field_name, specification in value.items():
                # Component parameters are consumed verbatim by the design's scene contract.
                public_name = field_name
                if isinstance(specification, dict):
                    fields[public_name] = {
                        _FIELD_NAMES.get(spec_key, spec_key): spec_value
                        for spec_key, spec_value in specification.items()
                    }
                else:
                    fields[public_name] = specification
            translated["fields"] = fields
        else:
            translated[_FIELD_NAMES.get(key, key)] = value
    return translated


def _translate_atlas_catalog_response(data: dict, public_job_id: str) -> dict:
    """Translate catalog metadata but preserve its pagination and per-format contract structure."""
    result = {}
    extensions = {}
    for key, value in data.items():
        if key in _PRIVATE_ID_FIELDS or key == "job_id":
            continue
        if key == "piezas" and isinstance(value, list):
            value = [_translate_component_contract(piece) if isinstance(piece, dict) else piece for piece in value]
        elif key == "contratos_por_formato" and isinstance(value, dict):
            value = {
                output_format: _translate_component_contract(piece) if isinstance(piece, dict) else piece
                for output_format, piece in value.items()
            }
        target = _FIELD_NAMES.get(key)
        if target is None:
            extensions[key] = value
        else:
            result[target] = value
    result["job_id"] = public_job_id
    if extensions:
        result["backend_extensions"] = extensions
    found = leaks(json.dumps(result, ensure_ascii=False))
    if found:
        log.warning("response may contain a leak job=%s patterns=%s", public_job_id, found)
    return result


def _validate_job_id(job_id: str, ctx: RequestContext, owner: str) -> dict:
    if not alias_ok("job", job_id):
        raise ApiError("ERR_INVALID_INPUT", [{"field": "job_id", "issue": "invalid format"}])
    row = ctx.store.job(job_id, owner)
    if row is None:
        raise ApiError("ERR_NOT_FOUND")
    return row


class ReviewIssue(BaseModel):
    shot: Annotated[str, Field(pattern=r"^(p[0-9]{2,3}|general)$", description="Shot id (p01...) or general.")]
    issue: Annotated[str, Field(min_length=3, max_length=400)]


def register(mcp, ctx: RequestContext) -> None:
    async def fetch_catalog() -> dict:
        data = await ctx.backend.json("GET", "/catalogo")
        motion = data.get("motion_category")
        return {**data, "categorias": [*data["categorias"], motion]} if motion else data

    async def call_job_stage(
        job_id: str,
        path: str,
        body: dict | None = None,
        *,
        scope: str = "video:create",
        method: str = "POST",
        field_overrides: dict[str, str] | None = None,
        translate_scene: bool = False,
    ) -> dict:
        owner = ctx.user(scope)
        row = _validate_job_id(job_id, ctx, owner)
        suffix = f"/{path}" if path else ""
        if translate_scene:
            instructions = await ctx.backend.json("GET", f"/jobs/{row['production_id']}/instrucciones")
            design_key = instructions.get("_design_key")
            if not supports_scene_translation(design_key):
                raise ApiError("ERR_UNAVAILABLE")
            try:
                body = translate_scene_to_backend(design_key, body)
            except SceneTranslationError:
                raise ApiError("ERR_INVALID_INPUT", [{"field": "scenes", "issue": "invalid or conflicting scene fields"}]) from None
        try:
            data = await ctx.backend.json(method, f"/jobs/{row['production_id']}{suffix}", body)
        except ApiError as exc:
            if translate_scene:
                raise ApiError(exc.code, _scene_field_errors(design_key, exc.fields)) from None
            raise
        if translate_scene and isinstance(data.get("errores"), list):
            data = {**data, "errores": _scene_field_errors(design_key, data["errores"])}
        if path == "instrucciones" and data.get("etapa") == "escenas":
            design_key = data.get("_design_key")
            if not supports_scene_translation(design_key):
                raise ApiError("ERR_UNAVAILABLE")
            try:
                data = translate_scene_instructions_from_backend(design_key, data)
            except SceneTranslationError:
                log.warning("invalid design scene instructions job=%s", job_id)
                raise ApiError("ERR_UNAVAILABLE") from None
            if isinstance(data.get("estilo"), dict):
                field_overrides = {**(field_overrides or {}), "estilo": "style_context"}
        elif path == "instrucciones" and data.get("etapa") == "publicacion" and isinstance(data.get("limites"), dict):
            data = {**data, "limites": _publication_context_from_backend(data["limites"])}
        if "estado" in data:
            ctx.store.set_state(job_id, data["estado"])
        return _translate_job_response(data, job_id, field_overrides=field_overrides)

    @mcp.tool(name="v2_list_categories", annotations=_READ)
    @masked_v2
    async def list_categories_v2() -> dict:
        """List video categories for the English v2 workflow."""
        ctx.user("video:read")
        catalog = await fetch_catalog()
        return {
            "categories": [
                {"category_id": ctx.store.alias_for("category", category["id"], "cat"), "name": category["nombre"]}
                for category in catalog["categorias"]
            ],
            "next_tool": "v2_list_designs",
        }

    @mcp.tool(name="v2_list_designs", annotations=_READ)
    @masked_v2
    async def list_designs_v2(
        category_id: Annotated[str, Field(description="Identifier returned by v2_list_categories.", pattern=r"^cat_[0-9a-f]{6}$")],
    ) -> dict:
        """List designs, characters, styles, and voices available in a category."""
        ctx.user("video:read")
        if not alias_ok("category", category_id):
            raise ApiError("ERR_INVALID_INPUT", [{"field": "category_id", "issue": "invalid format"}])
        real_category = ctx.store.real_for("category", category_id)
        catalog = await fetch_catalog()
        if real_category is None:
            for category in catalog["categorias"]:
                ctx.store.alias_for("category", category["id"], "cat")
            real_category = ctx.store.real_for("category", category_id)
        if real_category is None:
            raise ApiError("ERR_NOT_FOUND")
        category = next((item for item in catalog["categorias"] if item["id"] == real_category), None)
        if category is None:
            raise ApiError("ERR_NOT_FOUND")

        designs = []
        for design in category["disenos"]:
            item = {
                "diseno_id": ctx.store.alias_for("design", f"{real_category}/{design['id']}", "tpl"),
                "nombre": design["nombre"],
                "descripcion": design["descripcion"],
                "formato": design["formato"],
                "requiere_personaje": design["requiere_personaje"],
                "duracion": design.get("duracion"),
                "personajes": [
                    {
                        "personaje_id": ctx.store.alias_for("character", f"{design['id']}/{person['id']}", "per"),
                        "nombre": person["nombre"],
                        "tema": person["tema"],
                    }
                    for person in design["personajes"]
                ],
            }
            if "languages" in design:
                item["languages"] = design["languages"]
            if "estilos" in design:
                item["estilos"] = [
                    {key: style[key] for key in ("id", "nombre", "descripcion") if key in style}
                    for style in design["estilos"]
                ]
            if "estilo_predeterminado" in design:
                item["estilo_predeterminado"] = design["estilo_predeterminado"]
            if "voces" in design:
                item["voces"] = [
                    {key: voice[key] for key in ("id", "nombre", "descripcion") if key in voice}
                    for voice in design["voces"]
                ]
            if "voz_predeterminada" in design:
                item["voz_predeterminada"] = design["voz_predeterminada"]
            public = _catalog_design(item)
            if "motion" in design:
                public.update(design["motion"])
            designs.append(public)
        return {
            "designs": designs,
            "duration_options": _duration_info(catalog.get("duraciones", {})),
            "next_tool": "v2_create_video",
        }

    @mcp.tool(name="v2_get_nodemotion_context", annotations=_READ)
    @masked_v2
    async def get_nodemotion_context(
        design_id: Annotated[str, Field(pattern=r"^tpl_[0-9a-f]{6}$")],
        stage: Literal["audio", "brief", "research", "script", "media", "publication"],
        query: Annotated[str, Field(max_length=80)] = "",
    ) -> dict:
        """Get only the NodeMotion inputs and resources for the selected stage."""
        ctx.user("video:read")
        design = ctx.store.real_for("design", design_id)
        if not design or not design.startswith("node_motion/"):
            raise ApiError("ERR_NOT_FOUND")
        return await ctx.backend.json("GET", f"/motion/context/{design.split('/', 1)[1]}/{stage}",
                                      params={"query": query})

    @mcp.tool(name="v2_create_video", annotations=_WRITE)
    @masked_v2
    async def create_video_v2(
        category_id: Annotated[str, Field(description="From v2_list_categories.", pattern=r"^cat_[0-9a-f]{6}$")],
        design_id: Annotated[str, Field(description="From v2_list_designs.", pattern=r"^tpl_[0-9a-f]{6}$")],
        topic: Annotated[str, Field(description="What the video is about.", min_length=5, max_length=200)],
        details: Annotated[str, Field(description="Optional extra directions.", max_length=2000)] = "",
        duration_minutes: Annotated[float | None, Field(description="Only if the design allows it; omit otherwise.", ge=2, le=30)] = None,
        character_id: Annotated[str | None, Field(description="From v2_list_designs, when required.", pattern=r"^per_[0-9a-f]{6}$")] = None,
        style_id: Annotated[str | None, Field(description="Optional style ID listed for this design.", pattern=r"^[a-z][a-z0-9-]{0,63}$")] = None,
        voice_id: Annotated[str | None, Field(description="Optional voice ID listed for this design.", pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")] = None,
        music_asset_id: Annotated[str | None, Field(description="Existing library audio for a Lyrics design.", pattern=r"^[A-Za-z0-9_-]{1,128}$")] = None,
        use_template_audio: Annotated[bool, Field(description="Legacy demo flag. For a new Lyrics production choose library audio in the audio stage.")] = False,
        image_asset_id: Annotated[str | None, Field(description="Optional selected NodeMotion image.", pattern=r"^[A-Za-z0-9_-]{1,128}$")] = None,
        video_asset_id: Annotated[str | None, Field(description="Optional selected NodeMotion background video.", pattern=r"^[A-Za-z0-9_-]{1,128}$")] = None,
        locale: Annotated[Literal["en-US", "es-419"] | None, Field(description="Frontline production language. Default: en-US.")] = None,
        editions: Annotated[Literal["all_supported"] | None, Field(description="Persist original preparation and all compatible language editions using Nexa's background executor.")] = None,
        promo_plan: Annotated[dict | None, Field(description="For a packaged NodeMotion Promo. Provide brief, research, guion, media_plan, sources, publication and reply using its stage contracts.")] = None,
        thumbnail_recipe_id: Annotated[str | None, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$",
                                                         description="Exact 16:9 recipe ID if the user requested one. Omit to use the design preferences.")] = None,
    ) -> dict:
        """Start a video in the English v2 workflow. Follow the returned design instructions; this does not record or publish."""
        owner = ctx.user("video:create")
        if not (text_ok(topic) and text_ok(details)):
            raise ApiError("ERR_INVALID_INPUT", [{"field": "topic", "issue": "contains unsupported characters"}])
        category = ctx.store.real_for("category", category_id)
        design_full = ctx.store.real_for("design", design_id)
        if not category or not design_full or not design_full.startswith(category + "/"):
            raise ApiError("ERR_NOT_FOUND")
        design = design_full.split("/", 1)[1]
        character = None
        if character_id:
            real_character = ctx.store.real_for("character", character_id)
            if not real_character or not real_character.startswith(design + "/"):
                raise ApiError("ERR_NOT_FOUND")
            character = real_character.split("/", 1)[1]
        body = {"categoria": category, "diseno": design, "tema": topic, "detalles": details}
        if thumbnail_recipe_id:
            body["thumbnail_recipe_id"] = thumbnail_recipe_id
        if duration_minutes is not None:
            body["duracion_min"] = duration_minutes
        if character:
            body["personaje"] = character
        if style_id is not None:
            body["estilo"] = style_id
        if voice_id is not None:
            body["voz"] = voice_id
        if music_asset_id is not None:
            body["music_asset_id"] = music_asset_id
        if use_template_audio:
            body["use_template_audio"] = True
        if image_asset_id:
            body["image_asset_id"] = image_asset_id
        if video_asset_id:
            body["video_asset_id"] = video_asset_id
        if locale is not None:
            if design != "frontline-briefing":
                raise ApiError("ERR_INVALID_INPUT")
            body["locale"] = locale
        if promo_plan is not None:
            if category != "node_motion" or not design.startswith("promo-"):
                raise ApiError("ERR_INVALID_INPUT")
            body["promo_plan"] = promo_plan
        if editions is not None:
            body.update(editions=editions, edition_actor=owner)
        job_id, data = await create_owned_job(ctx, owner, body)
        result = _translate_job_response(data, job_id, field_overrides={"edition_batch": "edition_batch"})
        if data.get("edition_batch"):
            result["next_tool"] = "v2_get_edition_batch_status"
        return result

    @mcp.tool(name="v2_get_design_context", annotations=_READ)
    @masked_v2
    async def design_context_v2(
        design_id: Literal["vida-en-escena", "promo-silhouette", "sovereign-reel", "frontline-briefing"],
        stage: Literal["research", "script", "media", "scenes", "publication"],
    ) -> dict:
        """Read a packaged stage prompt. Does not establish creation support."""
        ctx.user("video:read")
        return await ctx.backend.json("GET", f"/design-context/{design_id}/stages/{stage}")

    @mcp.tool(name="v2_search_design_components", annotations=_READ)
    @masked_v2
    async def search_design_components_v2(
        design_id: Literal["vida-en-escena", "promo-silhouette", "sovereign-reel", "frontline-briefing"],
        query: Annotated[str, Field(max_length=100)] = "",
        offset: Annotated[int, Field(ge=0)] = 0,
        limit: Annotated[int, Field(ge=1, le=50)] = 24,
    ) -> dict:
        """List public packaged components; resource IDs are not certified available."""
        ctx.user("video:read")
        return await ctx.backend.json("GET", f"/design-context/{design_id}/components", params={"query": query, "offset": offset, "limit": limit})

    @mcp.tool(name="v2_get_design_component", annotations=_READ)
    @masked_v2
    async def get_design_component_v2(
        design_id: Literal["vida-en-escena", "promo-silhouette", "sovereign-reel", "frontline-briefing"],
        component_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")],
    ) -> dict:
        """Get public parameters for one component returned by search."""
        ctx.user("video:read")
        return await ctx.backend.json("GET", f"/design-context/{design_id}/components/{component_id}")

    @mcp.tool(name="v2_get_stage_instructions", annotations=_READ)
    @masked_v2
    async def get_stage_instructions_v2(
        job_id: Annotated[str, Field(description="From v2_create_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Get instructions and the English scene structure for the current design."""
        return await call_job_stage(job_id, "instrucciones", scope="video:read", method="GET")

    @mcp.tool(name="v2_submit_direction", annotations=_WRITE)
    @masked_v2
    async def submit_direction(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        direction: Annotated[dict, Field(description="Before research compare angles and choose one audience, promise and demonstration per the stage instructions.")],
    ) -> dict:
        """Submit the editorial direction only when requested, before searching for sources."""
        return await call_job_stage(job_id, "direccion", direction)

    @mcp.tool(name="v2_submit_research", annotations=_WRITE)
    @masked_v2
    async def submit_research_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        markdown: Annotated[str, Field(description="Research document in Markdown.", min_length=600, max_length=30000)],
        sources: Annotated[list[Source], Field(min_length=3, max_length=40)],
    ) -> dict:
        """Stage 1: submit research and its sources. The response may include script-stage instructions."""
        return await call_job_stage(job_id, "investigacion", {
            "markdown": markdown,
            "fuentes": [_to_backend_source(source) for source in sources],
        })

    @mcp.tool(name="v2_submit_script", annotations=_WRITE)
    @masked_v2
    async def submit_script_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        segments: Annotated[list[Segment], Field(min_length=3, max_length=150)],
        publication: Annotated[ScriptPublication | None, Field(description="Only for designs that publish with the script stage.")] = None,
    ) -> dict:
        """Stage 2: submit the spoken script and optional publication text."""
        legacy_publication = BackendScriptPublication.model_validate(publication.model_dump()).model_dump() if publication else {}
        return await call_job_stage(job_id, "guion", {
            "segmentos": [_to_backend_segment(segment) for segment in segments],
            "publicacion": legacy_publication,
        })

    @mcp.tool(name="v2_submit_media", annotations=_WRITE)
    @masked_v2
    async def submit_media_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        images: Annotated[list[MediaImage] | None, Field(max_length=12)] = None,
        clips: Annotated[list[Clip] | None, Field(max_length=12)] = None,
    ) -> dict:
        """Submit images or clips with direct URLs or upload IDs, licenses, and credits. Some designs prepare media in the background."""
        if not images and not clips:
            owner = ctx.user("video:create")
            row = _validate_job_id(job_id, ctx, owner)
            instructions = await ctx.backend.json("GET", f"/jobs/{row['production_id']}/instrucciones")
            if instructions.get("_design_key") not in {"promo-silhouette", "sovereign-reel", "vida-en-escena"} or instructions.get("etapa") != "medios":
                raise ApiError("ERR_INVALID_INPUT", [{"field": "media", "issue": "submit at least one image or clip"}])
        uploaded: dict[int, bytes] = {}
        if any(image.upload_id for image in (images or [])):
            owner = ctx.user("video:create")
            _validate_job_id(job_id, ctx, owner)
            total = 0
            for index, image in enumerate(images or []):
                if not image.upload_id:
                    continue
                try:
                    data = await asyncio.to_thread(ctx.uploads.take, owner, job_id, image.upload_id)
                except UploadError as exc:
                    raise ApiError("ERR_INVALID_INPUT", [{"field": f"images[{index}].upload_id", "issue": str(exc)}]) from None
                total += len(data)
                if total > _UPLOADED_BYTES_PER_CALL:
                    raise ApiError("ERR_INVALID_INPUT", [{"field": "images", "issue": "uploaded images exceed 40 MB in one submission; split them into several calls"}])
                uploaded[index] = data
        return await call_job_stage(job_id, "medios", {
            "imagenes": [_to_backend_image(image, uploaded.get(index)) for index, image in enumerate(images or [])],
            "clips": [_to_backend_clip(clip) for clip in (clips or [])],
        })

    @mcp.tool(name="v2_request_media_upload", annotations=_WRITE)
    @masked_v2
    async def request_media_upload_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        count: Annotated[int, Field(ge=1, le=12, description="Number of files to upload.")] = 1,
    ) -> dict:
        """Get upload URLs for images you generated or hold locally. PUT each file's bytes to its URL (PNG, JPEG or WebP, up to 10 MB; PNG keeps transparency for cut- cutouts), then call v2_submit_media with upload_id instead of url."""
        owner = ctx.user("video:create")
        _validate_job_id(job_id, ctx, owner)
        try:
            slots = await asyncio.to_thread(ctx.uploads.create, owner, job_id, count)
        except UploadError as exc:
            raise ApiError("ERR_INVALID_INPUT", [{"field": "count", "issue": str(exc)}]) from None
        base = ctx.settings.public_url.rstrip("/")
        return {"job_id": job_id, "uploads": [{**slot, "method": "PUT", "url": f"{base}/uploads/{slot['upload_id']}",
                                               "max_bytes": ctx.uploads.max_bytes} for slot in slots],
                "example": "curl --fail -T image.png <url>", "next_tool": "v2_submit_media"}

    @mcp.tool(name="v2_submit_scenes", annotations=_WRITE)
    @masked_v2
    async def submit_scenes_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        scenes: Annotated[dict, Field(description="Design-specific scene composition using the English structure returned by v2_get_stage_instructions. Native component parameters remain unchanged.")],
    ) -> dict:
        """Stage 4: submit the English scene structure for this design."""
        if len(json.dumps(scenes, ensure_ascii=False)) > 400_000:
            raise ApiError("ERR_INVALID_INPUT", [{"field": "scenes", "issue": "payload is too large"}])
        return await call_job_stage(job_id, "escenas", scenes, translate_scene=True)

    async def job_get(job_id: str, path: str) -> dict:
        owner = ctx.user("video:read")
        row = _validate_job_id(job_id, ctx, owner)
        return await ctx.backend.json("GET", f"/jobs/{row['production_id']}/{path}")

    def with_sheet(job_id: str, data: dict) -> list:
        raw = data.pop("imagen_jpeg_base64", None)
        image = base64.b64decode(raw) if isinstance(raw, str) else b""
        if not image.startswith(b"\xff\xd8"):
            raise ApiError("ERR_UNAVAILABLE")
        meta = {k: v for k, v in data.items() if k not in _PRIVATE_ID_FIELDS}
        meta["job_id"] = job_id
        text = json.dumps(meta, ensure_ascii=False)
        found = leaks(text)
        if found:
            log.warning("response may contain a leak job=%s patterns=%s", job_id, found)
        return [text, Image(data=image, format="jpeg")]

    @mcp.tool(name="v2_get_recipe_sheet", annotations=_READ, structured_output=False)
    @masked_v2
    async def get_recipe_sheet_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        page: Annotated[int, Field(ge=1, le=30, description="Recipe sheet page, from 1 to the number of pages in the stage instructions.")],
    ) -> list:
        """Sovereign: view one recipe sheet (real shots of the finished template videos) and the image, text, flag and shot slots of each recipe. You must view every page before the script, media and scene stages."""
        return with_sheet(job_id, await job_get(job_id, f"recetas/{page}"))

    @mcp.tool(name="v2_get_music_track", annotations=_READ)
    @masked_v2
    async def get_music_track_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        asset_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{4,64}$", description="Track asset_id from the scene-stage music list.")],
    ) -> dict:
        """Sovereign: one library track with its license, tempo and beat times measured by the server (seconds of the track). Cut shots on these beats."""
        data = await job_get(job_id, f"musica/{asset_id}")
        data["job_id"] = job_id
        return data

    @mcp.tool(name="v2_get_review_sheet", annotations=_READ, structured_output=False)
    @masked_v2
    async def get_review_sheet_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        format: Annotated[Literal["16x9", "9x16"], Field(description="Video format of the contact sheet.")],
        page: Annotated[int, Field(ge=1, le=20)],
    ) -> list:
        """Review stage: view one contact sheet of your assembled video (one frame per shot, numbered, with recipe and time). View every page of both formats before v2_submit_review."""
        return with_sheet(job_id, await job_get(job_id, f"revision/{format}/{page}"))

    @mcp.tool(name="v2_submit_review", annotations=_WRITE)
    @masked_v2
    async def submit_review_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        approved: Annotated[bool, Field(description="true only when every shot is correct in both formats.")],
        notes: Annotated[str, Field(min_length=40, max_length=4000, description="What you checked and what you saw.")],
        issues: Annotated[list[ReviewIssue], Field(max_length=120, description="Problems per shot; empty when approved.")] = [],  # noqa: B006
    ) -> dict:
        """Review stage: approve the contact sheets (the video moves to publication) or reject them with issues per shot (back to the scene stage to fix the plan; media can be added)."""
        return await call_job_stage(job_id, "revision", {
            "aprobado": approved, "notas": notes,
            "problemas": [{"plano": item.shot, "problema": item.issue} for item in issues],
        })

    @mcp.tool(name="v2_list_thumbnail_recipes", annotations=_READ)
    @masked_v2
    async def list_thumbnail_recipes_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        scope: Literal["auto", "own", "shared"] = "auto",
        format: Literal["16:9", "9:16"] = "16:9",
    ) -> dict:
        """List compatible thumbnail recipes and the allowed option count for this job."""
        owner = ctx.user("video:read")
        row = _validate_job_id(job_id, ctx, owner)
        return await ctx.backend.json("GET", f"/jobs/{row['production_id']}/thumbnail-recipes",
                                      params={"scope": scope, "format": format})

    @mcp.tool(name="v2_get_thumbnail_recipe", annotations=_READ)
    @masked_v2
    async def get_thumbnail_recipe_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        recipe_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")],
    ) -> dict:
        """Read one thumbnail recipe's field contract and example."""
        owner = ctx.user("video:read")
        row = _validate_job_id(job_id, ctx, owner)
        return await ctx.backend.json("GET", f"/jobs/{row['production_id']}/thumbnail-recipes/{recipe_id}")

    @mcp.tool(name="v2_submit_publication", annotations=_WRITE)
    @masked_v2
    async def submit_publication_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        publication: Annotated[FinalPublication, Field(description="Final publication package following the design instructions for this stage.")],
    ) -> dict:
        """Submit the final editorial package. Poll v2_get_job_status until the thumbnails and final checks finish."""
        return await call_job_stage(job_id, "publicacion", _to_backend_final_publication(publication))

    @mcp.tool(name="v2_find_videos", annotations=_READ)
    @masked_v2
    async def find_videos_v2(
        query: Annotated[str, Field(max_length=120, description="Case-insensitive title or exact job ID; empty lists completed videos.")] = "",
        offset: Annotated[int, Field(ge=0)] = 0,
        limit: Annotated[int, Field(ge=1, le=25)] = 20,
    ) -> dict:
        """Find your completed video jobs by title or job ID, with category and design. Search scans one page at a time; continue with next_offset."""
        owner = ctx.user("video:read")
        rows = ctx.store.owned_jobs_page(owner, offset, limit + 1)
        catalog = await fetch_catalog()
        categories = {c["id"]: c for c in catalog["categorias"]}
        videos = []
        for row in rows[:limit]:
            try:
                data = await ctx.backend.json("GET", f"/jobs/{row['production_id']}/resultado")
            except ApiError as exc:
                if exc.code in {"ERR_WRONG_STAGE", "ERR_NOT_FOUND", "ERR_NEEDS_REVIEW"}:
                    continue
                raise
            if data.get("estado") != "completed" or not data.get("listo_para_grabar"):
                continue  # Human-review drafts are not completed videos.
            title = data.get("titulo", "")
            if query and query.casefold() not in title.casefold() and query.casefold() != row["job_id"].casefold():
                continue
            category = categories.get(data.get("_category_key"), {})
            design = next((d for d in category.get("disenos", []) if d["id"] == data.get("_design_key")), {})
            languages = [{"locale": "es-419", "status": "ready"}]
            declared = design.get("languages")
            candidates = [entry["locale"] for entry in declared["editions"]] if declared else EDITION_LOCALES
            for locale in candidates:
                try:
                    language = await ctx.backend.json("GET", f"/jobs/{row['production_id']}/localizaciones/{locale}")
                except ApiError as exc:
                    if exc.code == "ERR_INVALID_INPUT":
                        continue
                    raise
                state = "generating" if language.get("job_status") in {"queued", "running"} else language["status"]
                languages.append({"locale": locale, "status": state})
            mandarin = [entry["locale"] for entry in languages if entry["locale"] in {"zh-CN", "zh-TW"}]
            if len(mandarin) == 2:
                mandarin.append("zh-both")
            videos.append({
                "job_id": row["job_id"], "title": title,
                "category": {"name": category.get("nombre", ""), "category_id": ctx.store.alias_for("category", category["id"], "cat")} if category else None,
                "design": {"name": design.get("nombre", ""), "design_id": ctx.store.alias_for("design", design["id"], "des")} if design else None,
                "original_locale": "es-419", "languages": languages,
                "mandarin_options": mandarin,
                "next_tool": "v2_get_language_context",
            })
        return {"videos": videos, "scanned": min(limit, len(rows)),
                "next_offset": offset + limit if len(rows) > limit else None}

    @mcp.tool(name="v2_prepare_all_language_editions", annotations=_WRITE)
    @masked_v2
    async def prepare_all_language_editions(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Queue all declared editions of your completed video. Nexa continues after this session closes."""
        owner = ctx.user("video:create")
        row = _validate_job_id(job_id, ctx, owner)
        batch = await ctx.backend.json("POST", f"/jobs/{row['production_id']}/edition-batch", {"actor": owner})
        return {"job_id": job_id, "edition_batch": batch, "next_tool": "v2_get_edition_batch_status"}

    @mcp.tool(name="v2_get_edition_batch_status", annotations=_READ)
    @masked_v2
    async def get_edition_batch_status(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Check persisted original and edition status for your video, including results per language."""
        owner = ctx.user("video:read")
        row = _validate_job_id(job_id, ctx, owner)
        batch = await ctx.backend.json("GET", f"/jobs/{row['production_id']}/edition-batch")
        return {"job_id": job_id, "edition_batch": batch}

    @mcp.tool(name="v2_get_language_context", annotations=_READ)
    @masked_v2
    async def get_language_context_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        locale: Annotated[str, Field(pattern=r"^(?:[a-z]{2}-[A-Z]{2}|zh-both)$", description="Mandarin: zh-CN for simplified, zh-TW for traditional, zh-both for both writing systems.")],
    ) -> dict:
        """Get original research, narration, scenes, packaging and language instructions. Use zh-both for one adaptation request covering simplified and traditional scripts. Adapt externally and submit with v2_submit_language_edition."""
        owner = ctx.user("video:read")
        row = _validate_job_id(job_id, ctx, owner)
        data = await ctx.backend.json("GET", f"/jobs/{row['production_id']}/localizaciones/{locale}/contexto")
        return {"job_id": job_id, **data}

    @mcp.tool(name="v2_submit_language_edition", annotations=_WRITE)
    @masked_v2
    async def submit_language_edition_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        locale: Annotated[str, Field(pattern=r"^(?:[a-z]{2}-[A-Z]{2}|zh-both)$", description="Mandarin: zh-CN for simplified, zh-TW for traditional, zh-both for both writing systems.")],
        source_revision: Annotated[str, Field(min_length=1, max_length=100)],
        source_hash: Annotated[str, Field(min_length=1, max_length=128)],
        output: Annotated[dict, Field(description="Complete JSON following the context. For zh-both send an editions object keyed by the requested locales.")],
    ) -> dict:
        """Validate the external adaptation, then resume voice, timing, scenes and review without recording or publishing."""
        if len(json.dumps(output, ensure_ascii=False)) > 1_000_000:
            raise ApiError("ERR_INVALID_INPUT")
        owner = ctx.user("video:create")
        row = _validate_job_id(job_id, ctx, owner)
        data = await ctx.backend.json("POST", f"/jobs/{row['production_id']}/localizaciones/{locale}/entrega", {
            "source_revision": source_revision, "source_hash": source_hash, "output": output,
        })
        return {"job_id": job_id, **data}

    @mcp.tool(name="v2_get_language_edition", annotations=_READ)
    @masked_v2
    async def get_language_edition_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        locale: Annotated[str, Field(pattern=r"^(?:[a-z]{2}-[A-Z]{2}|zh-both)$", description="Mandarin: zh-CN for simplified, zh-TW for traditional, zh-both for both writing systems.")],
    ) -> dict:
        """Inspect the requested language edition of your completed video."""
        owner = ctx.user("video:read")
        row = _validate_job_id(job_id, ctx, owner)
        data = await ctx.backend.json("GET", f"/jobs/{row['production_id']}/localizaciones/{locale}")
        return {"job_id": job_id, **data}

    @mcp.tool(name="v2_get_studio_edition_context", annotations=_WRITE)
    @masked_v2
    async def studio_edition_context(code: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{32}$")]) -> dict:
        """Claim a Studio handoff for one episode and its requested edition or Mandarin pair. Use the code supplied by the operator."""
        return await ctx.backend.json("POST", "/studio-editions/context",
                                      {"code": code, "actor": ctx.user("video:read")})

    @mcp.tool(name="v2_submit_studio_edition", annotations=_WRITE)
    @masked_v2
    async def studio_edition_submit(
        code: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{32}$")],
        source_revision: Annotated[str, Field(min_length=1, max_length=100)],
        source_hash: Annotated[str, Field(min_length=1, max_length=128)],
        output: dict,
    ) -> dict:
        """Deliver the adapted editorial package from a claimed Studio handoff."""
        if len(json.dumps(output, ensure_ascii=False).encode()) > 1_000_000:
            raise ApiError("ERR_INVALID_INPUT")
        return await ctx.backend.json("POST", "/studio-editions/deliver",
                                      {"code": code, "actor": ctx.user("video:create"),
                                       "source_revision": source_revision, "source_hash": source_hash, "output": output})

    @mcp.tool(name="v2_get_studio_edition_status", annotations=_READ)
    @masked_v2
    async def studio_edition_status(code: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{32}$")]) -> dict:
        """Check review and production status for a Studio handoff claimed by this account."""
        return await ctx.backend.json("POST", "/studio-editions/status",
                                      {"code": code, "actor": ctx.user("video:read")})

    @mcp.tool(name="v2_create_language_edition", annotations=_WRITE)
    @masked_v2
    async def create_language_edition_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        locale: Annotated[str, Field(pattern=r"^[a-z]{2}-[A-Z]{2}$")],
    ) -> dict:
        """Legacy server-agent workflow. For external editorial adaptation use v2_get_language_context and v2_submit_language_edition; these do not require a server agent."""
        owner = ctx.user("video:create")
        row = _validate_job_id(job_id, ctx, owner)
        data = await ctx.backend.json("POST", f"/jobs/{row['production_id']}/localizaciones/{locale}", {})
        return {"job_id": job_id, **data}

    @mcp.tool(name="v2_get_job_status", annotations=_READ)
    @masked_v2
    async def get_job_status_v2(
        job_id: Annotated[str, Field(description="From v2_create_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Check job state and the next v2 tool to call, when the backend provides one."""
        return await call_job_stage(job_id, "", None, scope="video:read", method="GET")

    @mcp.tool(name="v2_retry_job", annotations=_WRITE)
    @masked_v2
    async def retry_job_v2(
        job_id: Annotated[str, Field(description="From v2_create_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Resume a recoverable stage of the same video, including voice, review, or thumbnail preparation."""
        return await call_job_stage(job_id, "reanudar", {})

    @mcp.tool(name="v2_correct_promo", annotations=_WRITE)
    @masked_v2
    async def correct_promo_v2(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        message: Annotated[str, Field(min_length=1, max_length=2000)],
    ) -> dict:
        """Ask the native promo chat for a correction on the same job."""
        if not text_ok(message):
            raise ApiError("ERR_INVALID_INPUT")
        return await call_job_stage(job_id, "correccion", {"message": message})

    @mcp.tool(name="v2_submit_motion_publication", annotations=_WRITE)
    @masked_v2
    async def submit_motion_publication(
        job_id: Annotated[str, Field(pattern=r"^job_[0-9a-f]{10}$")],
        copies: dict[str, dict],
        thumbnail_a: Annotated[str, Field(min_length=1, max_length=100)],
        thumbnail_b: Annotated[str, Field(min_length=1, max_length=100)],
        selected: Literal["A", "B"] = "A",
    ) -> dict:
        """Submit private copy for five destinations and two thumbnail options for a Lyrics draft."""
        return await call_job_stage(job_id, "motion-publication", {
            "copies": copies, "thumbnail_a": thumbnail_a, "thumbnail_b": thumbnail_b, "selected": selected,
        })

    @mcp.tool(name="v2_get_result", annotations=_READ)
    @masked_v2
    async def get_result_v2(
        job_id: Annotated[str, Field(description="From v2_create_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """Confirm that the completed video is ready to record and get its location in the library."""
        return await call_job_stage(job_id, "resultado", None, scope="video:read", method="GET")

    @mcp.tool(name="v2_get_progress", annotations=_READ)
    @masked_v2
    async def get_progress_v2(
        job_id: Annotated[str, Field(description="From v2_create_video.", pattern=r"^job_[0-9a-f]{10}$")],
    ) -> dict:
        """List the parts already composed, including timestamps and headlines."""
        return await call_job_stage(
            job_id,
            "avance",
            None,
            scope="video:read",
            method="GET",
            field_overrides={"escenas": "progress"},
        )

    @mcp.tool(name="v2_search_atlas_components", annotations=_READ)
    @masked_v2
    async def search_atlas_components_v2(
        job_id: Annotated[str, Field(description="Job in the Atlas en Movimiento scene stage.", pattern=r"^job_[0-9a-f]{10}$")],
        query: Annotated[str | None, Field(description="Optional case-insensitive search in component type and summary; up to 100 characters.", max_length=100)] = None,
        family: Annotated[str | None, Field(description="Optional component family.", pattern=r"^[a-z][a-z0-9_-]{0,39}$")] = None,
        offset: Annotated[int, Field(description="Zero-based page offset.", ge=0)] = 0,
        limit: Annotated[int, Field(description="Page size from 1 to 50.", ge=1, le=50)] = 24,
    ) -> dict:
        """Find Atlas en Movimiento components for this owned job, with a short paginated index."""
        data = await search_components(ctx, job_id, query=query, family=family, offset=offset, limit=limit)
        return _translate_atlas_catalog_response(data, job_id)

    @mcp.tool(name="v2_get_atlas_component", annotations=_READ)
    @masked_v2
    async def get_atlas_component_v2(
        job_id: Annotated[str, Field(description="Job in the Atlas en Movimiento scene stage.", pattern=r"^job_[0-9a-f]{10}$")],
        component_type: Annotated[str, Field(description="Canonical type returned by v2_search_atlas_components.", pattern=r"^[a-z][a-z0-9_.-]{1,79}$")],
    ) -> dict:
        """Get the safe field contract for one Atlas en Movimiento component in both review formats."""
        data = await component_detail(ctx, job_id, component_type)
        return _translate_atlas_catalog_response(data, job_id)

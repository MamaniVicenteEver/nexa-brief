"""Paquete de publicación v2 del modo asistente.

La IA recibe el contexto (reglas vigentes de las estrategias, los tres componentes de miniatura del
Showcase, medios, segmentos con sus tiempos y un ejemplo con marcadores) y entrega los textos y la
elección de miniatura. El servidor calcula lo que no es texto (capítulos con tiempos reales, fuentes y
créditos del propio video), arma el paquete v2, lo valida con las mismas reglas de la app y solo
entonces renderiza las miniaturas y deja el video listo.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Literal

import structlog
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.config.settings import settings
from src.core.agente.flow import StageError
from src.core.explainer.publishing.checks import check_package
from src.core.explainer.publishing.package import PublishPackage
from src.core.explainer.publishing.store import save_package
from src.core.explainer.publishing.strategies import ActiveStrategies, active_strategies
from src.core.thumbnails import catalog as thumbnail_catalog, proposals

logger = structlog.get_logger(__name__)

THUMBNAIL_OPTIONS = ("A", "B", "C")
THUMBNAIL_CHOICE_FIELDS = {"A": "text_only", "B": "with_image", "C": "tabloid"}
THUMBNAIL_COMPONENTS = {"A": "noticiero.miniatura-texto", "B": "noticiero.miniatura-texto-imagen",
               "C": "noticiero.miniatura-tabloide"}
MAX_CHAPTERS = 20
_VIEW_PATH = "/api/v1/explainer/files/_tools/explainer-kit/showcase/stage.html"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, serialize_by_alias=True)

    @classmethod
    def _legacy_field_name(cls, name: str) -> str | None:
        return next((key for key, value in cls.model_fields.items() if value.alias == name and key != name), None)

    def __getattr__(self, name: str):
        field_name = type(self)._legacy_field_name(name)
        if field_name is not None:
            return getattr(self, field_name)
        return super().__getattr__(name)

    def __setattr__(self, name: str, value) -> None:
        super().__setattr__(type(self)._legacy_field_name(name) or name, value)


ThumbnailOption = Literal["A", "B", "C"]


class YouTubeTitle(_Strict):
    option: ThumbnailOption = Field(alias="opcion")
    text: str = Field(alias="texto", min_length=3, max_length=100)
    strategy: int = Field(alias="estrategia", ge=1, le=99, description="Hook number from the active title strategy.")
    emotion: str = Field(alias="emocion", min_length=2, max_length=40)


class Facebook(_Strict):
    title: str = Field(alias="titulo", min_length=3, max_length=100)
    first_line: str = Field(alias="primera_linea", min_length=3, max_length=300)


class TikTok(_Strict):
    text: str = Field(alias="texto", min_length=3, max_length=200)


class Titles(_Strict):
    youtube: list[YouTubeTitle] = Field(min_length=1, max_length=3)
    chosen: ThumbnailOption = Field(default="A", alias="elegido")
    facebook: Facebook
    tiktok: TikTok


class TextOnlyThumbnail(_Strict):
    lines: list[str] = Field(alias="lineas", min_length=2, max_length=3)
    highlight: str = Field(default="", alias="resaltado")
    pair: ThumbnailOption = Field(default="B", alias="pareja")


class ImageReview(_Strict):
    image: str = Field(alias="imagen")
    verdict: Literal["elegida", "descartada"] = Field(default="elegida", alias="veredicto")
    reason: str = Field(alias="razon", min_length=3, max_length=300)


class ImageThumbnail(_Strict):
    text: str = Field(alias="texto", min_length=2, max_length=120)
    image: str = Field(alias="imagen", description="ID of an accepted media item.")
    side: Literal["left", "right"] = Field(default="right", alias="lado")
    composition: str = Field(alias="composicion", min_length=5, max_length=300)
    pair: ThumbnailOption = Field(default="A", alias="pareja")
    review: list[ImageReview] = Field(alias="revision", default_factory=list)


class Tabloid(_Strict):
    text: str = Field(alias="texto", min_length=2, max_length=120)
    image: str | None = Field(default=None, alias="imagen", description="ID of an accepted media item.")
    accent: str = Field(default="", alias="acento")
    figure: str = Field(default="", alias="cifra", description="Numeric figure and label supported by the script.")
    palette: Literal["brand", "alert"] = Field(default="brand", alias="paleta")
    mode: Literal["impact", "split"] = Field(default="impact", alias="modo")
    show_brand: bool = Field(default=False, alias="marca")
    focus: list[float] | None = Field(default=None, alias="foco", description="Normalized [x, y, r] on the visible photo.")
    pair: ThumbnailOption = Field(default="A", alias="pareja")
    side: Literal["left", "right"] = Field(default="right", alias="lado")
    review: list[ImageReview] = Field(alias="revision", default_factory=list)


class Thumbnail(_Strict):
    chosen: ThumbnailOption = Field(alias="elegida")
    text: TextOnlyThumbnail = Field(alias="texto")
    text_image: ImageThumbnail = Field(alias="texto_imagen")
    tabloid: Tabloid | None = Field(default=None, alias="tabloide")


class Chapter(_Strict):
    segment: str = Field(alias="segmento", description="Script segment ID (s01, s02…).")
    title: str = Field(alias="titulo", min_length=3, max_length=80)


class Description(_Strict):
    hook: str = Field(alias="gancho", min_length=10, max_length=600)
    context: str = Field(alias="contexto", min_length=10, max_length=1500)
    reflection: str = Field(alias="reflexion", min_length=10, max_length=600)
    question: str = Field(alias="pregunta", min_length=5, max_length=200)
    chapters: list[Chapter] = Field(alias="capitulos", min_length=1, max_length=MAX_CHAPTERS)
    gratitude: str | None = Field(default=None, alias="agradecimiento")
    gratitude_topic: str = Field(default="", alias="agradecimiento_tema")


class Tags(_Strict):
    youtube: list[str] = Field(min_length=1, max_length=20)
    youtube_hashtags: list[str] = Field(alias="hashtags_youtube", min_length=1, max_length=5)
    tiktok: list[str] = Field(min_length=1, max_length=6)
    facebook: list[str] = Field(min_length=1, max_length=4)


class PublicationInput(_Strict):
    titles: Titles = Field(alias="titulos")
    thumbnail: Thumbnail | None = Field(default=None, alias="miniatura")
    recipe_thumbnails: proposals.RecipeSelection | None = None
    description: Description = Field(alias="descripcion")
    tags: Tags = Field(alias="etiquetas")
    pinned_comment: str = Field(alias="comentario_fijado", min_length=10, max_length=600)


# ── contexto para la IA ─────────────────────────────────────────────────────

def _format_mmss(seconds: float) -> str:
    total = int(seconds)
    return f"{total // 60}:{total % 60:02d}"


def _parse_seconds(at: str) -> int:
    minutes, seconds = at.split(":")
    return int(minutes) * 60 + int(seconds)


def _as_int_range(bounds) -> list[int]:
    return [int(bounds[0]), int(bounds[1])]


def publication_rules(s: ActiveStrategies) -> dict:
    """Las reglas vigentes de cada pieza, tal como las valida el servidor."""
    title_strategy = s.title
    thumbnail_strategy = s.thumbnail
    description_strategy = s.description
    platform_strategy = s.platforms
    tag_strategy = s.tags
    pinned_strategy = s.pinned
    gratitude_strategy = s.gratitude
    hooks = [{"numero": int(key), "nombre": value.name, "emocion": value.emotion, "plantilla": value.template}
             for key, value in sorted(title_strategy.hook_strategies.items(), key=lambda item: int(item[0]))]
    return {
        "titulos": {"estrategia": title_strategy.id, "cantidad": title_strategy.options, "maximo_caracteres": title_strategy.max_chars,
                    "emociones_distintas": title_strategy.distinct_emotions, "ganchos": hooks, "filtro": title_strategy.wow_filter},
        "miniaturas": {"estrategia": thumbnail_strategy.id,
                       "solo_texto": {"palabras": _as_int_range(thumbnail_strategy.text_only.words),
                                      "renglones": _as_int_range(thumbnail_strategy.text_only.lines),
                                      "maximo_por_renglon": thumbnail_strategy.text_only.max_chars_per_line},
                       "con_imagen": {"palabras": _as_int_range(thumbnail_strategy.with_image.words)},
                       "criterios_imagen": thumbnail_strategy.image_criteria,
                       "no_repetir_del_titular_de_pareja": (
                           f"no word of {thumbnail_strategy.min_shared_word_length} or more letters from the paired title")},
        "descripcion": {"estrategia": description_strategy.id, "capitulos_minimo": description_strategy.chapters.min_count,
                        "separacion_minima_segundos": description_strategy.chapters.min_gap_seconds,
                        "maximo_caracteres": description_strategy.max_chars},
        "plataformas": {"estrategia": platform_strategy.id, "facebook_primera_linea_maximo": platform_strategy.facebook_first_line_max_chars,
                        "tiktok_maximo": platform_strategy.tiktok_caption_max_chars,
                        "hashtags_prohibidos": list(platform_strategy.forbidden_hashtags)},
        "etiquetas": {"estrategia": tag_strategy.id, "youtube_tags": _as_int_range(tag_strategy.youtube_tags),
                      "youtube_tags_maximo_caracteres": tag_strategy.youtube_tags_max_chars,
                      "hashtags_obligatorios": {k: list(v) for k, v in s.category.required_hashtags.items()},
                      "hashtags_youtube": _as_int_range(tag_strategy.youtube_hashtags),
                      "tiktok": _as_int_range(tag_strategy.tiktok_hashtags), "facebook": _as_int_range(tag_strategy.facebook_hashtags)},
        "comentario_fijado": {"estrategia": pinned_strategy.id, "apertura": pinned_strategy.opener, "preguntas": pinned_strategy.questions,
                              "maximo_caracteres": pinned_strategy.max_chars,
                              "aperturas_prohibidas": list(pinned_strategy.forbidden_openers), "tono": list(pinned_strategy.tone)},
        "agradecimiento": {"estrategia": gratitude_strategy.id, "variantes": sorted(gratitude_strategy.variants)},
    }


def _thumbnail_family(design_id: str) -> str | None:
    from src.core.agente import designs
    module = designs.optional(design_id)
    return getattr(module, "THUMBNAIL_FAMILY", None) if module else None


def thumbnail_components(design_id: str) -> list[dict]:
    """Los tres componentes de miniatura, tal como están en el catálogo de Showcase del diseño."""
    if _thumbnail_family(design_id) == "atlas":
        # El renderizador nativo de estas dos plantillas adapta el paquete v2 a
        # common.tabloid para las tres opciones. El catálogo canónico pertenece
        # al diseño compartido Atlas, no a los catálogos de sus escenas.
        from src.core.agent.registry import definition_file
        path = definition_file(settings.templates_dir, "atlas", catalog=True)
        entries = {e["name"]: e for e in json.loads(path.read_text(encoding="utf-8")).get("entries", [])}
        entry = entries.get("common.tabloid")
        if entry is None:
            raise ValueError("The shared thumbnail component is missing")
        params = {key: {k: spec[k] for k in ("type", "required", "options", "min", "max")
                        if spec.get(k) is not None}
                  for key, spec in entry.get("params", {}).items()}
        return [{"opcion": option, "componente": entry["name"], "nombre": entry.get("label", ""),
                 "resumen": "Miniatura del video", "uso": "texto" if option == "A" else "texto e imagen",
                 "parametros": params, "ejemplo": {"text": "TÍTULO DE EJEMPLO"}}
                for option in THUMBNAIL_OPTIONS]
    from src.core.agent.registry import definition_file
    path = definition_file(settings.templates_dir, design_id, catalog=True)
    entries = {e["name"]: e for e in json.loads(path.read_text(encoding="utf-8")).get("entries", [])}
    result = []
    from src.core.agente.designs.rough_catalog import storyboard_profile

    kit_openings = design_id in {"rough", "imperio"} or storyboard_profile(design_id) is not None
    if design_id == "imperio":
        from src.core.agente.designs.rough_catalog import components
        entries = components(design_id)
    names = ({"A": f"{design_id}.introv1", "B": f"{design_id}.introv2", "C": "common.tabloid"}
             if kit_openings else THUMBNAIL_COMPONENTS)
    for option in THUMBNAIL_OPTIONS:
        entry = entries.get(names[option])
        if entry is None:
            continue
        if kit_openings:
            # El catálogo contiene ejemplos editoriales y rutas internas. Solo se exponen
            # metadatos del contrato y un ejemplo genérico seguro para el cliente.
            params = {key: {k: spec[k] for k in ("type", "required", "options", "min", "max")
                            if spec.get(k) is not None}
                      for key, spec in entry.get("params", {}).items()}
            example_data = {"text": "TÍTULO DE EJEMPLO"}
            if option == "B":
                example_data["src"] = "id-de-imagen"
            result.append({"opcion": option, "componente": entry["name"], "nombre": entry.get("label", ""),
                        "resumen": entry.get("summary", ""), "uso": "", "parametros": params,
                        "ejemplo": example_data})
            continue
        result.append({
            "opcion": option,
            "componente": entry["name"],
            "nombre": entry.get("label", ""),
            "resumen": entry.get("summary", ""),
            "uso": (entry.get("data") or {}).get("uso", ""),
            "parametros": {k: {kk: vv for kk, vv in v.items() if vv not in (None, "")}
                           for k, v in entry.get("params", {}).items()},
            "ejemplo": entry.get("example", {}),
        })
    return result



def publication_example():
    return {
        'titulos': {'youtube': [{'opcion': 'A', 'texto': 'Título de ejemplo', 'estrategia': 1, 'emocion': 'emoción de la estrategia'}],
                    'elegido': 'A', 'facebook': {'titulo': 'Título para Facebook', 'primera_linea': 'Primera línea de ejemplo'},
                    'tiktok': {'texto': 'Texto breve con pregunta de ejemplo'}},
        'miniatura': {'elegida': 'B', 'texto': {'lineas': ['PRIMERA LÍNEA', 'SEGUNDA LÍNEA'], 'resaltado': '', 'pareja': 'A'},
                      'texto_imagen': {'texto': 'TEXTO DE EJEMPLO', 'imagen': 'id-de-imagen', 'lado': 'right',
                                       'composicion': 'Composición de ejemplo', 'pareja': 'A',
                                       'revision': [{'imagen': 'id-de-imagen', 'veredicto': 'elegida',
                                                     'razon': 'Explica la pertinencia de la imagen.'}]},
                      'tabloide': None},
        'descripcion': {'gancho': 'Gancho del tema con los hechos investigados.', 'contexto': 'Contexto basado en la investigación.',
                        'reflexion': 'Reflexión para el público.', 'pregunta': '¿Qué opinas del tema?',
                        'capitulos': [{'segmento': 's01', 'titulo': 'Primer tema'}]},
        'etiquetas': {'youtube': ['tema'], 'hashtags_youtube': ['#tema'], 'tiktok': ['#tema'], 'facebook': ['#tema']},
        'comentario_fijado': 'Dato verificado y preguntas para el público.'}


def publication_context(root: Path, *, design_id: str, category: str, example_payload: dict, segments: list[dict],
                        strategies: ActiveStrategies | None = None) -> dict:
    """Lo que la IA necesita para escribir la publicación: reglas, componentes, medios, segmentos y ejemplo."""
    strategies = strategies or active_strategies(category)
    licenses = _read_json(root / "licencias.json", {"medios": []}).get("medios", [])
    from src.core.agente.designs.rough_catalog import storyboard_profile

    if design_id == "rough" or storyboard_profile(design_id) is not None or _thumbnail_family(design_id) == "atlas":
        licenses = [media for media in licenses if str(media.get("archivo", "")).lower().endswith(".jpg")]
    return {
        "categoria": category,
        "reglas": publication_rules(strategies),
        "miniaturas": thumbnail_components(design_id),
        **({"thumbnail_library": {
            "tool": "list_thumbnail_recipes",
            "detail_tool": "get_thumbnail_recipe",
            "option_count": thumbnail_catalog.option_count(category, design_id),
            "field": "recipe_thumbnails",
            "instructions": (
                "Call list_thumbnail_recipes. Start with the requested recipe if present, then try "
                "the preferred_recipe_ids in order and the remaining recipes appropriate to this episode. "
                "Read each guide and use distinct recipes. Submit recipe_thumbnails instead of miniatura. "
                "Use A and B; also submit C when option_count is three and a third recipe fits. "
                "Keep an explicit request selected. Explain any skipped preference whose requirements cannot be met. "
                "Fill the editorial text and image fields from this episode. Images use accepted media IDs. "
                "The existing opening remains part of the storyboard."
            ),
            "example": {"chosen": "A", "options": [
                {"option": "A", "recipe_id": "<first recipe>", "inputs": {"texts": {}, "images": {}}},
                {"option": "B", "recipe_id": "<second recipe>", "inputs": {"texts": {}, "images": {}}},
            ]},
        }} if thumbnail_catalog.scoped_entries(category, design_id) else {}),
        "medios": [{"id": media["id"], "muestra": media.get("muestra", ""), "credito": media.get("credito", ""),
                    "licencia": media.get("licencia", "")} for media in licenses],
        "segmentos": segments,
        "ejemplo": example_payload,
    }


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ── mapeo a paquete v2 ──────────────────────────────────────────────────────

_MCP_FIELD_PATHS = (
    ("thumbnail.text_only", "miniatura.texto"),
    ("thumbnail.with_image", "miniatura.texto_imagen"),
    ("thumbnail.tabloid", "miniatura.tabloide"),
    ("thumbnail.chosen", "miniatura.elegida"),
    ("thumbnail", "miniatura"),
    ("titles.youtube", "titulos.youtube"),
    ("titles.facebook", "titulos.facebook"),
    ("titles.tiktok", "titulos.tiktok"),
    ("titles.chosen", "titulos.elegido"),
    ("description.chapters", "descripcion.capitulos"),
    ("description", "descripcion"),
    ("tags", "etiquetas"),
    ("pinned_comment", "comentario_fijado"),
    ("sources", "fuentes"),
    ("credits", "creditos"),
)


def map_mcp_field(path: str) -> str:
    """Traduce una ruta del paquete v2 a la ruta de la entrega que escribe la IA."""
    for origen, destino in _MCP_FIELD_PATHS:
        if path == origen or path.startswith(origen + ".") or path.startswith(origen + "["):
            return destino + path[len(origen):]
    return "publicacion" if not path else path


def _validation_errors(exc: ValidationError) -> list[dict]:
    return [{"campo": map_mcp_field(".".join(str(p) for p in e["loc"])), "problema": e["msg"][:200]}
            for e in exc.errors()[:30]]


def _media_filename(media_id: str | None) -> str | None:
    return f"{media_id}.jpg" if media_id else None


def _format_sources(research: list[dict]) -> list[str]:
    result = []
    for source in research:
        parts = [str(source.get("titulo", "")).strip(), str(source.get("fecha", "")).strip(), str(source.get("url", "")).strip()]
        result.append(" · ".join(p for p in parts if p))
    return result


def _format_credits(licenses: list[dict]) -> list[str]:
    result = []
    for media in licenses:
        filename = Path(str(media.get("archivo", media.get("id", "")))).name
        result.append(f"{filename} — {media.get('credito', '')} · {media.get('licencia', '')} · {media.get('url', '')}")
    return result


def build_package_data(payload: PublicationInput, *, category: str, segment_starts: dict[str, float],
                  research: list[dict], licenses: list[dict]) -> dict:
    """Arma el paquete v2 (datos) a partir de la entrega de la IA y de lo que ya sabe el servidor."""
    thumbnail_data = payload.thumbnail
    image_thumbnail = thumbnail_data.text_image if thumbnail_data else None
    tabloid = thumbnail_data.tabloid if thumbnail_data else None
    chapters = []
    opening_start = min(segment_starts.values(), default=0.0)
    for chapter in payload.description.chapters:
        if chapter.segment not in segment_starts:
            raise StageError([{"campo": "descripcion.capitulos", "problema": f"segment {chapter.segment} does not exist in the script"}])
        start = segment_starts[chapter.segment]
        # The opening chapter begins at playback time zero, including the lead before the first spoken word.
        chapters.append({"at": _format_mmss(0 if start == opening_start else start), "title": chapter.title})
    chapters = sorted({chapter["at"]: chapter for chapter in chapters}.values(), key=lambda chapter: _parse_seconds(chapter["at"]))
    if thumbnail_data is None and payload.recipe_thumbnails is None:
        raise StageError([{"campo": "miniatura", "problema": "thumbnail proposals are required"}])
    thumbnail = {
        "text_only": {"lines": thumbnail_data.text.lines, "highlight": thumbnail_data.text.highlight, "pair_title": thumbnail_data.text.pair},
        "with_image": {"text": image_thumbnail.text, "image": _media_filename(image_thumbnail.image),
                       "composition": image_thumbnail.composition, "pair_title": image_thumbnail.pair,
                       "image_side": image_thumbnail.side,
                       "image_review": [{"image": _media_filename(review.image), "verdict": review.verdict, "reason": review.reason}
                                        for review in image_thumbnail.review]},
        "chosen": THUMBNAIL_CHOICE_FIELDS[thumbnail_data.chosen],
        "kicker": "",
    } if thumbnail_data is not None else {
        "text_only": {"lines": [proposals.headline(payload.recipe_thumbnails.options[0]) or payload.titles.youtube[0].text],
                      "highlight": "", "pair_title": payload.titles.chosen},
        "with_image": {"text": payload.titles.youtube[0].text, "image": None, "composition": "",
                       "pair_title": payload.titles.chosen},
        "chosen": "text_only",
        "kicker": "",
    }
    if tabloid is not None:
        thumbnail["tabloid"] = {
            "text": tabloid.text, "image": _media_filename(tabloid.image), "image_side": tabloid.side,
            "accent": tabloid.accent, "bullet": tabloid.figure, "palette": tabloid.palette,
            "mode": tabloid.mode, "marker": tabloid.show_brand, "focus": tabloid.focus, "pair_title": tabloid.pair,
            "image_review": [{"image": _media_filename(review.image), "verdict": review.verdict, "reason": review.reason}
                             for review in tabloid.review],
        }
    titles_data = payload.titles
    return {
        "schema_version": 2,
        "category": category,
        "preserve_opening": True,
        "thumbnail": thumbnail,
        **({"recipe_thumbnails": payload.recipe_thumbnails.model_dump(mode="json")}
           if payload.recipe_thumbnails is not None else {}),
        "titles": {
            "youtube": [{"option": x.option, "text": x.text, "strategy": x.strategy, "emotion": x.emotion}
                        for x in titles_data.youtube],
            "chosen": titles_data.chosen,
            "facebook": {"title": titles_data.facebook.title, "first_line": titles_data.facebook.first_line},
            "tiktok": {"caption": titles_data.tiktok.text},
        },
        "description": {
            "hook": payload.description.hook, "context": payload.description.context,
            "chapters": chapters, "reflection": payload.description.reflection,
            "question": payload.description.question, "gratitude": payload.description.gratitude,
            "gratitude_topic": payload.description.gratitude_topic,
        },
        "sources": _format_sources(research),
        "credits": _format_credits(licenses),
        "tags": {"youtube": payload.tags.youtube, "youtube_hashtags": payload.tags.youtube_hashtags,
                 "tiktok": payload.tags.tiktok, "facebook": payload.tags.facebook},
        "pinned_comment": payload.pinned_comment,
    }


def validate_package(root: Path, data: dict, *, category: str, duration: float | None,
            strategies: ActiveStrategies | None = None) -> tuple[PublishPackage, list[dict]]:
    """Valida el paquete con las reglas de la app: (paquete, avisos). Lanza StageError con los errores por campo."""
    try:
        package = PublishPackage.model_validate(data)
    except ValidationError as exc:
        raise StageError(_validation_errors(exc)) from None
    strategies = strategies or active_strategies(category)
    issues = check_package(package, strategies, root, duration)
    errors = [{"campo": map_mcp_field(i.field), "problema": i.message[:300]} for i in issues if i.level == "error"]
    if errors:
        raise StageError(errors[:40])
    warnings = [{"campo": map_mcp_field(i.field), "problema": i.message[:300]} for i in issues if i.level != "error"]
    return package, warnings


def description_size_errors(record: dict) -> list[dict]:
    """La descripción de YouTube ya compuesta (con fuentes y créditos) mide bytes UTF-8, no caracteres."""
    from src.core.explainer.catalog import get_video
    from src.core.explainer.editions.attribution import description_issues
    video = get_video(record["video_id"])
    if video is None:
        return []
    hint = " El límite es en bytes UTF-8, no en caracteres: el japonés y el chino ocupan 3 por carácter, y el servidor añade fuentes y créditos al final."
    return [{"campo": "descripcion", "problema": (issue + hint)[:420]} for issue in description_issues(video.youtube_description)]


def validate_final_package(root: Path, record: dict, *, duration: float) -> None:
    """Comprueba el paquete guardado con las mismas reglas que usa la revisión de la app."""
    from src.core.explainer.catalog import get_video
    from src.core.explainer.publishing.store import load_package
    from src.core.explainer.publishing.strategies import strategies_for_review

    try:
        package = load_package(root)
        video = get_video(record["video_id"])
        if package is None or video is None or Path(video.path).resolve() != root.resolve():
            raise ValueError("The publication package or video is missing")
        issues = check_package(package, strategies_for_review(video), root, duration)
    except Exception as exc:
        raise StageError([{"campo": "publicacion", "problema": "could not validate the saved package"}]) from exc
    errors = [{"campo": map_mcp_field(i.field), "problema": i.message[:300]}
              for i in issues if i.level == "error"] + description_size_errors(record)
    if errors:
        raise StageError(errors[:40])


def segment_start_times(segments: list[tuple[str, float, float]]) -> dict[str, float]:
    return {sid: t0 for sid, t0, _t1 in segments}


async def deliver(producer, record: dict, root: Path, body: dict, *, category: str, design_id: str,
                   segment_starts: dict[str, float], duration: float | None, research: list[dict],
                   licenses: list[dict], strategies: ActiveStrategies | None = None) -> dict:
    """Valida la publicación de la IA, guarda el paquete v2 y deja las miniaturas renderizándose."""
    from src.core.agente import flow
    from src.core.explainer import runtime
    from src.core.task_ownership import task_is_owned
    async with runtime.named_lock(f"agente-publicacion-{record['production_id']}"):
        current = producer.get(record["production_id"])
        if task_is_owned("agente-post", record["production_id"]) or current.get("agente_stage") != "publicacion" or current.get("agente_wait") != "input":
            raise StageError([{"campo": "job", "problema": "the publication stage is not available"}], "ERR_WRONG_STAGE")
        try:
            payload = PublicationInput.model_validate(body)
        except ValidationError as exc:
            raise StageError(_validation_errors(exc)) from None
        if payload.recipe_thumbnails is not None:
            try:
                selection = proposals.prepare(root, payload.recipe_thumbnails, category_id=category,
                                              design_id=design_id, licenses=licenses)
            except (OSError, ValueError) as exc:
                raise StageError([{"campo": "recipe_thumbnails", "problema": str(exc)}]) from exc
            payload = payload.model_copy(update={"recipe_thumbnails": selection})
        data = build_package_data(payload, category=category, segment_starts=segment_starts, research=research, licenses=licenses)
        strategies = strategies or active_strategies(category)
        package, warnings = validate_package(root, data, category=category, duration=duration, strategies=strategies)
        save_package(root, package, strategies)
        if size_errors := description_size_errors(record):
            raise StageError(size_errors)
        await flow.launch_owned_post(producer, record["production_id"], "publicacion", agente_stage="publicacion", agente_wait="running",
                                     agente_post="running", agente_post_kind="publicacion", state="incomplete",
                                     phase="miniaturas", error=None, agente_msg="")
    return {"etapa": "miniaturas", "estado": "processing", "siguiente": "consultar_trabajo",
            "avisos": warnings[:20]}



# ── miniaturas en segundo plano ─────────────────────────────────────────────

_TASKS: dict[str, asyncio.Task] = {}


def start_render(producer, production_id: str) -> None:
    task = asyncio.create_task(_render_thumbnails(producer, production_id))
    _TASKS[production_id] = task
    task.add_done_callback(lambda _t: _TASKS.pop(production_id, None))


async def _render_thumbnails(producer, production_id: str) -> None:
    from src.core.agente import flow, review
    from src.core.explainer import thumbnails
    from src.core.explainer.catalog import get_video

    record = producer.get(production_id)
    root = flow.root_of(producer, record)
    try:
        async with review.review_lock():
            package = json.loads((root / "publish.json").read_text(encoding="utf-8"))
            hook = getattr(flow.adapter(record), "prepare_publication", None)
            recipe_selection = package.get("recipe_thumbnails")
            if hook is not None and recipe_selection is None:
                await hook(producer, record, root)
            options = (tuple(item["option"] for item in recipe_selection["options"]) if recipe_selection else
                       ("A", "B") + (("C",) if package.get("thumbnail", {}).get("tabloid") else ()))
            video = get_video(record["video_id"])
            if video is None:
                raise RuntimeError("video not found in the catalog")
            if variants := thumbnails.youtube_specs(video):
                from src.core.explainer import static_thumbnails

                await asyncio.to_thread(static_thumbnails.validate, video, variants, options)
            else:
                files = await thumbnails.render(video, options=options, orientation="16x9")
                specs = thumbnails.intro_specs(video)
                missing_options = [
                    option for option in options
                    if option not in files or option not in specs or not thumbnails.capture_current(video, option, specs[option])
                ]
                if missing_options:
                    raise RuntimeError(f"thumbnails were not rendered: {missing_options}")
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            await flow.finish(producer, record, root, duration=float(manifest.get("duration_seconds") or 0))
    except StageError as exc:
        logger.warning("agente_publicacion_final_invalida", production_id=production_id, fields=exc.fields)
        await producer._update(production_id, agente_post="done", agente_post_kind="publicacion",
                               agente_stage="publicacion", agente_wait="input", state="incomplete",
                               phase="publicacion", agente_msg="The saved package failed final review; correct the publication.",
                               error=None)
    except Exception as exc:  # noqa: BLE001 - al asistente solo llega el motivo general
        logger.error("agente_miniaturas_fallo", production_id=production_id, error=repr(exc)[:400])
        await producer._update(production_id, agente_post="failed", agente_post_kind="publicacion",
                               agente_wait="failed", state="failed",
                               agente_msg="Thumbnail rendering failed; use retry.",
                               error="Could not render the thumbnails; use retry")


# Spanish Python names remain as compatibility aliases. Payload field names above are the MCP wire contract.
OPCIONES = THUMBNAIL_OPTIONS
ELEGIDA_A_CAMPO = THUMBNAIL_CHOICE_FIELDS
COMPONENTES = THUMBNAIL_COMPONENTS
MAX_CAPITULOS = MAX_CHAPTERS
_VIEW = _VIEW_PATH
Opcion = ThumbnailOption
TituloYouTube = YouTubeTitle
Titulos = Titles
TextoSolo = TextOnlyThumbnail
RevisionImagen = ImageReview
TextoImagen = ImageThumbnail
Tabloide = Tabloid
Miniatura = Thumbnail
Capitulo = Chapter
Descripcion = Description
Etiquetas = Tags
PublicacionIn = PublicationInput
_mmss = _format_mmss
_segundos = _parse_seconds
_en_rango = _as_int_range
reglas = publication_rules
componentes = thumbnail_components
example = publication_example
_leer = _read_json
campo_mcp = map_mcp_field
_errores_pydantic = _validation_errors
_lineas_fuentes = _format_sources
lanzar_render = start_render
_renderizar = _render_thumbnails


def contexto(root: Path, *, design_id: str, categoria: str, ejemplo: dict, segmentos: list[dict],
             estrategias: ActiveStrategies | None = None) -> dict:
    return publication_context(root, design_id=design_id, category=categoria, example_payload=ejemplo,
                               segments=segmentos, strategies=estrategias)


def paquete_datos(payload: PublicationInput, *, categoria: str, inicios: dict[str, float],
                  research: list[dict], licencias: list[dict]) -> dict:
    return build_package_data(payload, category=categoria, segment_starts=inicios,
                              research=research, licenses=licencias)


def validar(root: Path, data: dict, *, categoria: str, duration: float | None,
            estrategias: ActiveStrategies | None = None) -> tuple[PublishPackage, list[dict]]:
    return validate_package(root, data, category=categoria, duration=duration, strategies=estrategias)


def validar_final(root: Path, rec: dict, *, duration: float) -> None:
    return validate_final_package(root, rec, duration=duration)


def _archivo(medio: str | None) -> str | None:
    return _media_filename(medio)


def _lineas_creditos(licencias: list[dict]) -> list[str]:
    return _format_credits(licencias)


def inicios_de(segmentos: list[tuple[str, float, float]]) -> dict[str, float]:
    return segment_start_times(segmentos)


async def entregar(producer, rec: dict, root: Path, body: dict, *, categoria: str, design_id: str,
                   inicios: dict[str, float], duration: float | None, research: list[dict],
                   licencias: list[dict], estrategias: ActiveStrategies | None = None) -> dict:
    return await deliver(producer, rec, root, body, category=categoria, design_id=design_id,
                         segment_starts=inicios, duration=duration, research=research,
                         licenses=licencias, strategies=estrategias)


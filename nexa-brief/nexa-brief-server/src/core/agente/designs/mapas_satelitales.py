"""Adaptador MCP de Mapas Satelitales.

El diseño, sus estilos y las capacidades salen del Showcase. Este módulo traduce
un plan tipado a la escena nativa del motor y deja la preparación/validación
final al contrato compartido de Showcase; no implementa ni copia el motor.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any

from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of

NAME = "mapas_satelitales"
DESIGN = "mapas-satelitales"
PUBLISHES_BY_STAGE = True
STRICT_REVIEW = True
BACKGROUND_MEDIA = True
THUMBNAIL_FAMILY = "atlas"
REVIEW_FORMATS = ("16x9", "9x16")
_ID = re.compile(r"^[a-z][a-z0-9_]{1,29}$")
_SUPPORTED_PREFIXES = ("map.layer.", "map.transition.")
_SUPPORTED_EXACT = {
    "map.camera.key", "map.place", "map.region", "map.satellite", "proto.intro",
    "proto.captions", "proto.media-window",
}
_PLAN_KEYS = {"lugares", "regiones", "satelites", "ventanas", "intro", "captions", "segmentos"}
_SEGMENT_KEYS = {"id", "camara", "capas"}
_CAMERA_KEYS = {"ancla", "campos"}
_LAYER_KEYS = {"pieza", "ancla", "salida", "parametros"}


def _native():
    from src.core.explainer import native_production
    return native_production


def _showcase():
    return _native().service()


def styles() -> dict:
    """Lista pública de estilos; el Showcase es la fuente única."""
    return _showcase().styles(DESIGN)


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


def _normal_word(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return "".join(ch for ch in normalized if not unicodedata.combining(ch) and ch.isalnum())


def _timed_transcript_rows(root: Path) -> list[dict]:
    try:
        data = json.loads((root / "assets/lyrics.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get("words") or [w for segment in data.get("segments", []) for w in segment.get("words", [])]
    else:
        return []
    return [row for row in rows if isinstance(row, dict)]


def _word_text(row: dict) -> str:
    return str(row.get("word", row.get("text", ""))).strip()


def _transcript_rows_for_segment(root: Path, segment_id: str) -> list[dict]:
    script_rows = _script(root).get("segments", [])
    words = _timed_transcript_rows(root)
    if not isinstance(script_rows, list):
        return []
    cursor = 0
    for i, row in enumerate(script_rows, 1):
        count = len(str(row.get("text", "")).split())
        group = words[cursor:cursor + count]
        cursor += count
        ident = str(row.get("id") or f"s{i:02d}")
        if ident == segment_id:
            return group
    return []


def _words_for_segment(root: Path, segment_id: str) -> list[str]:
    return [_word_text(row) for row in _transcript_rows_for_segment(root, segment_id)]


def _resolve_anchor(root: Path, anchor: Any, field: str, segment_id: str) -> float:
    if not isinstance(anchor, str) or not anchor.startswith("@") or len(anchor) > 200:
        raise StageError([{"campo": field, "problema": "use an exact spoken phrase preceded by @"}])
    phrase, occurrence, at_end, offset = _anchor_phrase(anchor)
    wanted = [_normal_word(word) for word in phrase.split()]
    wanted = [word for word in wanted if word]
    rows = _transcript_rows_for_segment(root, segment_id)
    transcript = [_normal_word(_word_text(row)) for row in rows]
    hits = _phrase_hits(transcript, wanted)
    if not wanted or not hits:
        raise StageError([{"campo": field, "problema": "the phrase does not appear in the transcript"}])
    selected_occurrence = 1 if occurrence is None else occurrence
    if selected_occurrence < 1 or selected_occurrence > len(hits) or abs(offset) > 10:
        raise StageError([{"campo": field, "problema": "use a valid occurrence and an offset between -10 and 10 seconds"}])
    first_index = hits[selected_occurrence - 1]
    first, last = rows[first_index], rows[first_index + len(wanted) - 1]
    try:
        start = float(first.get("start", first.get("t")))
        end = float(last.get("end", last.get("start", last.get("t"))))
        resolved = (end if at_end else start) + offset
    except (TypeError, ValueError):
        raise StageError([{"campo": field, "problema": "the voice has no usable timing for this anchor"}]) from None
    if not all(math.isfinite(value) for value in (start, end, resolved)):
        raise StageError([{"campo": field, "problema": "the voice has no usable timing for this anchor"}])
    return resolved


def _anchor_phrase(anchor: str) -> tuple[str, int | None, bool, float]:
    suffix = re.search(r"(?:#(\d+))?(:end)?([+-]\d+(?:\.\d+)?)?$", anchor[1:])
    if not suffix:
        return anchor[1:].strip(), None, False, 0.0
    phrase = anchor[1:1 + suffix.start()].strip()
    occurrence = int(suffix.group(1)) if suffix.group(1) else None
    at_end = suffix.group(2) is not None
    offset = float(suffix.group(3)) if suffix.group(3) else 0.0
    return phrase, occurrence, at_end, offset


def _phrase_hits(words: list[str], wanted: list[str]) -> list[int]:
    if not wanted:
        return []
    return [index for index in range(len(words) - len(wanted) + 1)
            if words[index:index + len(wanted)] == wanted]


def _validate_global_anchor(root: Path, anchor: Any, field: str) -> str:
    if not isinstance(anchor, str) or not anchor.startswith("@") or len(anchor) > 200:
        raise StageError([{"campo": field, "problema": "use an exact spoken phrase preceded by @"}])
    phrase, occurrence, _at_end, offset = _anchor_phrase(anchor)
    wanted = [_normal_word(word) for word in phrase.split()]
    spoken = []
    for i, row in enumerate(_script(root).get("segments", []), 1):
        ident = str(row.get("id") or f"s{i:02d}")
        spoken.extend(_normal_word(word) for word in _words_for_segment(root, ident))
    hits = _phrase_hits(spoken, wanted)
    if not wanted or not hits:
        raise StageError([{"campo": field, "problema": "the phrase does not appear in the transcript"}])
    if (occurrence is not None and (occurrence < 1 or occurrence > len(hits))) or abs(offset) > 10:
        raise StageError([{"campo": field, "problema": "use a valid occurrence and an offset between -10 and 10 seconds"}])
    return anchor


def _script(root: Path) -> dict:
    try:
        return json.loads((root / "assets/script.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _read(root: Path, relative: str, fallback):
    try:
        return json.loads((root / relative).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


def _duration(root: Path) -> float:
    lyrics = _read(root, "assets/lyrics.json", {})
    metadata = lyrics.get("metadata", {}) if isinstance(lyrics, dict) else {}
    value = metadata.get("duration")
    if value is not None:
        return float(value)
    rows = lyrics.get("segments", []) if isinstance(lyrics, dict) else []
    ends = [float(row.get("end", 0)) for row in rows if isinstance(row, dict)]
    return max(ends, default=0.0)


def characters() -> list[dict]:
    return []


def durations() -> dict:
    return {"prueba_corta_min": [2, 2], "normal_min": [5, 30]}


def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    if minutes is None:
        return None, False, []
    if minutes == 2:
        return minutes, True, []
    if 5 <= minutes <= 30:
        return minutes, False, []
    return minutes, False, [{"campo": "duracion_min", "problema": "use 2 for a short test or 5 to 30 minutes"}]


async def create(producer, *, category, design, topic, description, minutes, short, character, style: str | None = None,
                 creation_key=None, request_digest=None) -> dict:
    """Prepara el episodio con el productor y el motor nativo compartido."""
    rec = await producer.submit(
        category_path=category, design=design, topic=topic, description=description,
        agent="claude", minutes=minutes, short_test=short, character_id=None,
        auto_record=False, not_before=flow.FAR_FUTURE, estilo=style,
        **flow.creation_options(creation_key, request_digest),
    )
    try:
        rec = await flow.open_record(producer, rec)
        root = root_of(producer, rec)
        _native().scaffold(rec, root)
        producer._prepare_video(rec, root)
    except Exception:
        await producer._update(rec["production_id"], state="failed", error="Could not prepare the map design")
        raise
    return rec


def research_limits() -> dict:
    return {"markdown_min_chars": 600, "markdown_max_chars": 20000, "fuentes_min": 3, "fuentes_max": 25}


def validate_research(rec: dict, markdown: str, sources: list[dict]) -> list[dict]:
    """Exige una tabla de hechos con referencias a las fuentes que se entregan."""
    urls = [source["url"] for source in sources]
    facts = set()
    for line in markdown.splitlines():
        match = re.match(r"^\|\s*(\d+)\s*\|", line)
        if match and any(url in line for url in urls):
            facts.add(match.group(1))
    if len(facts) < 8:
        return [{"campo": "markdown", "problema": "include at least 8 numbered facts linked to the submitted sources"}]
    return []


def media_limits() -> dict:
    return {"imagenes_min": 1, "imagenes_max": 24, "imagenes_por_llamada": 12,
            "clips_max": 0, "clips_por_llamada": 0,
            "licencias_permitidas": ["Dominio Público", "CC0", "CC BY", "CC BY-SA", "Pexels", "Pixabay"]}


def media_complete(rec: dict, images: int, clips: int) -> bool:
    limits = media_limits()
    return limits["imagenes_min"] <= images <= limits["imagenes_max"] and clips == 0


def _docs(stage: str) -> str:
    from src.core.agente.designs import docs
    from src.core.agente.designs.english_guidance import translate_guidance
    path = kit() / "mcp" / f"{stage}.md"
    sections = {"investigacion": ["1.", "2.", "3."], "guion": ["1.", "2.", "3."],
                "medios": ["1.", "2.", "3."], "escenas": ["1.", "2.", "3.", "4.", "5.", "6.", "7."]}
    return translate_guidance("mapas-satelitales", stage, docs.read(path, sections[stage]))


def kit() -> Path:
    return settings.templates_dir / "nodeatlas/mapas-satelitales/_mapas"


def _base(rec: dict) -> str:
    return (f"Video about «{rec.get('topic', 'the topic')}». Details: {rec.get('description') or 'none'}. "
            f"Today is {date.today().isoformat()}. Write editorial content in Latin American Spanish and distinguish confirmed facts from hypotheses.")


def _narrative(rec: dict):
    from src.core.explainer import narrative
    return narrative.get_service().get(rec["narrative_id"]) if rec.get("narrative_id") else None


def _script_targets(rec: dict) -> dict:
    from src.core.explainer.producer import KIT_DIR
    path = KIT_DIR / "tools/lengths.py"
    spec = importlib.util.spec_from_file_location("agente_mapas_satelitales_lengths", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    script = {"target_minutes": rec.get("target_minutes"), "design": DESIGN}
    if rec.get("short_test"):
        script["format"] = "short_preparation"
    return module.of_script(script, DESIGN)


def _narrative_limits(rec: dict) -> dict:
    story = _narrative(rec)
    if not story:
        return {"actos": [], "reglas_del_guion": []}
    from src.core.agente.designs import docs
    from src.core.explainer.narrative.prompts import script_level_rules
    acts = [{"id": act.id, "funcion": act.function, "intensidad": act.intensity,
             "reglas": [rule for rule in act.rules if not docs.INTERNAL.search(rule)],
             "tonos": story.voice.allowed_tones.get(act.id, [])} for act in story.spoken_acts]
    level = rec.get("title_level")
    level_rules = [rule for rule in script_level_rules(story, level) if not docs.INTERNAL.search(rule)]
    question = None
    if story.question:
        question = {"acto": story.question.act, "max_palabras": story.question.screen_max_words,
                    "tono": story.question.tone, "campo": "on_screen_question",
                    "regla": "una pregunta que termina en ? y aparece en el acto hablado indicado"}
    result = {"actos": acts, "reglas_del_guion": level_rules}
    if question:
        result["pregunta_en_pantalla"] = question
    result["actos_obligatorios"] = story.checks.required_acts
    result["orden_de_actos"] = story.checks.order
    result["intensidad_apertura"] = story.checks.opening_intensity
    return result


def brief(rec: dict, stage: str, root: Path | None = None) -> dict:
    if stage == "publicacion":
        from src.core.agente.designs import atlas_publication
        return atlas_publication.brief(rec, root)
    base = _base(rec)
    if stage == "investigacion":
        return {"etapa": stage, "instrucciones": base + " Research the main facts, historical context and consequences. Submit a table of numbered facts, each linked to a source in the final list. Provide verifiable sources and access dates for figures, dates, borders and positions. Include official or primary sources when available.\n\n" + _docs(stage), "limites": research_limits()}
    if stage == "guion":
        targets = _script_targets(rec)
        narrative_limits = _narrative_limits(rec)
        return {"etapa": stage, "instrucciones": base + " Write spoken text in ordered segments with IDs s01, s02 and so on. Each segment includes id, text and tone; when the narrative specifies acts, also include act and intensity where appropriate. Each block must add a concrete fact or consequence. Map style is selected separately; do not include technical directions or publication content.\n\n" + _docs(stage),
                "limites": {"segmentos": targets["segments"], "palabras": targets["words"],
                            "actos": narrative_limits.get("actos", []), "reglas_del_guion": narrative_limits.get("reglas_del_guion", []),
                            "actos_obligatorios": narrative_limits.get("actos_obligatorios", []),
                            "orden_de_actos": narrative_limits.get("orden_de_actos", []),
                            "intensidad_apertura": narrative_limits.get("intensidad_apertura"),
                            "pregunta_en_pantalla": narrative_limits.get("pregunta_en_pantalla")}}
    if stage == "medios":
        return {"etapa": stage, "instrucciones": base + " Find real images corresponding to the places and facts explained. For each provide a short ID, direct link, accurate description, author, license and credit. Accept only Public Domain, CC0, CC BY, CC BY-SA, Pexels or Pixabay. Do not use video clips.\n\n" + _docs(stage), "limites": media_limits()}
    selected = str(rec.get("estilo") or styles().get("default") or "")
    caps = capabilities(selected)
    return {
        "etapa": "escenas",
        "instrucciones": base + f" The selected style is {selected}. Design the map journey using the attached catalog's components and fields. Submit one plan per segment, with cameras and layers anchored to exact spoken phrases. Segment IDs must follow script order. Declare custom places and regions when needed. Use only accepted image IDs; the server creates file references and attributions. Media windows accept only photos anchored to the voice; never submit paths, URLs, manual credits or clips. Additional satellite images also require an accepted ID and valid geographic bounds. Do not write code or a complete scene: the server builds and validates the scene.\n\n" + _docs(stage),
        "limites": {
            "estilo": selected, "piezas": caps["piezas"],
            "ventanas": {"max": 24, "duracion_s": [0.5, 30], "tipo": "foto",
                         "proporciones": ["16:9", "4:5", "9:16", "1:1", "3:2", "2:3"]},
            "satelites": {"max": 8, "orden_bounds": ["oeste", "este", "sur", "norte"],
                          "rango_longitud": [-180, 180], "rango_latitud": [-90, 90]},
            "plan": {"lugares": {"Hito propio": [-67.0, -22.9]}, "regiones": {"Región local": {"poly": [[-70.2, -21.5], [-67.5, -21.5], [-67.5, -24.5]], "within": "Chile"}},
                     "intro": {"pieza": "proto.intro", "parametros": {"style": "v1", "text": "UNA HISTORIA EN EL MAPA", "dur": 5}},
                     "captions": {"pieza": "proto.captions", "parametros": {"maxWords": 4}},
                     "satelites": [{"pieza": "map.satellite", "parametros": {"id": "id-imagen-entregada", "bounds": [-71.0, -66.0, -25.0, -17.0]}}],
                     "ventanas": {"pieza": "proto.media-window", "parametros": {"items": [{"id": "id-imagen-entregada", "at": "@frase exacta", "dur": 7, "kind": "photo", "aspect": "4:5", "caption": "Pie breve"}]}},
                     "segmentos": [{"id": "s01", "camara": [{"ancla": "@1879", "campos": {"focus": ["Bolivia"], "dur": 2.4}}],
                                    "capas": [{"pieza": "map.layer.fill", "ancla": "@1879", "parametros": {"region": "Bolivia", "color": "#e3122a"}}]}]},
            "reglas": {"anclas": "exact transcript phrases preceded by @", "camara": "one every 3–8 seconds, without abrupt jumps", "medios": "use only accepted media IDs with license and credit; anchor photo windows to the voice"},
        },
    }


def _transcript_rows(root: Path) -> list[dict]:
    lyrics = _read(root, "assets/lyrics.json", {})
    rows = lyrics.get("segments", []) if isinstance(lyrics, dict) else []
    return rows if isinstance(rows, list) else []


def scene_context(root: Path, rec: dict) -> dict:
    script = _script(root).get("segments", [])
    lyric_rows = _transcript_rows(root)
    spoken = [word for row in lyric_rows if not row.get("outro") for word in row.get("words", [])]
    output, cursor = [], 0
    for i, row in enumerate(script, 1):
        words_count = len(str(row.get("text", "")).split())
        words = spoken[cursor:cursor + words_count]
        cursor += words_count
        item = {"segmento": row.get("id") or f"s{i:02d}", "texto_guion": str(row.get("text", "")),
                "transcripcion": " ".join(str(word.get("word", "")).strip() for word in words)}
        if words:
            item["inicio_s"] = round(float(words[0].get("start", 0)), 1)
            item["fin_s"] = round(float(words[-1].get("end", words[-1].get("start", 0))), 1)
        output.append(item)
    return {"segmentos": output, "duracion_s": round(_duration(root), 1),
            "imagenes_disponibles": _accepted_media_catalog(root)}


def _license_allowed(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    normalized = unicodedata.normalize("NFKD", value.casefold())
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    if "public domain" in normalized or "dominio publico" in normalized:
        return True
    if re.search(r"\bcc0(?:\s|$)", normalized) or "creative commons zero" in normalized:
        return True
    if "pexels" in normalized or "pixabay" in normalized:
        return True
    if re.search(r"\bcc by (?:nc|nd|sa nc|sa nd)(?:\s|$)", normalized):
        return False
    if re.search(r"\bcc by sa(?:\s|$)", normalized):
        return True
    if re.search(r"\bcc by(?:\s|$)", normalized) and not re.search(r"\bcc by (?:nc|nd)(?:\s|$)", normalized):
        return True
    return False


def _accepted_media_catalog(root: Path) -> list[dict]:
    manifest = _read(root, "licencias.json", {})
    rows = manifest.get("medios", []) if isinstance(manifest, dict) else []
    if not isinstance(rows, list):
        return []
    output = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        ident = row.get("id")
        path = root / "assets/media" / f"{ident}.jpg" if isinstance(ident, str) else None
        if (not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", ident) or
                not path or not path.is_file() or row.get("archivo") != f"assets/media/{ident}.jpg"):
            continue
        if (not _license_allowed(row.get("licencia")) or not isinstance(row.get("credito"), str) or
                not row["credito"].strip()):
            continue
        sample = row.get("muestra", "")
        if not isinstance(sample, str):
            continue
        output.append({"id": ident, "muestra": clean(sample, "imagen.muestra", max_len=300),
                       "credito": clean(row["credito"], "imagen.credito", max_len=300),
                       "licencia": clean(row["licencia"], "imagen.licencia", max_len=300)})
    return sorted(output, key=lambda row: row["id"])


def _accepted_image(root: Path, ident: Any, field: str) -> dict:
    if not isinstance(ident, str):
        raise StageError([{"campo": field, "problema": "use a submitted image ID with credit and an allowed license"}])
    for row in _accepted_media_catalog(root):
        if row["id"] == ident:
            return row
    raise StageError([{"campo": field, "problema": "the image must be submitted, credited and use an allowed license"}])


def _plan_object(value: Any, field: str, allowed: set[str]) -> dict:
    if not isinstance(value, dict):
        raise StageError([{"campo": field, "problema": "must be an object"}])
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise StageError([{"campo": f"{field}.{key}", "problema": "field not allowed"} for key in unknown[:20]])
    return value


def _component_params(catalog: dict, piece: Any, raw: Any, field: str, *, reserved: set[str] | None = None) -> tuple[Any, dict]:
    entry = _entry_for(catalog, piece, f"{field}.pieza")
    values = _validate_params(entry, raw, f"{field}.parametros", supplied_by_server=reserved)
    return entry, values


def _satellite_layers(root: Path, catalog: dict, raw_rows: Any) -> list[dict]:
    if not isinstance(raw_rows, list) or len(raw_rows) > 8:
        raise StageError([{"campo": "satelites", "problema": "submit at most 8 satellite images"}])
    output, seen = [], set()
    for index, raw in enumerate(raw_rows):
        field = f"satelites[{index}]"
        item = _plan_object(raw, field, {"pieza", "parametros"})
        entry = _entry_for(catalog, item.get("pieza"), f"{field}.pieza")
        if _entry_id(entry) != "map.satellite":
            raise StageError([{"campo": f"{field}.pieza", "problema": "select map.satellite"}])
        params = _plan_object(item.get("parametros", {}), f"{field}.parametros", {"id", "bounds"})
        ident = params.get("id")
        media = _accepted_image(root, ident, f"{field}.parametros.id")
        if ident in seen:
            raise StageError([{"campo": f"{field}.parametros.id", "problema": "do not repeat the same satellite image"}])
        seen.add(ident)
        bounds = params.get("bounds")
        if (not isinstance(bounds, list) or len(bounds) != 4 or
                any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) for value in bounds)):
            raise StageError([{"campo": f"{field}.parametros.bounds", "problema": "use [west longitude, east longitude, south latitude, north latitude]"}])
        west, east, south, north = bounds
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise StageError([{"campo": f"{field}.parametros.bounds", "problema": "bounds must be within Earth’s range and in increasing order"}])
        _, native_values = _component_params(catalog, "map.satellite", {"bounds": bounds}, field,
                                             reserved={"src"})
        output.append({"src": f"assets/media/{media['id']}.jpg", **native_values})
    return output


def _window_number(value: Any, field: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not minimum <= value <= maximum:
        raise StageError([{"campo": field, "problema": f"use a number between {minimum:g} and {maximum:g}"}])
    return value


def _media_windows(root: Path, catalog: dict, raw: Any) -> dict:
    if raw is None:
        return {"defaults": {}, "items": []}
    envelope = _plan_object(raw, "ventanas", {"pieza", "parametros"})
    entry = _entry_for(catalog, envelope.get("pieza"), "ventanas.pieza")
    if _entry_id(entry) != "proto.media-window":
        raise StageError([{"campo": "ventanas.pieza", "problema": "select proto.media-window"}])
    values = dict(_plan_object(envelope.get("parametros", {}), "ventanas.parametros",
                               set(_params(entry))))
    raw_items = values.pop("items", [])
    settings = _validate_params(entry, values, "ventanas.parametros", supplied_by_server={"overlaysUrl"})
    if not isinstance(raw_items, list) or len(raw_items) > 24:
        raise StageError([{"campo": "ventanas.parametros.items", "problema": "submit at most 24 photo windows"}])
    allowed = {"id", "at", "dur", "kind", "aspect", "caption", "opacity", "w", "margin", "corner",
               "x", "y", "h", "focus", "kenburns", "context"}
    aspects = {"16:9", "4:5", "9:16", "1:1", "3:2", "2:3"}
    items, seen = [], set()
    for index, raw_item in enumerate(raw_items):
        field = f"ventanas.parametros.items[{index}]"
        item = _plan_object(raw_item, field, allowed)
        ident = item.get("id")
        media = _accepted_image(root, ident, f"{field}.id")
        if ident in seen:
            raise StageError([{"campo": f"{field}.id", "problema": "do not repeat an image in the same window plan"}])
        seen.add(ident)
        if item.get("kind", "photo") != "photo":
            raise StageError([{"campo": f"{field}.kind", "problema": "Mapas Satelitales supports photo windows only; clips are disabled"}])
        anchor = _validate_global_anchor(root, item.get("at"), f"{field}.at")
        duration = _window_number(item.get("dur"), f"{field}.dur", 0.5, 30)
        aspect = item.get("aspect", "16:9")
        if aspect not in aspects:
            raise StageError([{"campo": f"{field}.aspect", "problema": "select a supported aspect ratio: 16:9, 4:5, 9:16, 1:1, 3:2 or 2:3"}])
        output = {"id": ident, "at": anchor, "dur": duration, "kind": "photo",
                  "src": f"assets/media/{ident}.jpg", "aspect": aspect,
                  "credit": f"{media['credito']} · {media['licencia']}"}
        if "caption" in item:
            output["caption"] = clean(item["caption"], f"{field}.caption", max_len=120)
        for key, lower, upper in (("opacity", 0, 1), ("w", 1, 100), ("margin", 0, 20),
                                  ("x", 0, 100), ("y", 0, 100), ("h", 0.1, 46), ("kenburns", 1, 1.5)):
            if key in item:
                output[key] = _window_number(item[key], f"{field}.{key}", lower, upper)
        if "corner" in item:
            if item["corner"] not in {"auto", "tl", "tr", "bl", "br"}:
                raise StageError([{"campo": f"{field}.corner", "problema": "select auto, tl, tr, bl or br"}])
            output["corner"] = item["corner"]
        if "focus" in item:
            focus = item["focus"]
            if (not isinstance(focus, list) or len(focus) != 2 or
                    any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not 0 <= value <= 1 for value in focus)):
                raise StageError([{"campo": f"{field}.focus", "problema": "use [x, y] between 0 and 1"}])
            output["focus"] = focus
        if "context" in item:
            if not isinstance(item["context"], bool):
                raise StageError([{"campo": f"{field}.context", "problema": "must be true or false"}])
            output["context"] = item["context"]
        items.append(output)
    defaults = {key: settings[key] for key in ("opacity", "w", "margin") if key in settings}
    return {"defaults": defaults, "items": items}


def assemble(root: Path, rec: dict, plan: dict) -> dict:
    """Convierte el plan MCP a escena y valida campos contra el catálogo seleccionado."""
    plan = _plan_object(plan, "escenas", _PLAN_KEYS)
    style = str(rec.get("estilo") or styles().get("default") or "")
    catalog = _catalog(style)
    satellites = _satellite_layers(root, catalog, plan.get("satelites", []))
    if "ventanas" in plan:
        _media_windows(root, catalog, plan["ventanas"])
    script_rows = _script(root).get("segments", [])
    if not isinstance(script_rows, list) or not script_rows:
        raise StageError([{"campo": "guion", "problema": "the script has no segments"}], "ERR_WRONG_STAGE")
    segments = plan.get("segmentos")
    if not isinstance(segments, list) or len(segments) != len(script_rows):
        raise StageError([{"campo": "segmentos", "problema": "submit one plan per segment in the same order"}])
    expected = [str(row.get("id") or f"s{i:02d}") for i, row in enumerate(script_rows, 1)]
    given = [str(row.get("id", "")) if isinstance(row, dict) else "" for row in segments]
    allowed_ids = {tuple(expected), tuple(f"s{i:02d}" for i in range(1, len(expected) + 1))}
    if tuple(given) not in allowed_ids:
        raise StageError([{"campo": "segmentos", "problema": "use script IDs or s01, s02… and preserve order"}])

    places, regions = plan.get("lugares", {}), plan.get("regiones", {})
    place_entry = _entry_for(catalog, "map.place", "lugares")
    region_entry = _entry_for(catalog, "map.region", "regiones")
    if not isinstance(places, dict) or len(places) > 100:
        raise StageError([{"campo": "lugares", "problema": "declare at most 100 places"}])
    clean_places = {}
    for name, location in places.items():
        clean_name = clean(name, "lugares.nombre", max_len=100)
        _validate_params(place_entry, {"place": location}, f"lugares.{clean_name}")
        if isinstance(location, list) and (len(location) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(float(x)) for x in location) or not -180 <= location[0] <= 180 or not -90 <= location[1] <= 90):
            raise StageError([{"campo": f"lugares.{clean_name}.place", "problema": "use [longitude, latitude] within Earth’s range"}])
        clean_places[clean_name] = location
    if not isinstance(regions, dict) or len(regions) > 100:
        raise StageError([{"campo": "regiones", "problema": "declare at most 100 regions"}])
    clean_regions = {}
    for name, params in regions.items():
        clean_name = clean(name, "regiones.nombre", max_len=100)
        clean_regions[clean_name] = _validate_params(region_entry, params, f"regiones.{clean_name}")

    scene: dict[str, Any] = {"version": 1, "estilo": style, "camera": [], "layers": []}
    if clean_places:
        scene["places"] = clean_places
    if clean_regions:
        scene["regions"] = clean_regions
    if satellites:
        scene["sat"] = satellites
    for i, raw_segment in enumerate(segments):
        field = f"segmentos[{i}]"
        segment = _plan_object(raw_segment, field, _SEGMENT_KEYS)
        segment_id = expected[i]
        camera_rows = segment.get("camara", [])
        layers = segment.get("capas", [])
        if not isinstance(camera_rows, list) or not isinstance(layers, list):
            raise StageError([{"campo": field, "problema": "camera and layers must be lists"}])
        if len(camera_rows) > 20 or len(layers) > 100:
            raise StageError([{"campo": field, "problema": "exceeds the camera or layer limit per segment"}])
        for j, raw_camera in enumerate(camera_rows):
            camera_field = f"{field}.camara[{j}]"
            camera = _plan_object(raw_camera, camera_field, _CAMERA_KEYS)
            anchor = _resolve_anchor(root, camera.get("ancla"), camera_field + ".ancla", segment_id)
            entry, values = _component_params(catalog, "map.camera.key", camera.get("campos", {}), camera_field, reserved={"t"})
            scene["camera"].append({"t": anchor, **values})
        for j, raw_layer in enumerate(layers):
            layer_field = f"{field}.capas[{j}]"
            layer = _plan_object(raw_layer, layer_field, _LAYER_KEYS)
            entry = _entry_for(catalog, layer.get("pieza"), layer_field + ".pieza")
            name = _entry_name(entry)
            if not (name.startswith(_SUPPORTED_PREFIXES)):
                raise StageError([{"campo": layer_field + ".pieza", "problema": "this component is not a map layer"}])
            anchor = _resolve_anchor(root, layer.get("ancla"), layer_field + ".ancla", segment_id)
            params = _validate_params(entry, layer.get("parametros", {}), layer_field + ".parametros", supplied_by_server={"t", "type"})
            native_type = _entry_data(entry).get("native_type") or name.removeprefix("map.layer.").removeprefix("map.transition.")
            params.pop("t", None)
            params.pop("type", None)
            if name == "map.layer.photo":
                media = _accepted_image(root, params.get("src"), layer_field + ".parametros.src")
                params["src"] = f"assets/media/{media['id']}.jpg"
            output = {"type": native_type, "t": anchor, **params}
            if layer.get("salida") is not None:
                output["out"] = _resolve_anchor(root, layer["salida"], layer_field + ".salida", segment_id)
            scene["layers"].append(output)

    for key, piece_id in (("intro", "proto.intro"), ("captions", "proto.captions")):
        if key not in plan:
            continue
        raw = _plan_object(plan[key], key, {"pieza", "parametros"})
        entry, params = _component_params(catalog, raw.get("pieza"), raw.get("parametros", {}), key)
        if _entry_id(entry) != piece_id:
            raise StageError([{"campo": key + ".pieza", "problema": f"select {piece_id}"}])
        scene[key] = params

    try:
        from src.core.showcase.prepare import prepare_scene
        prepared = prepare_scene(_showcase(), DESIGN, estilo=style, scene=scene,
                                 config={"configs": [{"design": DESIGN, "estilo": style}]}, format="16x9")
    except Exception as exc:
        from src.core.showcase.ports import ShowcaseInvalid
        if isinstance(exc, ShowcaseInvalid):
            raise StageError([{"campo": "escenas", "problema": str(exc)[:300]}]) from None
        raise
    return prepared["scene"]


async def deliver_script(producer, rec, segments, publication=None) -> dict:
    from src.core.explainer.producer import _validate_script
    root = root_of(producer, rec)
    path = root / "assets/script.json"
    original = path.read_bytes()
    script = json.loads(original)
    if not isinstance(segments, list) or not 3 <= len(segments) <= 150:
        raise StageError([{"campo": "segmentos", "problema": "submit between 3 and 150 segments"}])
    story = _narrative(rec)
    acts = {act.id: act for act in story.spoken_acts} if story else {}
    rows, seen = [], set()
    for i, item in enumerate(segments):
        if not isinstance(item, dict) or set(item) - {"id", "text", "act", "tone", "intensity", "on_screen_question"}:
            raise StageError([{"campo": f"segmentos[{i}]", "problema": "fields are not allowed; consult the script contract"}])
        ident = item.get("id", "")
        if not isinstance(ident, str) or not _ID.fullmatch(ident) or ident in seen:
            raise StageError([{"campo": f"segmentos[{i}].id", "problema": "invalid or duplicate ID"}])
        seen.add(ident)
        text = clean(item.get("text", ""), f"segmentos[{i}].text", max_len=2500)
        tone = clean(item.get("tone", "informativo"), f"segmentos[{i}].tone", max_len=120)
        row = {"id": ident, "text": text, "tone": tone}
        act_id = item.get("act")
        if story:
            if not isinstance(act_id, str) or act_id not in acts:
                raise StageError([{"campo": f"segmentos[{i}].act", "problema": "select an act from the specified narrative"}])
            allowed_tones = story.voice.allowed_tones.get(act_id, [])
            if allowed_tones and tone not in allowed_tones:
                raise StageError([{"campo": f"segmentos[{i}].tone", "problema": "tone is not available for that act"}])
            row["act"] = act_id
        elif act_id is not None:
            row["act"] = clean(act_id, f"segmentos[{i}].act", max_len=40)
        intensity = item.get("intensity")
        if intensity is not None:
            if isinstance(intensity, bool) or not isinstance(intensity, (int, float)) or not math.isfinite(intensity) or not 0 <= intensity <= 1:
                raise StageError([{"campo": f"segmentos[{i}].intensity", "problema": "must be a number between 0 and 1"}])
            row["intensity"] = intensity
        if item.get("on_screen_question") is not None:
            row["on_screen_question"] = clean(item["on_screen_question"], f"segmentos[{i}].on_screen_question", max_len=120)
        rows.append(row)
    targets = _script_targets(rec)
    word_count = sum(len(row["text"].split()) for row in rows)
    if len(rows) > targets["segments"][1] or word_count > targets["words"][1]:
        raise StageError([{"campo": "guion", "problema": "exceeds the maximum segments or words for the selected duration"}])
    script["segments"] = rows
    try:
        path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        errors = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
        if errors:
            from src.core.agente.designs import docs
            raise StageError([{"campo": "guion", "problema": str(error)[:250] if not docs.INTERNAL.search(str(error))
                              else "the script does not satisfy the narration contract"} for error in errors[:30]])
    except Exception:
        path.write_bytes(original)
        raise
    return await flow.start_audio(producer, rec)


async def audio(producer, production_id: str) -> None:
    from src.core.explainer.producer import _script_hash, _write_phase
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    digest = _script_hash(root)
    await producer._host_step(rec, root, log, "voice")
    if not (root / "assets/song.mp3").is_file() or _script_hash(root) != digest:
        raise ValueError("la voz no corresponde al guion")
    qc = _read(root, "work/narration.qc.json", {})
    error = qc.get("wer_aprox")
    if isinstance(error, bool) or not isinstance(error, (int, float)) or not math.isfinite(error):
        raise ValueError("could not verify voice quality")
    if error > 0.25:
        await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none",
                               phase="guion", agente_msg="The voice does not match the script closely enough; correct the phrases and resubmit it.")
        return
    _write_phase(root, "voice_ready", digest)
    await producer._host_step(rec, root, log, "transcribe")
    if not (root / "assets/lyrics.json").is_file() or _script_hash(root) != digest:
        raise ValueError("la transcripción no corresponde al guion")
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")


async def deliver_scene(producer, rec, plan: dict) -> dict:
    if rec.get("agente_audio") != "ready":
        raise StageError([{"campo": "job", "problema": "voice preparation is still running"}], "ERR_WRONG_STAGE")
    from src.core.explainer.producer import _script_hash, _write_phase
    root = root_of(producer, rec)
    style = str(rec.get("estilo") or styles().get("default") or "")
    expected_revision = rec.get("style_revision")
    if expected_revision:
        for format_id in REVIEW_FORMATS:
            selected = _showcase().style(DESIGN, style, format=format_id)
            if selected.get("revision") != expected_revision:
                raise StageError([{"campo": "estilo", "problema": "the style changed; select the design again"}])
    scene = await asyncio.to_thread(assemble, root, rec, plan)
    overlays = _media_windows(root, _catalog(style), plan.get("ventanas"))
    config = _read(root, "assets/config.json", {"configs": [{}]})
    if not isinstance(config, dict):
        config = {"configs": [{}]}
    configs = config.get("configs")
    if not isinstance(configs, list) or not configs or not isinstance(configs[0], dict):
        configs = [{}]
        config["configs"] = configs
    configs[0].update({"design": DESIGN, "estilo": style, "sceneUrl": "assets/scene.json",
                       "lyricsUrl": "assets/lyrics.json", "overlaysUrl": "assets/overlays.json",
                       "audio": {"src": "assets/song.mp3"}})
    duration = _duration(root)
    if not math.isfinite(duration) or duration <= 0:
        raise StageError([{"campo": "escenas", "problema": "voice duration is unavailable"}])
    (root / "assets/scene.json").write_text(json.dumps(scene, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "assets/config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "assets/overlays.json").write_text(json.dumps(overlays, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_phase(root, "scene_ready", _script_hash(root))
    await flow.start_post(producer, rec, root, duration=duration)
    return {"etapa": "revision", "estado": "processing", "siguiente": "consultar_trabajo",
            "duracion_s": round(duration, 1), "capas": len(scene.get("layers", []))}


def progress(root: Path) -> list[dict]:
    scene = _read(root, "assets/scene.json", {})
    return [{"n": i + 1, "segundo": row.get("t"), "pieza": row.get("type")}
            for i, row in enumerate(scene.get("layers", []))]


async def deliver_publication(producer, rec, body: dict) -> dict:
    from src.core.agente.designs import atlas_publication
    return await atlas_publication.deliver(producer, rec, body)

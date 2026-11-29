"""Adaptador MCP para Atlas Cinemático y su escena nativa atlas-v1."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import narrative

NAME = "atlas-cinematico"
DESIGN = "atlas-cinematico"
PUBLISHES_BY_STAGE = True
THUMBNAIL_FAMILY = "atlas"
STRICT_REVIEW = True
REVIEW_FORMATS = ("16x9", "9x16")
BACKGROUND_MEDIA = True
_FACT_ID = re.compile(r"^fact-[a-z0-9][a-z0-9-]{0,39}$")
_SEGMENT_ID = re.compile(r"^[a-z][a-z0-9_]{1,29}$")
_URL = re.compile(r"https?://[^\s|)>]+", re.IGNORECASE)
_FACT_VALUE = re.compile(r"^-?(?:0|[1-9]\d*)(?:\.\d+)?$")


def _engine() -> Path:
    return settings.templates_dir / "nodeatlas" / "atlas-cinematico" / "_atlas"


def _read_json(path: Path, fallback=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


def _voice_profile() -> dict:
    profile = _read_json(_engine() / "voice.json")
    if not isinstance(profile, dict) or not isinstance(profile.get("voice"), dict):
        raise ValueError("The Atlas Cinemático voice profile is invalid")
    return profile


def _voice_choices() -> tuple[list[dict], str]:
    profile = _voice_profile()["voice"]
    choices = profile.get("choices") or [{"id": profile.get("voice"), "label": profile.get("voice"), "default": True}]
    voices = [
        {"id": row["id"], "name": row.get("label", row["id"]),
         "description": row.get("description", "Voice configured for Latin American Spanish narration.")}
        for row in choices if isinstance(row, dict) and isinstance(row.get("id"), str)
    ]
    default = next((row["id"] for row in choices if isinstance(row, dict) and row.get("default")), profile.get("voice"))
    if not voices or default not in {row["id"] for row in voices}:
        raise ValueError("The profile must declare available voices and a default voice")
    return voices, default


def voices() -> dict:
    options, default = _voice_choices()
    return {"voices": options, "default": default}


def _component_catalog() -> dict:
    catalog = _read_json(_engine() / "components.json")
    if not isinstance(catalog, dict) or not isinstance(catalog.get("components"), list):
        raise ValueError("Could not read the Atlas Cinemático catalog")
    return catalog


def _look_ids() -> list[str]:
    catalog = _component_catalog()
    ids = {
        str(component.get("demo", {}).get("look"))
        for component in catalog["components"]
        if component.get("target") == "looks" and isinstance(component.get("demo"), dict)
    }
    return sorted(ident for ident in ids if ident and (_engine() / "looks" / f"{ident}.json").is_file())


def styles() -> dict:
    from src.core.explainer.native_production import atlas_cinematic_styles
    return atlas_cinematic_styles()


def selected_style(style_id: str | None = None) -> tuple[dict, dict]:
    from src.core.explainer.native_production import atlas_cinematic_selected_style
    return atlas_cinematic_selected_style(style_id)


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
    return minutes, False, [{"campo": "duracion_min", "problema": "use 2 for a short test or between 5 and 30 minutes"}]


async def create(producer, *, category, design, topic, description, minutes, short, character,
                 style=None, voice: str | None = None, creation_key=None, request_digest=None) -> dict:
    if character:
        raise StageError([{"campo": "personaje", "problema": "Atlas Cinemático uses a narrator voice rather than characters"}])
    voice_options, default_voice = _voice_choices()
    selected_voice = voice or default_voice
    if selected_voice not in {row["id"] for row in voice_options}:
        raise StageError([{"campo": "voice", "problema": "the selected voice is not available in Atlas Cinemático"}])
    style_def, _ = selected_style(style)
    rec = await producer.submit(
        category_path=category, design=design, topic=topic, description=description,
        agent="claude", minutes=minutes, short_test=short, character_id=None,
        estilo=style_def["id"], auto_record=False, not_before=flow.FAR_FUTURE,
        **flow.creation_options(creation_key, request_digest),
    )
    production_id = rec["production_id"]
    try:
        await producer._update(production_id, voice=selected_voice)
        rec = await flow.open_record(producer, producer.get(production_id))
        root = root_of(producer, rec)
        from src.core.explainer import native_production as native
        native.scaffold(rec, root)
        producer._prepare_video(rec, root)
        (root / "work" / "voice.json").write_text(
            json.dumps(_voice_profile(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return rec
    except Exception:
        try:
            await producer._update(production_id, state="failed", error="Could not prepare the Atlas Cinemático episode")
        except Exception:
            pass
        raise


def research_limits() -> dict:
    return {"markdown_min_chars": 800, "markdown_max_chars": 30000, "fuentes_min": 3, "fuentes_max": 25}


def validate_research(rec: dict, markdown: str, sources: list[dict]) -> list[dict]:
    urls = {source["url"] for source in sources}
    facts = _fact_rows(markdown, urls)
    minimum = max(8, int(float(rec.get("target_minutes") or 5) * 2))
    if len(facts) < minimum:
        return [{"campo": "markdown", "problema": f"include at least {minimum} facts with an explicit value or —, unit, year or period, scope, source and a fact-... ID"}]
    return []


def _fact_rows(markdown: str, source_urls: set[str]) -> list[dict]:
    rows = []
    for line in markdown.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 7 or not _FACT_ID.fullmatch(cells[0]):
            continue
        raw_value = cells[2]
        if raw_value == "—":
            value = None
        elif _FACT_VALUE.fullmatch(raw_value):
            value = int(raw_value) if "." not in raw_value else float(raw_value)
        else:
            continue
        urls = [url.rstrip(".,;]") for url in _URL.findall(cells[6])]
        source_url = next((url for url in urls if url in source_urls), None)
        if not source_url or not cells[1] or not cells[3] or not cells[4] or not cells[5]:
            continue
        rows.append({"id": cells[0], "claim": cells[1], "value": value, "unit": cells[3],
                     "year": cells[4], "scope": cells[5], "url": source_url})
    return rows


def media_limits() -> dict:
    return {"imagenes_min": 1, "imagenes_max": 24, "imagenes_por_llamada": 12, "clips_max": 0, "clips_por_llamada": 0}


def media_complete(rec: dict, images: int, clips: int) -> bool:
    return images >= media_limits()["imagenes_min"] and clips == 0


def _base(rec: dict) -> str:
    return (f"Video about «{rec['topic']}». Instructions: {rec.get('description') or 'none'}. "
            f"Working date: {date.today().isoformat()}. Produce editorial content in Latin American Spanish. "
            "The narrative relies on verifiable sources; each figure specifies its period, unit and scope.")


def _narrative_contract(rec: dict) -> dict | None:
    if not rec.get("narrative_id"):
        return None
    story = narrative.get_service().get(rec["narrative_id"])
    from src.core.explainer.narrative.prompts import script_level_rules
    return {
        "id": story.id,
        "acts": [{"id": act.id, "intensity": act.intensity, "function": act.function,
                  "rules": act.rules, "tones": story.voice.allowed_tones.get(act.id, [])}
                 for act in story.spoken_acts],
        "script_rules": script_level_rules(story, rec.get("title_level")),
        "question": story.question.model_dump(include={"act", "screen_max_words", "tone", "delivery_note"}) if story.question else None,
    }


def _public_catalog() -> list[dict]:
    rows = []
    for component in _component_catalog()["components"]:
        if component.get("target") in {"layers", "camera", "looks", "scene", "scene.intro", "scene.captions", "scene.dataEntry", "hud", "layers[].enter / layers[].exit"}:
            params = {}
            for key, spec in component.get("params", {}).items():
                item = {"tipo": spec.get("type")}
                if spec.get("required"):
                    item["obligatorio"] = True
                for source, target in (("values", "valores"), ("options", "opciones"), ("min", "min"), ("max", "max")):
                    if spec.get(source) is not None:
                        item[target] = spec[source]
                params[key] = item
            rows.append({"nombre": component["name"], "destino": component.get("target"),
                         "resumen": component.get("summary", ""), "parametros": params,
                         "ejemplo": _public_example(component.get("example") or component.get("demo"))})
    return rows


def _public_example(value):
    if isinstance(value, dict):
        return {key: _public_example(item) for key, item in value.items()
                if key not in {"src", "source", "poster", "audio"}}
    if isinstance(value, list):
        return [_public_example(item) for item in value]
    if isinstance(value, str) and (value.startswith("assets/") or value.startswith("media/")):
        return "<id-de-medio-disponible>"
    return value


def brief(rec: dict, stage: str, root=None) -> dict:
    base = _base(rec)
    if stage == "publicacion":
        from src.core.agente.designs import atlas_publication
        return atlas_publication.brief(rec, root)
    if stage == "investigacion":
        minimum = max(8, int(float(rec.get("target_minutes") or 5) * 2))
        return {"etapa": stage, "instrucciones": base + (
            " Research using primary sources and independent verification. Submit Markdown with IDs fact-01, fact-02, etc. and a facts table. "
            "Use columns | id | verifiable claim | numerical value | unit | year/period | scope | exact URL of a submitted source |. "
            "Write numerical values using a decimal point and no thousands separators; use — for qualitative facts. "
            "For percentages, state the denominator in the scope. Every row must contain the exact URL from the source list. Distinguish observed "
            "data from projections and record methodological limitations. Do not use catalog example data as evidence."),
            "limites": {**research_limits(), "hechos_min": minimum,
                        "tabla": ["id fact-...", "afirmación verificable", "valor numérico o —", "unidad", "año o período", "alcance", "URL de fuente entregada"]}}
    if stage == "guion":
        contract = _narrative_contract(rec)
        return {"etapa": stage, "instrucciones": base + (
            " Write spoken segments in Latin American Spanish, as an informed, curious and approachable guide. Open with a concrete question "
            "or contrast the episode can resolve; explain map context and connect stops with varied transitions. "
            "Use only researched facts; every verifiable claim must include existing fact_ids. Write numbers as words, "
            "retain units and avoid unsupported superlatives. Follow the narrative contract's personality, intensity, acts and final question. "
            "Each segment must include id, text, act, tone, intensity, delivery_note, chapter, fact_ids and visual_intent; add on_screen_question "
            "when required by the narrative contract. Do not write publication content here."),
            "limites": {"voz": rec.get("voice") or _voice_choices()[1], "voces_disponibles": voices()["voices"],
                        "contrato_narrativo": contract, "intensidad": "número entre 0 y 1",
                        "fact_ids": "IDs fact-... de la investigación; [] solo para frases editoriales sin afirmaciones comprobables"}}
    if stage == "medios":
        return {"etapa": stage, "instrucciones": base + (
            " Submit real images relevant to the scenes, with a public URL, what each shows, author, license and attribution. Use one photo per "
            "person or place when required by the visual plan. Do not generate flags; use the local Atlas fill for regions."),
            "limites": {**media_limits(), "imagenes_min": 1, "formatos": ["jpg", "png", "webp"], "id": "minúsculas, números y guiones, entre 3 y 40 caracteres"}}
    style, listing = selected_style(rec.get("estilo"))
    return {"etapa": stage, "instrucciones": base + (
        " Submit one visual plan per segment, not a final scene or files. The server builds the Atlas scene from the plan and validated catalog. "
        "Use camera for each segment's framing, catalog components for maps, routes, data, titles and persistent portraits, and exact voice anchors. "
        "The initial look matches the selected style; look changes may be requested during the narrative. Associate data with research fact_ids, "
            "places with verifiable coordinates and photos with available IDs. For data, use only id and fact_id; the host copies value, unit, year, scope and source from the verified fact. "
            "Do not include paths, code, players or private resources."),
        "limites": {"formato": "plan by segment", "estilo_elegido": style["id"], "estilos_disponibles": [
                        {"id": row["id"], "nombre": row["name"]} for row in listing["styles"]],
                    "plan": {"lugares": {"Austin": [-97.7431, 30.2672]},
                             "regiones": {"Región demostrativa": ["US-TX"]},
                             "cambios_look": [{"ancla": "@frase exacta", "look": "oscuro", "duracion": 2}],
                             "segmentos": [{"id": "s01", "camara": [{"componente": "atlas.cameraFly", "ancla": "@frase exacta", "parametros": {"focus": "Austin", "span": 12}, "duracion": 3}],
                                            "piezas": [{"componente": "atlas.highlight", "ancla": "@nombre de región", "parametros": {"region": "US-TX", "style": "olive"}}]}],
                             "apertura": {"componente": "atlas.introv1", "parametros": {"text": "PREGUNTA DEL EPISODIO"}},
                             "subtitulos": {"componente": "atlas.captions", "parametros": {"enabled": True}},
                             "animaciones": [{"segmento": "s01", "pieza": 0, "entrada": {"estilo": "rise", "duracion": 0.6}}],
                             "datos": [{"id": "dato-01", "fact_id": "fact-01"}],
                             "cierre": {"componente": "atlas.outrov2", "titulo": "PREGUNTA FINAL", "subtitulo": "", "duracion": 8, "look": "espacio", "focus": "Austin"}},
                    "componentes": _public_catalog(), "medios_disponibles": "IDs entregados en la etapa de medios",
                    "campos": {"ancla": "palabra o frase exacta del segmento; admite #2 o :end+0.2", "componente": "nombre catalogado",
                               "parametros": "only keys declared in the component contract", "imagen": "use {medio: available_id} without a path",
                               "bandera": "use {bandera: ISO2}; the licensed SVG comes from the local catalog",
                             "data": "solo id y fact_id; metadatos copiados desde el hecho de investigación"}}}


def scene_context(root: Path, rec: dict) -> dict:
    script = _read_json(root / "assets" / "script.json", {}).get("segments", [])
    lyrics = _read_json(root / "assets" / "lyrics.json", {})
    spoken = [word for segment in lyrics.get("segments", []) if not segment.get("outro") for word in segment.get("words", [])]
    outro = [word for segment in lyrics.get("segments", []) if segment.get("outro") for word in segment.get("words", [])]
    rows, cursor = [], 0
    for segment in script:
        count = len(segment.get("text", "").split())
        words = spoken[cursor:cursor + count]
        cursor += count
        row = {"segmento": segment.get("id"), "texto": segment.get("text", ""),
               "fact_ids": segment.get("fact_ids", []), "visual_intent": segment.get("visual_intent", ""),
               "transcripcion": " ".join(str(word.get("word", "")).strip() for word in words)}
        if words:
            row.update(inicio_s=round(float(words[0].get("start", 0)), 1),
                       fin_s=round(float(words[-1].get("end", words[-1].get("start", 0))), 1))
        rows.append(row)
    media = root / "assets" / "media"
    return {"segmentos": rows, "duracion_s": float(lyrics.get("metadata", {}).get("duration") or (spoken[-1]["end"] if spoken else 0)),
            "ancla_inicio_cierre": " ".join(str(word.get("word", "")).strip() for word in outro[:5]),
            "imagenes_disponibles": sorted(path.stem for path in media.glob("*.jpg")),
            "clips_disponibles": [], "estilo": rec.get("estilo"), "voz": rec.get("voice") or _voice_choices()[1]}


def _validated_research(root: Path) -> tuple[dict, list[dict]]:
    research_path = root / "research.json"
    research = _read_json(research_path, {})
    sources = research.get("sources", []) if isinstance(research, dict) else []
    url_ids, sources_out = {}, []
    for index, source in enumerate(sources, 1):
        url = source.get("url")
        if not isinstance(url, str):
            continue
        source_id = f"source-{index:02d}"
        url_ids[url] = source_id
        sources_out.append({**source, "id": source_id})
    markdown = (root / "research.md").read_text(encoding="utf-8")
    fact_rows = _fact_rows(markdown, set(url_ids))
    facts = [{"id": row["id"], "claim": row["claim"], "value": row["value"], "unit": row["unit"],
              "year": row["year"], "scope": row["scope"],
              "sourceIds": [url_ids[row["url"]]]} for row in fact_rows]
    if len(facts) != len(fact_rows) or len({row["id"] for row in facts}) != len(facts):
        raise StageError([{"campo": "investigacion", "problema": "fact-... IDs must be unique and link to a submitted source"}])
    return {"sources": sources_out, "facts": facts}, facts


async def deliver_script(producer, rec, segments, publication) -> dict:
    from src.core.explainer.producer import _validate_script
    root = root_of(producer, rec)
    script_path, research_path = root / "assets" / "script.json", root / "research.json"
    backup = {path: path.read_bytes() for path in (script_path, research_path)}
    try:
        research, facts = _validated_research(root)
        fact_ids = {fact["id"] for fact in facts}
        voice_options, default_voice = _voice_choices()
        voice = rec.get("voice") or default_voice
        if voice not in {row["id"] for row in voice_options}:
            raise StageError([{"campo": "voice", "problema": "the saved voice is no longer available in the profile"}])
        story = narrative.get_service().get(rec["narrative_id"]) if rec.get("narrative_id") else None
        allowed_tones = {tone for choices in (story.voice.allowed_tones.values() if story else []) for tone in choices}
        rows, seen = [], set()
        if not isinstance(segments, list) or not 3 <= len(segments) <= 150:
            raise StageError([{"campo": "segmentos", "problema": "submit between 3 and 150 segments"}])
        for index, segment in enumerate(segments):
            if not isinstance(segment, dict):
                raise StageError([{"campo": f"segmentos[{index}]", "problema": "invalid segment"}])
            segment_id = segment.get("id", "")
            if not isinstance(segment_id, str) or not _SEGMENT_ID.fullmatch(segment_id) or segment_id in seen:
                raise StageError([{"campo": f"segmentos[{index}].id", "problema": "invalid or duplicate ID"}])
            seen.add(segment_id)
            text = clean(segment.get("text", ""), f"segmentos[{index}].text", max_len=2500)
            tone = clean(segment.get("tone", ""), f"segmentos[{index}].tone", max_len=80)
            if not tone:
                raise StageError([{"campo": f"segmentos[{index}].tone", "problema": "specify the narrative tone for each segment"}])
            intensity = segment.get("intensity")
            if isinstance(intensity, bool) or not isinstance(intensity, (int, float)) or not math.isfinite(intensity) or not 0 <= intensity <= 1:
                raise StageError([{"campo": f"segmentos[{index}].intensity", "problema": "must be a number between 0 and 1"}])
            refs = segment.get("fact_ids", [])
            if not isinstance(refs, list) or any(not isinstance(ref, str) or ref not in fact_ids for ref in refs):
                raise StageError([{"campo": f"segmentos[{index}].fact_ids", "problema": "use only fact-... IDs from the research"}])
            if tone and allowed_tones and tone not in allowed_tones:
                raise StageError([{"campo": f"segmentos[{index}].tone", "problema": "tone is outside the narrative contract"}])
            row = {"id": segment_id, "text": text, "tone": tone, "intensity": intensity,
                   "delivery_note": clean(segment.get("delivery_note", ""), f"segmentos[{index}].delivery_note", max_len=240),
                   "chapter": clean(segment.get("chapter", ""), f"segmentos[{index}].chapter", max_len=120),
                   "fact_ids": refs,
                   "visual_intent": clean(segment.get("visual_intent", ""), f"segmentos[{index}].visual_intent", max_len=300)}
            if segment.get("act") is not None:
                row["act"] = clean(segment["act"], f"segmentos[{index}].act", max_len=80)
            if segment.get("on_screen_question") is not None:
                row["on_screen_question"] = clean(segment["on_screen_question"], f"segmentos[{index}].on_screen_question", max_len=180)
            rows.append(row)
        script = json.loads(script_path.read_text(encoding="utf-8"))
        script.update(segments=rows, voice=voice, language="es")
        research_path.write_text(json.dumps(research, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        errors = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
        if errors:
            raise StageError([{"campo": "guion", "problema": _public_validation_error(error)} for error in errors])
    except Exception:
        for path, data in backup.items():
            path.write_bytes(data)
        raise
    return await flow.start_audio(producer, rec)


async def audio(producer, production_id: str) -> None:
    from src.core.explainer.native_production import command
    from src.core.explainer.producer import _script_hash, _write_phase, host_timeout_seconds
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    profile = _voice_profile()
    choices, default = _voice_choices()
    voice = rec.get("voice") or default
    if voice not in {row["id"] for row in choices}:
        raise ValueError("The saved voice is no longer available")
    profile["voice"]["voice"] = voice
    profile["voice"].pop("choices", None)
    voice_file = root / "work" / "voice.json"
    voice_file.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    digest, tools = _script_hash(root), _kit_dir() / "tools"
    await command([sys.executable, tools / "narrate.py", root / "assets/script.json", root / "assets/song",
                   "--design", voice_file, "--voice", voice,
                   "--model", (profile["voice"].get("models") or ["gemini-3.8-flash-tts"])[0]],
                  log, host_timeout_seconds(rec.get("target_minutes")))
    qc = _read_json(root / "assets" / "song.qc.json", {})
    if qc.get("voice") != voice or float(qc.get("wer_aprox", 1)) > 0.25:
        await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none",
                               phase="guion", agente_msg="The voice failed the script matching check; review names and phrases.")
        return
    _write_phase(root, "voice_ready", digest)
    await command([sys.executable, tools / "transcribe.py", root / "assets/song.mp3",
                   root / "assets/script.json", root / "assets/lyrics.json"],
                  log, host_timeout_seconds(rec.get("target_minutes")))
    if not (root / "assets" / "lyrics.json").is_file():
        raise ValueError("The transcript was not created")
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")


def _kit_dir() -> Path:
    from src.core.explainer.producer import KIT_DIR
    return KIT_DIR


def _run_check(root: Path, *, ready: bool = True) -> dict:
    script = _engine() / "produce.mjs"
    if not script.is_file():
        raise StageError([{"campo": "escenas", "problema": "the official Atlas validator is unavailable"}])
    try:
        result = subprocess.run(["node", str(script), "check", str(root), *( ["--ready"] if ready else [])],
                                capture_output=True, text=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise StageError([{"campo": "escenas", "problema": "the official Atlas validation could not run"}]) from None
    payload = None
    decoder = json.JSONDecoder()
    for start, char in enumerate(result.stdout):
        if char != "{":
            continue
        try:
            candidate, _end = decoder.raw_decode(result.stdout[start:])
        except ValueError:
            continue
        if isinstance(candidate, dict) and "ok" in candidate:
            payload = candidate
            break
    if result.returncode or not payload or not payload.get("ok"):
        errors = (payload or {}).get("errors") or ["el verificador oficial Atlas rechazó la escena"]
        raise StageError([{"campo": "escenas", "problema": _public_validation_error(error)} for error in errors[:20]])
    return payload


def _public_validation_error(message: str) -> str:
    from src.core.agente.designs.docs import INTERNAL
    message = str(message)
    if INTERNAL.search(message) or "/home/" in message or "\\" in message:
        return "The validator found an incomplete resource or field; review the plan, sources and submitted media."
    return message[:250]


def _component_map() -> dict[str, dict]:
    return {row["name"]: row for row in _component_catalog()["components"] if isinstance(row.get("name"), str)}


def _validate_component_parameters(component: dict, values: dict, field: str) -> dict:
    declared = component.get("params", {})
    if not isinstance(values, dict):
        raise StageError([{"campo": field, "problema": "parameters must be an object"}])
    unknown = set(values) - set(declared)
    if unknown:
        raise StageError([{"campo": field, "problema": "undeclared parameter: " + sorted(unknown)[0]}])
    for name, spec in declared.items():
        if spec.get("required") and name not in values:
            raise StageError([{"campo": field, "problema": f"missing required parameter {name}"}])
    cleaned = dict(values)
    for name, value in values.items():
        spec = declared[name]
        kinds = str(spec.get("type", "")).split("|")
        checks = {
            "string": lambda item: isinstance(item, str),
            "number": lambda item: isinstance(item, (int, float)) and not isinstance(item, bool) and math.isfinite(item),
            "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
            "boolean": lambda item: isinstance(item, bool),
            "array": lambda item: isinstance(item, list),
            "object": lambda item: isinstance(item, dict),
            "time": lambda item: isinstance(item, (int, float)) and not isinstance(item, bool) and math.isfinite(item) or isinstance(item, str) and item.startswith("@"),
            "place": lambda item: isinstance(item, str) or isinstance(item, (list, dict)),
        }
        is_media_reference = name == "src" and isinstance(value, dict) and (set(value) == {"medio"} or set(value) == {"bandera"})
        if kinds and not is_media_reference and not any(checks.get(kind, lambda _item: False)(value) for kind in kinds):
            raise StageError([{"campo": f"{field}.{name}", "problema": "parameter does not match the catalog type"}])
        if name == "src" and not is_media_reference and not (isinstance(value, str) and value.startswith("media:")):
            raise StageError([{"campo": f"{field}.{name}", "problema": "use a validated media reference, not a path"}])
        if isinstance(value, str):
            cleaned[name] = clean(value, f"{field}.{name}", max_len=500)
        allowed = spec.get("values") or spec.get("options")
        if allowed and value not in allowed:
            raise StageError([{"campo": f"{field}.{name}", "problema": "value is not among the catalog options"}])
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if spec.get("min") is not None and value < spec["min"] or spec.get("max") is not None and value > spec["max"]:
                raise StageError([{"campo": f"{field}.{name}", "problema": "value is outside the catalog range"}])
    return cleaned


def _media_source(media_id: str, root: Path) -> str:
    if not isinstance(media_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", media_id):
        raise StageError([{"campo": "piezas.parametros.medio", "problema": "use an available image ID without paths"}])
    media_root = root / "assets" / "media"
    for suffix in (".jpg", ".png", ".webp"):
        if (media_root / f"{media_id}{suffix}").is_file():
            return f"media/{media_id}{suffix}"
    raise StageError([{"campo": "piezas.parametros.medio", "problema": "the selected image is not available"}])


def _record_flag_licenses(root: Path, scene: dict) -> None:
    flags = sorted({
        value.removeprefix("media/") for row in scene.get("layers", []) if isinstance(row, dict)
        for value in [row.get("src")] if isinstance(value, str) and re.fullmatch(r"media/flag-[a-z]{2}\.svg", value)
    })
    if not flags:
        return
    license_source = _engine() / "assets" / "flags" / "LICENSE"
    shutil.copyfile(license_source, root / "assets" / "media" / "flag-icons-LICENSE.txt")
    path = root / "licencias.json"
    data = _read_json(path, {"medios": []})
    known = {row.get("id") for row in data.get("medios", []) if isinstance(row, dict)}
    for filename in flags:
        ident = Path(filename).stem
        if ident in known:
            continue
        data.setdefault("medios", []).append({
            "id": ident, "archivo": f"assets/media/{filename}",
            "muestra": f"Bandera {ident.removeprefix('flag-').upper()}",
            "credito": "flag-icons — Panayiotis Lipiridis",
            "licencia": "MIT (aviso incluido junto a los recursos)",
            "url": "https://github.com/lipis/flag-icons",
        })
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _resolve_source(value, root: Path):
    if isinstance(value, dict) and set(value) == {"medio"}:
        return _media_source(value["medio"], root)
    if isinstance(value, dict) and set(value) == {"bandera"}:
        country = str(value["bandera"]).lower()
        if not re.fullmatch(r"[a-z]{2}", country):
            raise StageError([{"campo": "piezas.parametros.bandera", "problema": "use the two-letter ISO flag code"}])
        source = _engine() / "assets" / "flags" / f"{country}.svg"
        if not source.is_file():
            raise StageError([{"campo": "piezas.parametros.bandera", "problema": "no local flag is available for that country"}])
        return f"media/flag-{country}.svg"
    if isinstance(value, str) and value.startswith("media:"):
        return _media_source(value[6:], root)
    return value


def _anchor_tokens(value: str, field: str) -> tuple[list[str], int, bool, float]:
    """Parse Proto voice anchors, keeping its phrase, occurrence, end and offset rules."""
    if not isinstance(value, str) or not value.startswith("@"):
        raise StageError([{"campo": field, "problema": "use an exact voice anchor such as @phrase"}])
    source = value[1:].strip()
    offset = 0.0
    match = re.search(r"([+-]\d+(?:\.\d+)?)$", source)
    if match:
        offset = float(match.group(1))
        source = source[: -len(match.group(1))]
    at_end = source.endswith(":end")
    if at_end:
        source = source[:-4]
    occurrence = 1
    match = re.search(r"#(\d+)$", source)
    if match:
        occurrence = int(match.group(1))
        source = source[: -len(match.group(0))]
    normalized = unicodedata.normalize("NFD", source.lower())
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    tokens = re.sub(r"[^a-z0-9ñ ]", "", normalized).split()
    if not tokens or occurrence < 1 or not math.isfinite(offset):
        raise StageError([{"campo": field, "problema": "the anchor does not contain a valid word or phrase"}])
    return tokens, occurrence, at_end, offset


def _validate_voice_anchor(root: Path, script_segments: list[dict], segment_index: int | None,
                           anchor: str, field: str) -> float:
    """Resolve a voice anchor to seconds, counting occurrences in its own scope."""
    tokens, occurrence, at_end, offset = _anchor_tokens(anchor, field)
    lyrics = _read_json(root / "assets" / "lyrics.json", {})
    words = lyrics if isinstance(lyrics, list) else lyrics.get("words") or [
        word for row in lyrics.get("segments", []) for word in row.get("words", [])
    ]
    if not isinstance(words, list):
        words = []
    starts = []
    cursor = 0
    for spoken in script_segments:
        count = len(str(spoken.get("text", "")).split())
        starts.append((cursor, min(cursor + count, len(words))))
        cursor += count
    if segment_index is not None:
        start_word, end_word = starts[segment_index]
    else:
        start_word, end_word = 0, min(cursor, len(words))
    if start_word >= end_word:
        raise StageError([{"campo": field, "problema": "the segment has no transcribed words"}])
    normalized_words = []
    for row in words:
        word = str(row.get("word", "")) if isinstance(row, dict) else ""
        normalized = unicodedata.normalize("NFD", word.lower())
        normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
        normalized_words.append(re.sub(r"[^a-z0-9ñ ]", "", normalized).strip())
    hits = []
    for index in range(start_word, max(start_word, end_word - len(tokens) + 1)):
        if normalized_words[index:index + len(tokens)] == tokens:
            hits.append(index)
    if len(hits) < occurrence:
        raise StageError([{"campo": field, "problema": "the anchor phrase does not appear in the actual spoken words"}])
    word_index = hits[occurrence - 1]
    first, last = words[word_index], words[word_index + len(tokens) - 1]
    try:
        segment_start_word = words[start_word]
        segment_end_word = words[end_word - 1]
        segment_start = float(segment_start_word.get("start", segment_start_word.get("t")))
        segment_end = float(segment_end_word.get("end", segment_end_word.get("start", segment_end_word.get("t"))))
        matched_start = float(first.get("start", first.get("t")))
        matched_end = float(last.get("end", last.get("start", last.get("t"))))
        resolved = (matched_end if at_end else matched_start) + offset
    except (TypeError, ValueError):
        raise StageError([{"campo": field, "problema": "the voice has no usable timing for this anchor"}]) from None
    if not all(math.isfinite(value) for value in (segment_start, segment_end, resolved)) or not segment_start <= resolved <= segment_end:
        raise StageError([{"campo": field, "problema": "the anchor time falls outside this segment’s words"}])
    return resolved


def _install_flag_assets(root: Path, scene: dict) -> list[Path]:
    """Copy only already-validated local flag assets immediately before native validation."""
    pending = []
    for relative in sorted({row.get("src") for row in scene.get("layers", []) if isinstance(row, dict)
                            and isinstance(row.get("src"), str)
                            and re.fullmatch(r"media/flag-[a-z]{2}\.svg", row["src"])}):
        country = Path(relative).stem.removeprefix("flag-")
        source = _engine() / "assets" / "flags" / f"{country}.svg"
        destination = root / "assets" / relative
        if not source.is_file():
            raise StageError([{"campo": "piezas.parametros.bandera", "problema": "no local flag is available for that country"}])
        if not destination.exists():
            pending.append((source, destination))
    installed = []
    try:
        for source, destination in pending:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            installed.append(destination)
    except Exception:
        for destination in installed:
            destination.unlink(missing_ok=True)
        raise
    return installed


def _compile_plan(root: Path, rec: dict, plan: dict) -> dict:
    """Build the native scene from a declarative segment plan and the engine-owned catalog."""
    if not isinstance(plan, dict):
        raise StageError([{"campo": "escenas", "problema": "submit a visual plan organized by segments"}])
    script = _read_json(root / "assets" / "script.json", {})
    script_segments = script.get("segments", [])
    if not isinstance(script_segments, list) or not script_segments:
        raise StageError([{"campo": "guion", "problema": "there are no voice segments to plan"}])
    transcript = {row["segmento"]: row for row in flow.transcript_hint(root, with_end=True)}
    plan_segments = plan.get("segmentos")
    if not isinstance(plan_segments, list) or len(plan_segments) != len(script_segments):
        raise StageError([{"campo": "segmentos", "problema": "submit exactly one visual plan per script segment"}])
    components = _component_map()
    selected_looks = set(_look_ids())
    research = _read_json(root / "research.json", {})
    research_facts = research.get("facts", []) if isinstance(research, dict) else []
    research_sources = research.get("sources", []) if isinstance(research, dict) else []
    facts_by_id = {fact["id"]: fact for fact in research_facts
                   if isinstance(fact, dict) and isinstance(fact.get("id"), str)}
    source_ids = {source.get("id") for source in research_sources
                  if isinstance(source, dict) and isinstance(source.get("id"), str)}
    known_facts = set(facts_by_id)
    places, regions = plan.get("lugares", {}), plan.get("regiones", {})
    if not isinstance(places, dict) or not isinstance(regions, dict):
        raise StageError([{"campo": "lugares/regiones", "problema": "must be objects containing names and coordinates"}])
    duration = scene_context(root, rec)["duracion_s"]
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise StageError([{"campo": "voz", "problema": "there is no actual voice duration"}])
    scene = {"format": "atlas-v1", "duration": duration, "look": rec["estilo"],
             "places": places, "regions": regions, "camera": [], "layers": [], "hud": []}
    scene["estilo"] = rec["estilo"]

    def params_for(component_name, supplied, field):
        component = components.get(component_name)
        if component is None:
            raise StageError([{"campo": field, "problema": "component is not available in the catalog"}])
        values = _validate_component_parameters(component, supplied, field)
        return component, {key: _resolve_source(value, root) for key, value in values.items()}

    plan_layer_indices = {}
    numeric_claims = []
    for index, (planned, spoken) in enumerate(zip(plan_segments, script_segments)):
        if not isinstance(planned, dict) or planned.get("id") != spoken.get("id"):
            raise StageError([{"campo": f"segmentos[{index}].id", "problema": "the plan must preserve script IDs and order"}])
        voice_segment = transcript.get(spoken.get("id"))
        if voice_segment is None:
            raise StageError([{"campo": f"segmentos[{index}]", "problema": "there is no actual timing for this segment"}])
        cameras = planned.get("camara")
        if not isinstance(cameras, list) or not cameras:
            raise StageError([{"campo": f"segmentos[{index}].camara", "problema": "each segment requires at least one camera framing"}])
        for camera_index, camera in enumerate(cameras):
            component_name = camera.get("componente", "atlas.cameraFly") if isinstance(camera, dict) else ""
            anchor = camera.get("ancla") if isinstance(camera, dict) else None
            anchor_field = f"segmentos[{index}].camara[{camera_index}].ancla"
            resolved_anchor = _validate_voice_anchor(root, script_segments, index, anchor, anchor_field)
            component, values = params_for(component_name, camera.get("parametros", {}), f"segmentos[{index}].camara[{camera_index}]")
            if component.get("target") != "camera":
                raise StageError([{"campo": f"segmentos[{index}].camara[{camera_index}]", "problema": "select a camera component"}])
            if "focus" not in values and not ("center" in values or "c" in values):
                raise StageError([{"campo": f"segmentos[{index}].camara[{camera_index}]", "problema": "provide focus or center"}])
            values["t"] = resolved_anchor
            if camera.get("duracion") is not None:
                values["dur"] = camera["duracion"]
            scene["camera"].append(values)
        pieces = planned.get("piezas", [])
        if not isinstance(pieces, list):
            raise StageError([{"campo": f"segmentos[{index}].piezas", "problema": "must be a list"}])
        segment_layer_indices = []
        for piece_index, piece in enumerate(pieces):
            field = f"segmentos[{index}].piezas[{piece_index}]"
            if not isinstance(piece, dict):
                raise StageError([{"campo": field, "problema": "invalid piece"}])
            component_name = piece.get("componente", "")
            component, values = params_for(component_name, piece.get("parametros", {}), field)
            target = component.get("target")
            if target not in {"layers", "hud"}:
                raise StageError([{"campo": field, "problema": "select a layer or HUD component"}])
            parameter_specs = component.get("params", {})
            if component_name == "atlas.metric":
                value_spec = parameter_specs.get("value") if isinstance(parameter_specs, dict) else None
                data_ref_spec = parameter_specs.get("dataRef") if isinstance(parameter_specs, dict) else None
                value_types = str(value_spec.get("type", "")).split("|") if isinstance(value_spec, dict) else []
                if "number" not in value_types or not isinstance(data_ref_spec, dict) or data_ref_spec.get("type") != "string":
                    raise StageError([{"campo": field, "problema": "the catalog does not declare an unambiguous value and dataRef contract for atlas.metric"}])
            value_spec = parameter_specs.get("value") if isinstance(parameter_specs, dict) else None
            value_types = str(value_spec.get("type", "")).split("|") if isinstance(value_spec, dict) else []
            data_ref_spec = parameter_specs.get("dataRef") if isinstance(parameter_specs, dict) else None
            numeric_display = "number" in value_types and "value" in values
            data_ref_supplied = isinstance(values.get("dataRef"), str) and bool(values["dataRef"].strip())
            if numeric_display or data_ref_supplied:
                if not isinstance(data_ref_spec, dict) or data_ref_spec.get("type") != "string":
                    raise StageError([{"campo": f"{field}.dataRef", "problema": "the catalog does not define an unambiguous data reference for this figure"}])
                numeric_claims.append((field, values, numeric_display))
            demo = component.get("demo", {})
            component_type = demo.get("type")
            if not isinstance(component_type, str):
                raise StageError([{"campo": field, "problema": "the contract does not declare an insertable type"}])
            anchor = piece.get("ancla")
            resolved_anchor = _validate_voice_anchor(root, script_segments, index, anchor, field + ".ancla")
            values["type"] = component_type
            values["t"] = resolved_anchor
            if piece.get("hasta") is not None:
                if isinstance(piece["hasta"], str) and piece["hasta"].startswith("@"):
                    values["out"] = _validate_voice_anchor(root, script_segments, index, piece["hasta"], field + ".hasta")
                else:
                    values["out"] = piece["hasta"]
            if target == "hud" and component_type == "portrait" and not values.get("src"):
                raise StageError([{"campo": field, "problema": "a published portrait requires an available real photo"}])
            if target == "layers":
                segment_layer_indices.append(len(scene["layers"]))
                scene["layers"].append(values)
            else:
                scene["hud"].append(values)
        plan_layer_indices[spoken.get("id")] = segment_layer_indices
    for index, spoken in enumerate(script_segments[:-1]):
        next_segment = transcript.get(script_segments[index + 1].get("id"))
        if next_segment is None:
            continue
        for layer_index in plan_layer_indices.get(spoken.get("id"), []):
            scene["layers"][layer_index].setdefault("out", next_segment["inicio_s"])
    look_events = plan.get("cambios_look", [])
    if not isinstance(look_events, list):
        raise StageError([{"campo": "cambios_look", "problema": "must be a list"}])
    for index, event in enumerate(look_events):
        if not isinstance(event, dict) or event.get("look") not in selected_looks:
            raise StageError([{"campo": f"cambios_look[{index}]", "problema": "use an available look and a voice anchor"}])
        resolved_anchor = _validate_voice_anchor(root, script_segments, None, event.get("ancla"), f"cambios_look[{index}].ancla")
        row = {"t": resolved_anchor, "look": event["look"]}
        if event.get("duracion") is not None:
            row["dur"] = event["duracion"]
        scene.setdefault("looks", []).append(row)
    animations = plan.get("animaciones", [])
    if not isinstance(animations, list):
        raise StageError([{"campo": "animaciones", "problema": "must be a list"}])
    animation_component = components.get("atlas.animation", {})
    animation_styles = set(animation_component.get("params", {}).get("style", {}).get("values", []))
    if not animation_styles:
        animation_styles = {"fade", "rise", "scale", "slide-left", "slide-right"}
    by_segment = {row.get("id"): row for row in plan_segments if isinstance(row, dict)}
    for index, animation in enumerate(animations):
        if not isinstance(animation, dict) or animation.get("segmento") not in by_segment:
            raise StageError([{"campo": f"animaciones[{index}]", "problema": "specify a segment in the plan"}])
        segment = by_segment[animation["segmento"]]
        piece_index = animation.get("pieza")
        layer_indices = plan_layer_indices.get(animation["segmento"], [])
        if isinstance(piece_index, bool) or not isinstance(piece_index, int) or not 0 <= piece_index < len(layer_indices):
            raise StageError([{"campo": f"animaciones[{index}].pieza", "problema": "invalid map-piece index"}])
        layer = scene["layers"][layer_indices[piece_index]]
        for key, dest in (("entrada", "enter"), ("salida", "exit")):
            value = animation.get(key)
            if value is None:
                continue
            if not isinstance(value, dict):
                raise StageError([{"campo": f"animaciones[{index}].{key}", "problema": "use an object with style and duration"}])
            style_name, length = value.get("estilo"), value.get("duracion")
            if style_name not in animation_styles or not isinstance(length, (int, float)) or isinstance(length, bool) or not 0 < length <= 10:
                raise StageError([{"campo": f"animaciones[{index}].{key}", "problema": "use a catalog transition and a duration from 0 to 10 seconds"}])
            layer[dest] = {"style": style_name, "dur": length}
        if animation.get("hasta") is not None:
            if isinstance(animation["hasta"], str) and animation["hasta"].startswith("@"):
                segment_index = next(i for i, row in enumerate(script_segments) if row.get("id") == animation["segmento"])
                layer["out"] = _validate_voice_anchor(root, script_segments, segment_index, animation["hasta"], f"animaciones[{index}].hasta")
            else:
                layer["out"] = animation["hasta"]
        if "exit" in layer and layer.get("out") is None:
            raise StageError([{"campo": f"animaciones[{index}].hasta", "problema": "the exit transition requires an end anchor"}])
    data_rows = plan.get("datos", [])
    if not isinstance(data_rows, list):
        raise StageError([{"campo": "datos", "problema": "must be a list"}])
    if data_rows:
        scene["data"] = {}
    for index, row in enumerate(data_rows):
        if (not isinstance(row, dict) or not isinstance(row.get("fact_id"), str)
                or row.get("fact_id") not in known_facts):
            raise StageError([{"campo": f"datos[{index}].fact_id", "problema": "choose a verified fact from the research"}])
        if set(row) != {"id", "fact_id"}:
            raise StageError([{"campo": f"datos[{index}]", "problema": "include only id and fact_id; values come from the verified fact"}])
        fact = facts_by_id[row["fact_id"]]
        value, unit, year, scope = fact.get("value"), fact.get("unit"), fact.get("year"), fact.get("scope")
        sources = fact.get("sourceIds")
        if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                or not isinstance(unit, str) or not unit.strip() or not isinstance(year, str) or not year.strip()
                or not isinstance(scope, str) or not scope.strip() or not isinstance(sources, list) or not sources
                or not isinstance(sources[0], str) or not sources[0].strip() or sources[0] not in source_ids):
            raise StageError([{"campo": f"datos[{index}].fact_id", "problema": "the fact lacks a structured numeric value, unit, period, scope and source"}])
        ident = row.get("id")
        if not isinstance(ident, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,49}", ident) or ident in scene["data"]:
            raise StageError([{"campo": f"datos[{index}].id", "problema": "invalid or duplicate data ID"}])
        scene["data"][ident] = {"fact_id": fact["id"], "value": value, "unit": unit, "label": scope,
                                "year": year, "scope": scope, "source": sources[0], "illustrative": False}
    for field, values, has_numeric_value in numeric_claims:
        data_ref = values.get("dataRef")
        if not isinstance(data_ref, str) or not data_ref.strip() or data_ref not in scene.get("data", {}):
            raise StageError([{"campo": f"{field}.dataRef", "problema": "the figure must reference a data ID backed by a verified fact"}])
        verified = scene["data"][data_ref]
        if has_numeric_value and values["value"] != verified["value"]:
            raise StageError([{"campo": f"{field}.value", "problema": "the figure must match the verified fact value"}])
        if "unit" in values and values["unit"] and values["unit"] != verified["unit"]:
            raise StageError([{"campo": f"{field}.unit", "problema": "the unit must match the verified fact"}])
    for key, component_name in (("apertura", "atlas.introv1"), ("subtitulos", "atlas.captions")):
        supplied = plan.get(key)
        if supplied is None:
            continue
        if not isinstance(supplied, dict):
            raise StageError([{"campo": key, "problema": "must be a parameters object"}])
        component, values = params_for(supplied.get("componente", component_name), supplied.get("parametros", {}), key)
        expected = "scene.intro" if key == "apertura" else "scene.captions"
        if component.get("target") != expected:
            raise StageError([{"campo": key, "problema": "component is incompatible with this option"}])
        if key == "apertura" and not values.get("text", "").strip():
            raise StageError([{"campo": key, "problema": "write the actual opening text"}])
        scene["intro" if key == "apertura" else "captions"] = {**component.get("demo", {}), **values}
    closing = plan.get("cierre")
    if closing is not None:
        if not isinstance(closing, dict) or closing.get("componente") not in {"atlas.outrov1", "atlas.outrov2"}:
            raise StageError([{"campo": "cierre", "problema": "select atlas.outrov1 or atlas.outrov2"}])
        title = clean(closing.get("titulo", ""), "cierre.titulo", max_len=100)
        if not title:
            raise StageError([{"campo": "cierre.titulo", "problema": "write an actual closing title"}])
        outro_duration = closing.get("duracion", 8)
        focus = closing.get("focus")
        look = closing.get("look", "espacio")
        if isinstance(outro_duration, bool) or not isinstance(outro_duration, (int, float)) or not 3 <= outro_duration <= 20:
            raise StageError([{"campo": "cierre.duracion", "problema": "use between 3 and 20 seconds"}])
        if look not in selected_looks or focus is None or outro_duration > duration:
            raise StageError([{"campo": "cierre", "problema": "specify an available look and the globe’s geographic focus"}])
        start = max(0, duration - outro_duration)
        variant_two = closing["componente"] == "atlas.outrov2"
        scene["camera"].append({"t": start, "focus": focus, "span": 132 if variant_two else 112,
                                "pitch": 0, "lift": 0.3 if variant_two else 0, "dur": outro_duration})
        scene.setdefault("looks", []).append({"t": start, "look": look, "dur": 1.2,
                                                "overrides": {"terrain": {"exaggeration": 0}}})
        scene["layers"].append({"type": "title", "text": title,
                                "sub": clean(closing.get("subtitulo", ""), "cierre.subtitulo", max_len=100),
                                "t": start + min(1.2, outro_duration * 0.15),
                                "y": 0.18 if variant_two else 0.3, "size": 56})
    if not scene["layers"] and not scene["hud"]:
        raise StageError([{"campo": "piezas", "problema": "include a visual component representing the narrative"}])
    return scene


async def deliver_scene(producer, rec, scene_in: dict) -> dict:
    from src.core.explainer.producer import _script_hash, _write_phase
    root = root_of(producer, rec)
    if rec.get("agente_audio") != "ready":
        raise StageError([{"campo": "job", "problema": "wait for the voice to finish before submitting scenes"}], "ERR_WRONG_STAGE")
    if not isinstance(scene_in, dict):
        raise StageError([{"campo": "escenas", "problema": "submit a visual plan organized by segments"}])
    style, _ = selected_style(rec.get("estilo"))
    if style["revision"] != rec.get("style_revision"):
        raise StageError([{"campo": "estilo", "problema": "the style changed since creation; select it again"}])
    scene = _compile_plan(root, rec, scene_in)
    scene_path = root / "assets" / "scene.json"
    config_path = root / "assets" / "config.json"
    flags_license = root / "assets" / "media" / "flag-icons-LICENSE.txt"
    licenses_path = root / "licencias.json"
    backup = {path: path.read_bytes() if path.is_file() else None
              for path in (scene_path, config_path, flags_license, licenses_path)}
    installed_flags = []
    try:
        installed_flags = _install_flag_assets(root, scene)
        config = json.loads(config_path.read_text(encoding="utf-8"))
        cases = config.get("configs")
        if not isinstance(cases, list) or len(cases) != 1 or not isinstance(cases[0], dict):
            raise StageError([{"campo": "config", "problema": "the episode configuration is invalid"}])
        cases[0].update(estilo=rec["estilo"], sceneUrl="assets/scene.json", lyricsUrl="assets/lyrics.json",
                        audio={"src": "assets/song.mp3"})
        prepared = __import__("src.core.explainer.native_production", fromlist=["prepare_atlas_cinematic_scene"]).prepare_atlas_cinematic_scene(rec, scene, config)
        scene_path.write_text(json.dumps(prepared["scene"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        config_path.write_text(json.dumps(prepared["config"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary = await asyncio.to_thread(_run_check, root, ready=True)
        _record_flag_licenses(root, scene)
    except Exception:
        for path, data in backup.items():
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)
        for path in installed_flags:
            path.unlink(missing_ok=True)
        raise
    _write_phase(root, "scene_ready", _script_hash(root))
    (root / "work" / "native-validation.json").write_text(
        json.dumps({"errors": [], "warnings": summary.get("warnings", []), "summary": summary}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    from src.core.explainer import native_production as native
    native.write_atlas_cinematic_index(root)
    started = await flow.start_post(producer, rec, root, duration=float(summary.get("duration") or 0))
    return {**started, "duracion_s": round(float(summary.get("duration") or 0), 1),
            "capas": summary.get("layers", 0), "palabras": summary.get("words", 0),
            "avisos": summary.get("warnings", [])[:20]}


def _segment_start_times(root: Path) -> dict[str, float]:
    return {row["segmento"]: row["inicio_s"] for row in flow.transcript_hint(root, with_end=True)}


def brief_publication(rec: dict, root: Path | None) -> dict:
    from src.core.agente.designs import atlas_publication
    return atlas_publication.brief(rec, root)


async def deliver_publication(producer, rec: dict, body: dict) -> dict:
    from src.core.agente.designs import atlas_publication
    return await atlas_publication.deliver(producer, rec, body)


def progress(root: Path) -> list[dict]:
    scene = _read_json(root / "assets" / "scene.json", {})
    output = []
    for index, layer in enumerate(scene.get("layers", []), 1):
        output.append({"n": index, "segundo": layer.get("t"), "tipo": layer.get("type"),
                       "detalle": layer.get("text") or layer.get("label") or layer.get("region")})
    return output


_inicios = _segment_start_times
brief_publicacion = brief_publication


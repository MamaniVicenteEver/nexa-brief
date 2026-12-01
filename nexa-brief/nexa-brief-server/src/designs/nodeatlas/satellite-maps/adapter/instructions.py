"""Satellite maps instructions responsibilities."""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

from .catalog import capabilities
from .config import DESIGN, media_limits
from .research import research_limits
from .runtime import styles


def _docs(stage: str) -> str:
    from src.core.agente.designs import docs
    from src.core.agente.designs.english_guidance import translate_guidance
    path = Path(__file__).resolve().parents[1] / "agent-flow" / "prompts" / f"{stage}.md"
    sections = {"investigacion": ["1.", "2.", "3."], "guion": ["1.", "2.", "3."],
                "medios": ["1.", "2.", "3."], "escenas": ["1.", "2.", "3.", "4.", "5.", "6.", "7."]}
    return translate_guidance("mapas-satelitales", stage, docs.read(path, sections[stage]))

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

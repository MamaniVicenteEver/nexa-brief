"""Stage instructions and narrative context."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc
from src.core.explainer import narrative

def _fragment(stage: str, index: int) -> str:
    path = Path(__file__).resolve().parents[1] / "agent-flow" / "prompts" / f"{stage}.md"
    return path.read_text(encoding="utf-8").split("\n<!-- fragment -->\n")[index]

def _words_range(rec) -> list[int]:
    spec = importlib.util.spec_from_file_location("kit_lengths", _kit_dir() / "tools" / "lengths.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    script = {"target_minutes": rec["target_minutes"], "design": cc.DESIGN,
              "format": "short_preparation" if rec.get("short_test") else "standard"}
    return module.of_script(script, cc.DESIGN)["words"]


def _kit_dir() -> Path:
    from src.core.explainer.producer import KIT_DIR
    return KIT_DIR


def _identity(rec) -> dict:
    return rec.get("character_identity") or cc.identity(rec["character_id"])


def brief(rec: dict, stage: str, root=None) -> dict:
    ident = _identity(rec)
    policy = json.loads((settings.templates_dir / 'nodeactualidad/cara-a-cara/assets/guides/editorial-policy.json').read_text())
    base = f"Video about «{rec['topic']}». Request details: {rec.get('description') or 'none'}. Produce editorial content in Latin American Spanish."
    if stage == 'investigacion':
        return {'etapa': stage, 'instrucciones': base + _fragment('research', 0), 'limites': {'markdown_min_chars': 600, 'markdown_max_chars': 20000, 'fuentes_min': 3, 'fuentes_max': 25}}
    if stage == 'guion':
        story = narrative.get_service().get(rec['narrative_id']) if rec.get('narrative_id') else None
        acts = [{'id': a.id, 'funcion': a.function} for a in story.spoken_acts] if story else []
        tones = story.voice.allowed_tones if story else {}
        question = None
        if story and story.checks.question_on_screen and story.question:
            question = {'acto': story.question.act, 'max_palabras': story.question.screen_max_words, 'regla': 'termina en ?; va en el campo on_screen_question de ese segmento'}
        words = _words_range(rec)
        return {'etapa': stage, 'instrucciones': base + f"{_fragment('script', 0)}{ident['nombre']}{_fragment('script', 1)}{ident['tema']}{_fragment('script', 2)}{ident['objetivo']}{_fragment('script', 3)}{ident['publico']}{_fragment('script', 4)}{', '.join(ident['personalidad'])}{_fragment('script', 5)}{ident['estilo']}{_fragment('script', 6)}{policy['spoken']['all']}{_fragment('script', 7)}{policy['spoken'].get(ident['id'], '')}{_fragment('script', 8)}", 'limites': {'palabras_total': words, 'titulo': flow.title_guide(rec), 'actos': acts, 'tone_exacto_por_acto': tones, 'pregunta_en_pantalla': question, 'intensity': 'numero entre 0 y 1', 'publicacion_max_caracteres': cc.PUBLICATION_LIMITS}}
    if stage == 'medios':
        return {'etapa': stage, 'instrucciones': base + _fragment('media', 0), 'limites': {'imagenes_min': 4, 'imagenes_max': 12, 'peso_max_mb': 15, 'formatos': ['jpg', 'png', 'webp'], 'id': 'letras minusculas, numeros y guiones, 3 a 40'}}
    poses = cc.visual_contract(rec['character_id'])['poses']
    return {'etapa': stage, 'instrucciones': base + _fragment('scenes', 0), 'limites': {'planos_min': 12, 'modo': ['duo', 'single'], 'focus': ['left', 'right', 'both'], 'poses': poses, 'titular': '3 a 7 palabras', 'fit': ['cover', 'contain'], 'ejemplo': {'sujetos': [{'id': 'uno', 'titulo': 'TEMA', 'medio': 'id-de-imagen'}], 'planos': [{'t': 0, 'modo': 'single', 'focus': 'left', 'titular': 'TITULAR CORTO', 'pose': 'talk', 'sujetos': ['uno']}], 'apoyos': [{'sujeto': 'uno', 'medio': 'id-de-imagen', 'at': 10, 'dur': 5}]}}}

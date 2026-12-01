"""Localized stage instructions."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from src.config.settings import settings
from src.core.agente import catalog, flow, publication
from src.core.agente.designs import docs
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc

from .config import DESIGN, contract
from .catalog import PLAN_EXAMPLE, COMMON_FIELDS, catalog_view

def _docs(stage: str) -> str:
    from src.core.agente.designs.english_guidance import translate_guidance
    names = {"investigacion": "research", "guion": "script", "medios": "media", "escenas": "scenes"}
    path = Path(__file__).resolve().parents[1] / "agent-flow" / "prompts" / (names[stage] + ".md")
    return translate_guidance(DESIGN, stage, path.read_text(encoding="utf-8"))

def _base(rec: dict) -> str:
    return (f"Video about «{rec['topic']}». Request details: {rec.get('description') or 'none'}. "
            f"Today is {date.today().isoformat()}. Produce the editorial content in Latin American Spanish. A new video contains "
            "only researched data: every fact, figure, name, position and date must come from research within the requested time window; "
            "do not reuse style examples.")

def brief(rec: dict, stage: str, root=None) -> dict:
    if stage == "publicacion":
        from .publication import brief_publication
        return brief_publication(rec, root)
    c = contract()
    lim = c["limites"]
    base = _base(rec)
    if stage == "investigacion":
        return {"etapa": stage, "instrucciones": base + (
            " Research the news within the requested window using web search and submit a Markdown document structured as the ledger "
            "described below: candidates with their scores and selected stories in order; each fact with its figure, date, sources and "
            "status (confirmed, provisional or disputed); people with their verified current positions; and places with longitude and latitude. "
            "Also submit the sources with title, link and publication date; do not invent sources.\n\n" + _docs("investigacion")),
            "limites": lim["investigacion"]}
    if stage == "guion":
        g = lim["guion"]
        return {"etapa": stage, "instrucciones": base + (
            " Write the summary script as spoken text, with one segment per story or part of a story. For each segment submit only its "
            "id and text: the design sets tone, intensity and voice. Publication (titles, thumbnails, description and tags) is submitted "
            "later in its own stage; do not write it here.\n\n" + _docs("guion")),
            "limites": {"segmentos": g["segmentos"], "palabras_total": g["palabras"],
                        "palabras_por_segmento_max": g["palabras_por_segmento_max"]}}
    if stage == "medios":
        m = lim["medios"]
        return {"etapa": stage, "instrucciones": base + (
            " Find the images needed for each story and submit a direct URL for each one (JPG, PNG or WEBP). Use only freely usable sources "
            "or licenses permitting publication, and provide the license and credit. Each image needs a short lowercase id and a description "
            "of what it actually shows; for a portrait, identify the person and their position.\n\n" + _docs("medios")),
            "limites": {"imagenes_min": m["imagenes_min"], "imagenes_max": m["imagenes_max"], "peso_max_mb": 15,
                        "formatos": ["jpg", "png", "webp"], "id": "letras minusculas, numeros y guiones, 3 a 40"}}
    return {"etapa": stage, "instrucciones": base + (
        " Compose the visual plan for the summary: for each script segment select catalog components that show what it says, including their "
        "fields and the spoken word (anchor) where they enter. A component enters at a time in seconds or at a word in that segment prefixed "
        "with @ (for example \"@democratas\", \"@250\", \"@democratas+0.4\"; if the word repeats, \"@palabra#2\" is its second occurrence). "
        "If `out` is omitted, the component exits when the next segment starts. Declare places with longitude and latitude and custom regions "
        "as lists of map countries or states. Refer to images by id in `src`. The server assembles and validates the scene and returns errors "
        "and warnings with their locations in the plan for correction.\n\n" + _docs("escenas")),
        "limites": {"formato_del_plan": PLAN_EXAMPLE, "campos_comunes": COMMON_FIELDS, "piezas": catalog_view(),
                    "camara": c["camara"], "estilos_de_resaltado": ["blue", "white", "red", "yellow", "orange", "green",
                                                                    "hatch-red", "hatch-orange"]}}

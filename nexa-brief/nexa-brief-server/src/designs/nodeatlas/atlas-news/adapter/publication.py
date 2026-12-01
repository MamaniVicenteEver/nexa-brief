"""Publication context, validation and delivery."""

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
from .instructions import _base
from .timing import _segment_start_times, _video_category

def _read_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def publication_rules(rec: dict, root: Path):
    from src.core.explainer.publishing.strategies import resolve_publication_rules
    from .config import design_flow
    return resolve_publication_rules(root, _video_category(root), DESIGN,
                                     overrides=design_flow().publication_strategies, freeze=True)


def brief_publication(rec: dict, root: Path | None) -> dict:
    """Etapa de publicación: reglas vigentes, componentes de miniatura, medios, segmentos y ejemplo."""
    if root is None:
        raise StageError([{"campo": "job", "problema": "the video folder is missing"}], "ERR_WRONG_STAGE")
    publication_contract = contract()["publicacion"]
    script_segments = _read_json(root / "assets/script.json", {}).get("segments", [])
    segment_starts = _segment_start_times(root)
    segments = [{"segmento": f"s{i:02d}", "inicio_s": round(segment_starts.get(f"s{i:02d}", 0.0), 1), "texto": str(segment.get("text", ""))[:140]}
                for i, segment in enumerate(script_segments, start=1)]
    context = publication.publication_context(
        root, design_id=DESIGN, category=_video_category(root),
        example_payload=publication_contract["ejemplo"], segments=segments, strategies=publication_rules(rec, root))
    return {"etapa": "publicacion", "instrucciones": _base(rec) + (
        " Write the video publication: titles, thumbnails, description, tags and pinned comment. Use only the rules and media "
        "in this context; any figure written in digits must appear in the script; do not use emoji. Choose thumbnail A, B or C and complete "
        "the fields for each using its component from the context (`miniaturas` in v1, `thumbnail_components` in v2). Chapters: one starting segment per topic, the first is "
        "s01; the server calculates times. The server assembles sources and credits, so do not write them. "
        "Do not display or save the context, example or package to files: submit it only with the publication tool "
        "(`entregar_publicacion` in v1 or `v2_submit_publication` in v2). If the tool is unavailable, do not substitute a file; say so and stop."),
        "limites": context}


async def deliver_publication(producer, rec, body: dict) -> dict:
    root = root_of(producer, rec)
    manifest = _read_json(root / "manifest.json", {})
    segment_starts = _segment_start_times(root)
    return await publication.deliver(
        producer, rec, root, body, category=_video_category(root), design_id=DESIGN, segment_starts=segment_starts,
        duration=float(manifest.get("duration_seconds") or 0) or None,
        research=_read_json(root / "research.json", {}).get("sources", []),
        licenses=_read_json(root / "licencias.json", {}).get("medios", []), strategies=publication_rules(rec, root))

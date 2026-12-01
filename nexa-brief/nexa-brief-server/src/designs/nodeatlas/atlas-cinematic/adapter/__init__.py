"""Atlas Cinemático adapter for the existing production API."""

from __future__ import annotations

import json

from src.core.agente import flow
from src.core.agente.flow import StageError, root_of

from .config import (
    _voice_choices, _voice_profile, characters, design_flow, durations, media_complete,
    media_limits, narrative_id, plan_request, research_limits, selected_style, styles, voices,
)
from .instructions import brief
from .publication import brief_publication, deliver_publication
from .research import validate_research
from .scenes import deliver_scene, progress, scene_context
from .script import audio, deliver_script

DESIGN = "atlas-cinematico"
THUMBNAIL_FAMILY = "atlas"
STRICT_REVIEW = True
BACKGROUND_MEDIA = True
REVIEW_FORMATS = tuple(design_flow().review_formats)
PUBLISHES_BY_STAGE = any(step.id == "publication" for step in design_flow().stages)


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
        narrative_id=narrative_id(),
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

"""Satellite maps runtime responsibilities."""

from __future__ import annotations

from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of

from .config import DESIGN


def _native():
    from src.core.explainer import native_production
    return native_production

def _showcase():
    return _native().service()

def styles() -> dict:
    """Lista pública de estilos; el Showcase es la fuente única."""
    return _showcase().styles(DESIGN)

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

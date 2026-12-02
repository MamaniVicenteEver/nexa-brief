"""Package entry point for Crónica on the shared historical documentary flow."""

from functools import partial

from src.core.agente.designs.history_album import (
    BACKGROUND_MEDIA, PUBLISHES_BY_STAGE, REOPEN_SCENES_BEFORE_PUBLICATION, REVIEW_FORMATS,
    STRICT_REVIEW, assemble, audio, brief, characters, create, deliver_publication, deliver_scene,
    deliver_script, durations, load_design_flow, media_complete, media_limits, plan_request,
    prepare_publication, prepare_review, progress, recover_creation, research_limits, scene_context,
    validate_research, voice_profile_for,
)

DESIGN = NAME = "cronica"
design_flow = partial(load_design_flow, DESIGN)
voice_profile = partial(voice_profile_for, DESIGN)

def scene_example():
    return [
        {"tipo": "cronica.introv1", "segundo": 0, "duracion": 8,
         "parametros": {"text": "EXAMPLE TITLE"}},
        {"tipo": "cronica.slide", "ancla": "exact spoken phrase",
         "parametros": {"src": "archive-photo", "year": "1970", "text": "ARCHIVE CAPTION", "layout": "right"}},
    ]

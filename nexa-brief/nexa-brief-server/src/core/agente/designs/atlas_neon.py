"""Assistant adapter for Atlas Neón, using its own explainer-kit catalog."""
from __future__ import annotations

from src.core.agente.designs import rough, rough_catalog

NAME = "atlas"
DESIGN = "atlas"
PUBLISHES_BY_STAGE = True
BACKGROUND_MEDIA = True
STRICT_REVIEW = True
THUMBNAIL_FAMILY = "atlas"
REVIEW_FORMATS = ("16x9", "9x16")

characters = rough.characters
durations = rough.durations
plan_request = rough.plan_request
create = rough.create
research_limits = rough.research_limits
validate_research = rough.validate_research
media_limits = rough.media_limits
media_complete = rough.media_complete
scene_context = rough.scene_context
deliver_script = rough.deliver_script
audio = rough.audio
brief_publication = rough.brief_publication
deliver_publication = rough.deliver_publication
prepare_publication = rough.prepare_publication
progress = rough.progress


def brief(record: dict, stage: str, root=None) -> dict:
    if stage != "escenas":
        return rough.brief(record, stage, root)
    return {
        "etapa": stage,
        "instrucciones": (
            "Compose a geographic story using the Atlas catalog and the transcript. "
            "Start at second zero with an Atlas opening. For each later shot use "
            "one second or one exact spoken phrase as its anchor. Represent places, "
            "borders and routes using verified research; reference only submitted "
            "media IDs. Describe and review each medium. Follow the component "
            "contracts and validate the resulting composition in both formats. "
            "The channel closing is added by the production workflow."
        ),
        "limites": {
            "piezas": rough_catalog.public_catalog("atlas"),
            "formato": {"planos": [
                {"tipo": "atlas.introv1", "segundo": 0, "duracion": 5,
                 "parametros": {"text": "EXAMPLE TITLE"}},
                {"tipo": "atlas.country", "ancla": "exact spoken phrase",
                 "parametros": {"country": "Germany", "label": "Germany"}},
            ]},
            "reglas": {"duracion_o_hasta": "provide at most one of duration or until",
                       "segundo_o_ancla": "provide exactly one second or anchor"},
        },
    }


def assemble(root, record: dict, plan: dict) -> dict:
    return rough.assemble(root, record, plan, family="atlas")


async def deliver_scene(producer, record: dict, scene: dict) -> dict:
    return await rough.deliver_scene(producer, record, scene, family="atlas")

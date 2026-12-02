"""Identity and capabilities of the Imperio package."""

import json

from src.config.settings import settings
from src.core.agent.orchestrator import load_flow
from src.core.agent.registry import packages
from src.core.agente.designs import rough

DESIGN = NAME = "imperio"
PUBLISHES_BY_STAGE = BACKGROUND_MEDIA = STRICT_REVIEW = True
REVIEW_FORMATS = ("16x9", "9x16")
REOPEN_SCENES_BEFORE_PUBLICATION = True

characters = rough.characters
durations = rough.durations
plan_request = rough.plan_request


async def create(producer, *, category, design, topic, description, minutes, short, character,
                 creation_key=None, request_digest=None):
    return await rough.create(
        producer, category=category, design=design, topic=topic, description=description,
        minutes=minutes, short=short, character=character, creation_key=creation_key,
        request_digest=request_digest, external_editorial=True,
    )


async def recover_creation(producer, record):
    if record.get("agent") != "assistant" or record.get("agente_stage") not in {None, "investigacion"}:
        raise ValueError("This production cannot be initialized again")
    return await rough.initialize(producer, record, resume=True)


def package():
    return packages(settings.templates_dir)[DESIGN]


def design_flow():
    return load_flow(package())


def voice_profile():
    reference = json.loads(package().profile("narration").read_text(encoding="utf-8"))
    return json.loads((settings.templates_dir / reference["source"]).read_text(encoding="utf-8"))[reference["field"]]

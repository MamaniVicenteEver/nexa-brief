"""Shared MCP stages for the archival album designs in NodeHistory."""

import json

from src.config.settings import settings
from src.core.agent.orchestrator import load_flow
from src.core.agent.prompt_loader import load_prompt
from src.core.agent.registry import packages
from src.core.agente.designs import rough, rough_catalog
from src.core.agente.designs.rough import (
    audio, characters, deliver_script, durations, media_complete, media_limits,
    plan_request, prepare_publication, progress, research_limits, scene_context, validate_research,
)
from src.core.agente.flow import StageError, root_of
from src.core.explainer.publishing.strategies import resolve_publication_rules

PUBLISHES_BY_STAGE = BACKGROUND_MEDIA = STRICT_REVIEW = True
REVIEW_FORMATS = ("16x9", "9x16")
REOPEN_SCENES_BEFORE_PUBLICATION = True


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


def _package(design):
    return packages(settings.templates_dir)[design]


def load_design_flow(design):
    return load_flow(_package(design))


def voice_profile_for(design):
    reference = json.loads(_package(design).profile("narration").read_text(encoding="utf-8"))
    source = settings.templates_dir / reference["source"]
    return json.loads(source.read_text(encoding="utf-8"))[reference["field"]]


def _publication_rules(record, root, design_flow):
    return resolve_publication_rules(root, record["category_path"], record["design"],
                                     overrides=design_flow.publication_strategies, freeze=True)


def brief(record, stage, root=None):
    design = record["design"]
    package = _package(design)
    design_flow = load_flow(package)
    prompt = load_prompt(package, design_flow.step(stage))
    if stage == "publicacion":
        if root is None:
            raise StageError([{"campo": "job", "problema": "the video is missing"}], "ERR_WRONG_STAGE")
        publication = rough.brief_publication(record, root, strategies=_publication_rules(record, root, design_flow))
        publication["instrucciones"] += "\n\n" + prompt
        return publication
    if stage != "escenas":
        result = rough.brief(record, stage, root)
        result["instrucciones"] += "\n\n" + prompt
        return result
    return {
        "etapa": stage,
        "instrucciones": prompt + (
            " If the script defines a final question, use common.question with its exact text "
            "and anchor its end to the start of the closing."
        ),
        "limites": {
            "piezas": rough_catalog.public_catalog(design),
            "formato": {"planos": package.load_adapter().scene_example()},
            "reglas": {"duracion_o_hasta": "provide at most one duration or until",
                       "segundo_o_ancla": "provide exactly one second or anchor"},
        },
    }


async def deliver_publication(producer, record, body):
    root = root_of(producer, record)
    rules = _publication_rules(record, root, load_design_flow(record["design"]))
    return await rough.deliver_publication(producer, record, body, strategies=rules)


def assemble(root, record, plan):
    return rough.assemble(root, record, plan, family=record["design"])


async def deliver_scene(producer, record, scene):
    return await rough.deliver_scene(producer, record, scene, family=record["design"])


async def prepare_review(page):
    await page.wait_for_function("() => !!window.__promo?.seek", timeout=180_000)
    await page.evaluate("""async () => {
        await document.fonts.ready;
        if (window.__tabloidFontReady) await window.__tabloidFontReady;
        await window.__promo.seek(Number(new URLSearchParams(location.search).get("t") || 0));
    }""")

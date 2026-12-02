"""Resolve and reuse the same editorial rules through delivery and retries."""

from src.core.agent.prompt_loader import load_prompt
from src.core.agente.designs import rough
from src.core.agente.flow import StageError, root_of
from src.core.explainer.publishing.strategies import resolve_publication_rules

from .config import DESIGN, design_flow, package

prepare_publication = rough.prepare_publication


def publication_rules(record, root):
    return resolve_publication_rules(root, record["category_path"], DESIGN,
                                     overrides=design_flow().publication_strategies, freeze=True)


def brief_publication(record, root):
    if root is None:
        raise StageError([{"campo": "job", "problema": "the video is missing"}], "ERR_WRONG_STAGE")
    brief = rough.brief_publication(record, root, strategies=publication_rules(record, root))
    brief["instrucciones"] += "\n\n" + load_prompt(package(), design_flow().step("publicacion"))
    return brief


async def deliver_publication(producer, record, body):
    thumbnail = body.get("miniatura", body.get("thumbnail"))
    if isinstance(thumbnail, dict):
        tabloid = thumbnail.get("tabloide", thumbnail.get("tabloid"))
        if not isinstance(tabloid, dict) or not (tabloid.get("imagen") or tabloid.get("image")):
            raise StageError([{"campo": "miniatura.tabloide.imagen", "problema": "provide a photograph for opening C"}])
    root = root_of(producer, record)
    return await rough.deliver_publication(producer, record, body, strategies=publication_rules(record, root))

"""Use the same editorial rules for instructions, submission and review."""

from __future__ import annotations

from pathlib import Path

from src.core.agente.designs import atlas_publication
from src.core.agente.flow import root_of
from src.core.explainer.publishing.strategies import resolve_publication_rules

from .config import design_flow, stage_prompt


def publication_rules(rec: dict, root: Path | None):
    if root is None:
        return None
    return resolve_publication_rules(
        root, rec["category_path"].split("/", 1)[0], rec["design"],
        overrides=design_flow().publication_strategies, freeze=True,
    )


def brief_publication(rec: dict, root: Path | None):
    return atlas_publication.brief(
        rec, root, instructions=stage_prompt("publicacion"), strategies=publication_rules(rec, root),
    )


async def deliver_publication(producer, rec: dict, body: dict) -> dict:
    root = root_of(producer, rec)
    return await atlas_publication.deliver(producer, rec, body, strategies=publication_rules(rec, root))


brief_publicacion = brief_publication
entregar_publicacion = deliver_publication

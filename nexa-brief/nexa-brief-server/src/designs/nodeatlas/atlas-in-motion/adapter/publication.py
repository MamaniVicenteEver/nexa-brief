"""Atlas in Motion uses the shared Atlas publication contract."""

from pathlib import Path

from src.core.agente.designs import atlas_publication
from src.core.agente.flow import root_of
from src.core.explainer.publishing.strategies import resolve_publication_rules

from .config import design_flow


def _rules(rec: dict, root: Path):
    return resolve_publication_rules(
        root, rec["category_path"], rec["design"],
        overrides=design_flow().publication_strategies, freeze=True,
    )


def brief_publication(rec: dict, root: Path | None) -> dict:
    if root is None:
        return atlas_publication.brief(rec, root)
    return atlas_publication.brief(rec, root, strategies=_rules(rec, root))


async def deliver_publication(producer, rec: dict, body: dict) -> dict:
    return await atlas_publication.deliver(
        producer, rec, body, strategies=_rules(rec, root_of(producer, rec)),
    )


brief_publicacion = brief_publication
entregar_publicacion = deliver_publication

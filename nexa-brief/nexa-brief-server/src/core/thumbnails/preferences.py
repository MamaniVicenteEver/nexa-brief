"""Profile overrides for the recipe order defined by a design's collection."""

from __future__ import annotations

import re

from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.explainer.editions.io import read, safe, write

from . import catalog


def _path(category: str, design: str):
    if not re.fullmatch(r"[a-z0-9_]+", category) or not re.fullmatch(r"[a-z0-9_-]+", design):
        raise ValueError("Invalid thumbnail preference target")
    return safe(layout_for_settings(settings).data_dir, "explainer", "thumbnail-preferences", category, f"{design}.json")


def effective(category: str, design: str) -> list[str]:
    category = catalog.category_key(category)
    try:
        return read(_path(category, design))["preferred_recipe_ids"]
    except FileNotFoundError:
        return catalog.design_policy(category, design).get("preferred_recipe_ids", [])


def save(category: str, design: str, ids: list[str]) -> list[str]:
    category = catalog.category_key(category)
    available = {row["id"] for row in catalog.scoped_entries(category, design)}
    if not available or set(ids) - available or len(ids) != len(set(ids)):
        raise ValueError("Selecciona recetas 16:9 distintas disponibles para esta plantilla")
    write(_path(category, design), {"preferred_recipe_ids": ids})
    return ids

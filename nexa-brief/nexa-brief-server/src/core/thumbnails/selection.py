"""Shared ordering for Showcase and MCP. The agent evaluates editorial fit."""

from __future__ import annotations

from . import catalog, preferences


def resolve_request(category: str, design: str, recipe_id: str) -> str:
    row = catalog.find(recipe_id)
    if row not in catalog.scoped_entries(category, design):
        raise ValueError("The requested 16:9 recipe is unavailable for this design")
    return row["id"]


def plan(category: str, design: str, requested: str | None = None, *,
         scope: str = "auto", format: str = "16:9") -> tuple[dict, list[dict]]:
    rows = catalog.scoped_entries(category, design, scope=scope, format=format)
    by_id = {row["id"]: row for row in rows}
    preferred = [ident for ident in preferences.effective(category, design) if ident in by_id] if rows else []
    priority = dict.fromkeys([*([requested] if requested in by_id else []), *preferred, *by_id])
    return {
        "preferred_recipe_ids": preferred,
        "requested_recipe_id": requested,
        "option_count": catalog.design_policy(category, design)["option_count"],
    }, [by_id[ident] for ident in priority]

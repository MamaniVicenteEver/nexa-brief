"""Expose only language editions declared by registered video packages."""
from __future__ import annotations

import json
import re
from pathlib import Path

from src.core.agent.registry import localization_dir, packages

_LOCALE = re.compile(r"[a-z]{2}-[A-Z]{2}\Z")


def add_video_languages(catalog: dict, templates: Path) -> dict:
    registered = packages(templates)
    for category in catalog["categorias"]:
        for design in category["disenos"]:
            languages = {"status": "not_declared", "original": None, "editions": []}
            package = registered.get(design["id"])
            if package and package.manifest.get("localization_dir") == "localization":
                directory = localization_dir(templates, design["id"])
                flow = directory / "flow.json"
                if flow.is_symlink():
                    raise ValueError("Invalid language contract")
                data = json.loads(flow.read_text(encoding="utf-8"))
                locales = data.get("locales")
                if not isinstance(locales, list) or any(not isinstance(x, str) or not _LOCALE.fullmatch(x) for x in locales):
                    raise ValueError("Invalid declared locales")
                original = directory / "identity" / "markets" / "es-419.json"
                if not original.is_file() or original.is_symlink():
                    raise ValueError("Original language is not declared")
                editions = []
                for locale in locales:
                    market = directory / "identity" / "markets" / f"{locale}.json"
                    if market.is_symlink() or not market.is_file():
                        raise ValueError("Language market is not declared")
                    metadata = json.loads(market.read_text(encoding="utf-8"))
                    if metadata.get("market") != locale:
                        raise ValueError("Language market does not match")
                    editions.append({"locale": locale, "status": metadata.get("status", "unknown"), "mode": "edition"})
                languages = {"status": "declared", "original": "es-419", "editions": editions}
            design["languages"] = languages
    return catalog

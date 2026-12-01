"""Resolve voice and closing metadata for bundled and packaged designs."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]


def load_design(design: str) -> dict:
    explicit = Path(design)
    if explicit.is_file():
        return json.loads(explicit.read_text(encoding="utf-8"))
    legacy = KIT / "designs" / design / "design.json"
    if legacy.is_file():
        return json.loads(legacy.read_text(encoding="utf-8"))
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", design):
        templates = KIT.parents[1]
        server = str(templates.parents[1])
        if server not in sys.path:
            sys.path.append(server)
        from src.core.agent.registry import packages

        package = packages(templates).get(design)
        if package is not None and (profile := package.profile("voice")) is not None:
            metadata = {key: package.manifest[key] for key in ("family", "outro_channel") if key in package.manifest}
            return {**metadata, **json.loads(profile.read_text(encoding="utf-8"))}
    return json.loads(legacy.read_text(encoding="utf-8"))

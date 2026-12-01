"""Version-checked English guidance derived from the Spanish design documents.

The Spanish source remains authoritative. If it changes, return it with an
explicit warning instead of silently serving a stale translation.
"""
from __future__ import annotations

import hashlib
import json





_GUIDANCE = {}


def translate_guidance(design: str, stage: str, original: str) -> str:
    if design == "noticiero":
        design = "sandbox-a476d9552a6cf43f01c78eb8"
    entry = _GUIDANCE.get((design, stage))
    if entry is None:
        from src.config.settings import settings
        from src.core.agent.registry import packages

        package = packages(settings.templates_dir).get(design)
        path = package.flow_dir / "prompts/english-guidance.json" if package else None
        if path is not None and not path.is_symlink() and path.is_file():
            translated = json.loads(path.read_text(encoding="utf-8")).get(stage)
            if translated:
                entry = translated["source_sha256"], translated["text"]
    if entry is None:
        return original
    expected, translated = entry
    if hashlib.sha256(original.encode("utf-8")).hexdigest() != expected:
        return "[English guidance requires an update; the current authoritative guidance follows.]\n\n" + original
    return translated

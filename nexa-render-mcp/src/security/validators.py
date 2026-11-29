"""Validate opaque IDs and free text."""
from __future__ import annotations

import re

ALIAS = {
    "category": re.compile(r"^cat_[0-9a-f]{6}$"),
    "design": re.compile(r"^tpl_[0-9a-f]{6}$"),
    "character": re.compile(r"^per_[0-9a-f]{6}$"),
    "job": re.compile(r"^job_[0-9a-f]{10}$"),
}
_LEGACY_KINDS = {"categoria": "category", "diseno": "design", "personaje": "character"}
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def alias_ok(kind: str, value: str) -> bool:
    canonical_kind = _LEGACY_KINDS.get(kind, kind)
    return bool(ALIAS[canonical_kind].fullmatch(value))


def text_ok(value: str) -> bool:
    return not (_CONTROL.search(value) or "<" in value or ">" in value)

"""Validacion de entradas: alias con forma fija y texto libre sin caracteres peligrosos."""
from __future__ import annotations

import re

ALIAS = {
    "categoria": re.compile(r"^cat_[0-9a-f]{6}$"),
    "diseno": re.compile(r"^tpl_[0-9a-f]{6}$"),
    "personaje": re.compile(r"^per_[0-9a-f]{6}$"),
    "job": re.compile(r"^job_[0-9a-f]{10}$"),
}
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def alias_ok(kind: str, value: str) -> bool:
    return bool(ALIAS[kind].fullmatch(value))


def text_ok(value: str) -> bool:
    return not (_CONTROL.search(value) or "<" in value or ">" in value)

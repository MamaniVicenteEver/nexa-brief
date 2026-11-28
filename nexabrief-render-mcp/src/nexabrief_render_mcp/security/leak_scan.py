"""Busca en una respuesta rutas, nombres de motores o ids reales que no deben salir."""
from __future__ import annotations

import re

PATTERNS = [
    re.compile(r"/home/|/Users/|/root/|\.local/share|nexa-brief-server|productions/"),
    re.compile(r"\b(playwright|ffmpeg|chromium|hyperframes|remotion|whisper|codex|claude|haiku|gemini|deepseek)\b", re.I),
    re.compile(r"Traceback|\.py\"|File \""),
    re.compile(r"_pizarra|nodeaction|explainer[-_]kit|kit\.py|work/|assets/"),
]


def leaks(text: str) -> list[str]:
    return [p.pattern for p in PATTERNS if p.search(text)]

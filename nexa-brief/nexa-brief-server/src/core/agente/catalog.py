"""Catalogo habilitado para pedidos externos y traduccion de estados internos a publicos.

Solo lo que aparece en `enabled.json` se puede pedir desde fuera. Agregar un diseno nuevo
es agregar una entrada alli; no hay que tocar el router.
"""
from __future__ import annotations

import json
from pathlib import Path

ENABLED_FILE = Path(__file__).with_name("enabled.json")

# Estado interno del productor -> estado publico.
STATE_MAP = {
    "queued": "queued",
    "creating": "processing",
    "producing": "processing",
    "finishing": "processing",
    "recording": "processing",
    "ready": "completed",
    "done": "completed",
    "incomplete": "needs_review",
    "failed": "failed",
}

# Fase interna -> etapa publica y avance aproximado (0-100).
STAGE_MAP = {
    "guion": ("guion", 15),
    "media_seleccion": ("medios", 35),
    "voice": ("voz", 45),
    "transcribe": ("transcripcion", 60),
    "storyboard": ("escenas", 80),
    "finishing": ("revision tecnica", 92),
}


def load() -> dict:
    return json.loads(ENABLED_FILE.read_text(encoding="utf-8"))


def find(category_id: str, design_id: str) -> tuple[dict, dict] | None:
    for category in load()["categorias"]:
        if category["id"] != category_id:
            continue
        for design in category["disenos"]:
            if design["id"] == design_id:
                return category, design
    return None


def design(design_id: str) -> dict | None:
    """Entrada de un diseno habilitado (sin importar su categoria)."""
    for category in load()["categorias"]:
        for item in category["disenos"]:
            if item["id"] == design_id:
                return item
    return None


def thumbnail_enabled(design_id: str) -> bool:
    """¿El diseño tiene miniatura? Campo `miniatura` de enabled.json (por defecto, no)."""
    found = design(design_id)
    return bool(found and found.get("miniatura"))


miniatura = thumbnail_enabled


def public_state(record: dict) -> tuple[str, str | None, int]:
    state = STATE_MAP.get(record.get("state", ""), "processing")
    if state == "completed":
        return state, None, 100
    stage, progress = STAGE_MAP.get(record.get("phase") or "", (None, 5))
    return state, stage, progress if state != "queued" else 0

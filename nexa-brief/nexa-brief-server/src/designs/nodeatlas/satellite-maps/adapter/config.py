"""Satellite maps config responsibilities."""

from __future__ import annotations

import json
import re
from pathlib import Path
from src.config.settings import settings



NAME = "mapas_satelitales"

DESIGN = "mapas-satelitales"

PUBLISHES_BY_STAGE = True

STRICT_REVIEW = True

BACKGROUND_MEDIA = True

THUMBNAIL_FAMILY = "atlas"

REVIEW_FORMATS = ("16x9", "9x16")

_ID = re.compile(r"^[a-z][a-z0-9_]{1,29}$")

_SUPPORTED_PREFIXES = ("map.layer.", "map.transition.")

_SUPPORTED_EXACT = {
    "map.camera.key", "map.place", "map.region", "map.satellite", "proto.intro",
    "proto.captions", "proto.media-window",
}

_PLAN_KEYS = {"lugares", "regiones", "satelites", "ventanas", "intro", "captions", "segmentos"}

_SEGMENT_KEYS = {"id", "camara", "capas"}

_CAMERA_KEYS = {"ancla", "campos"}

_LAYER_KEYS = {"pieza", "ancla", "salida", "parametros"}

def _script(root: Path) -> dict:
    try:
        return json.loads((root / "assets/script.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def _read(root: Path, relative: str, fallback):
    try:
        return json.loads((root / relative).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback

def _duration(root: Path) -> float:
    lyrics = _read(root, "assets/lyrics.json", {})
    metadata = lyrics.get("metadata", {}) if isinstance(lyrics, dict) else {}
    value = metadata.get("duration")
    if value is not None:
        return float(value)
    rows = lyrics.get("segments", []) if isinstance(lyrics, dict) else []
    ends = [float(row.get("end", 0)) for row in rows if isinstance(row, dict)]
    return max(ends, default=0.0)

def characters() -> list[dict]:
    return []

def design_flow():
    from src.core.agent.orchestrator import load_flow
    from src.core.agent.registry import DesignPackage

    package_root = Path(__file__).resolve().parents[1]
    manifest = json.loads((package_root / "design.json").read_text(encoding="utf-8"))
    return load_flow(DesignPackage(package_root, manifest))

def durations() -> dict:
    rules = design_flow()
    return {"prueba_corta_min": [rules.short_test_minutes] * 2, "normal_min": list(rules.standard_minutes)}

def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    if minutes is None:
        return None, False, []
    rules = design_flow()
    if minutes == rules.short_test_minutes:
        return minutes, True, []
    if rules.standard_minutes[0] <= minutes <= rules.standard_minutes[1]:
        return minutes, False, []
    return minutes, False, [{"campo": "duracion_min", "problema": "use 2 for a short test or 5 to 30 minutes"}]

def media_limits() -> dict:
    return {**design_flow().media_limits,
            "licencias_permitidas": ["Dominio Público", "CC0", "CC BY", "CC BY-SA", "Pexels", "Pixabay"]}

def media_complete(rec: dict, images: int, clips: int) -> bool:
    limits = media_limits()
    return limits["imagenes_min"] <= images <= limits["imagenes_max"] and clips == 0

def kit() -> Path:
    return settings.templates_dir / "nodeatlas/mapas-satelitales/_mapas"

"""Existing limits, data paths and configuration for Atlas in Motion."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
from src.core.agente.flow import StageError
from src.core.agent.orchestrator import load_flow
from src.core.agent.registry import DesignPackage


PACKAGE_DIR = Path(__file__).resolve().parents[1]


def package() -> DesignPackage:
    return DesignPackage(PACKAGE_DIR, json.loads((PACKAGE_DIR / "design.json").read_text(encoding="utf-8")))


def design_flow():
    return load_flow(package())


REVIEW_FORMATS = tuple(design_flow().review_formats)
PUBLISHES_BY_STAGE = any(step.id == "publication" for step in design_flow().stages)



NAME = "atlas_en_movimiento"


DESIGN = "atlas-en-movimiento"


THUMBNAIL_FAMILY = "atlas"


STRICT_REVIEW = True


BACKGROUND_MEDIA = True


def characters() -> list[dict]:
    return []


def durations() -> dict:
    rules = design_flow()
    return {"prueba_corta_min": [rules.short_test_minutes] * 2, "normal_min": list(rules.standard_minutes)}


def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    if minutes is None:
        return None, False, []
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not math.isfinite(minutes):
        return minutes, False, [{"campo": "duracion_min", "problema": "use 2 for a short test or 3 to 30 minutes"}]
    rules = design_flow()
    if minutes == rules.short_test_minutes:
        return minutes, True, []
    if rules.standard_minutes[0] <= minutes <= rules.standard_minutes[1]:
        return minutes, False, []
    return minutes, False, [{"campo": "duracion_min", "problema": "use 2 for a short test or 3 to 30 minutes"}]


def research_limits() -> dict:
    return design_flow().research_limits


def media_limits() -> dict:
    return design_flow().media_limits


def _target_limits(rec: dict) -> dict:
    """Consulta las cantidades vigentes del productor en lugar de replicar sus reglas."""
    from src.core.explainer.producer import KIT_DIR
    path = KIT_DIR / "tools/lengths.py"
    spec = importlib.util.spec_from_file_location("atlas_en_movimiento_lengths", path)
    if spec is None or spec.loader is None:
        raise StageError([{"campo": "guion", "problema": "could not load the script limits"}])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    script = {"design": DESIGN, "target_minutes": float(rec.get("target_minutes") or 10)}
    if rec.get("short_test"):
        script["format"] = "short_preparation"
    return module.of_script(script, DESIGN)


def _read_json(path: Path, fallback):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, (dict, list)) else fallback
    except (OSError, ValueError):
        return fallback


def _write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

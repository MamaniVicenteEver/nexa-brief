"""Atlas Cinemático's data, engine and capability declarations."""

from __future__ import annotations

import json
from pathlib import Path

from src.config.settings import settings
from src.core.agent.orchestrator import load_flow
from src.core.agent.prompt_loader import load_prompt
from src.core.agent.registry import DesignPackage
from src.core.agente.flow import StageError

PACKAGE_DIR = Path(__file__).resolve().parents[1]


def package() -> DesignPackage:
    return DesignPackage(PACKAGE_DIR, json.loads((PACKAGE_DIR / "design.json").read_text(encoding="utf-8")))


def design_flow():
    return load_flow(package())


def stage_prompt(stage: str) -> str:
    return load_prompt(package(), design_flow().step(stage), publication_default=(
        PACKAGE_DIR.parents[2] / "content_strategy/video_publication/publication.md"
    ))


def _engine() -> Path:
    from src.core.explainer.engine_locations import safe_root
    return safe_root(settings.templates_dir, package().manifest["engine_root"])


def _read_json(path: Path, fallback=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


def narrative_id() -> str:
    profile = _read_json(PACKAGE_DIR / package().manifest["agent_profiles"]["narrative"])
    return profile["id"]


def _voice_profile() -> dict:
    profile = _read_json(PACKAGE_DIR / package().manifest["agent_profiles"]["voice"])
    if not isinstance(profile, dict) or not isinstance(profile.get("voice"), dict):
        raise ValueError("The Atlas Cinemático voice profile is invalid")
    return profile


def _voice_choices() -> tuple[list[dict], str]:
    profile = _voice_profile()["voice"]
    choices = profile.get("choices") or [{"id": profile.get("voice"), "label": profile.get("voice"), "default": True}]
    voices = [
        {"id": row["id"], "name": row.get("label", row["id"]),
         "description": row.get("description", "Voice configured for Latin American Spanish narration.")}
        for row in choices if isinstance(row, dict) and isinstance(row.get("id"), str)
    ]
    default = next((row["id"] for row in choices if isinstance(row, dict) and row.get("default")), profile.get("voice"))
    if not voices or default not in {row["id"] for row in voices}:
        raise ValueError("The profile must declare available voices and a default voice")
    return voices, default


def voices() -> dict:
    options, default = _voice_choices()
    return {"voices": options, "default": default}


def _component_catalog() -> dict:
    catalog = _read_json(_engine() / "components.json")
    if not isinstance(catalog, dict) or not isinstance(catalog.get("components"), list):
        raise ValueError("Could not read the Atlas Cinemático catalog")
    return catalog


def _look_ids() -> list[str]:
    catalog = _component_catalog()
    ids = {
        str(component.get("demo", {}).get("look"))
        for component in catalog["components"]
        if component.get("target") == "looks" and isinstance(component.get("demo"), dict)
    }
    return sorted(ident for ident in ids if ident and (_engine() / "looks" / f"{ident}.json").is_file())


def styles() -> dict:
    from src.core.explainer.native_production import atlas_cinematic_styles
    return atlas_cinematic_styles()


def selected_style(style_id: str | None = None) -> tuple[dict, dict]:
    from src.core.explainer.native_production import atlas_cinematic_selected_style
    return atlas_cinematic_selected_style(style_id)


def characters() -> list[dict]:
    return []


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
    return minutes, False, [{"campo": "duracion_min", "problema": "use 2 for a short test or between 5 and 30 minutes"}]


def research_limits() -> dict:
    return design_flow().research_limits


def media_limits() -> dict:
    return design_flow().media_limits


def media_complete(rec: dict, images: int, clips: int) -> bool:
    return images >= media_limits()["imagenes_min"] and clips == 0


def _public_validation_error(message: str) -> str:
    from src.core.agente.designs.docs import INTERNAL
    message = str(message)
    if INTERNAL.search(message) or "/home/" in message or "\\" in message:
        return "The validator found an incomplete resource or field; review the plan, sources and submitted media."
    return message[:250]

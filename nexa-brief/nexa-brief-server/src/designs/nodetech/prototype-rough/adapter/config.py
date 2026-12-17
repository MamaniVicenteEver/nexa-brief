from pathlib import Path
from src.core.agent.orchestrator import load_flow
from src.core.agent.registry import packages
from src.config.settings import settings
from src.core.agente.designs import rough
NAME = DESIGN = "rough"
PUBLISHES_BY_STAGE = BACKGROUND_MEDIA = True
REVIEW_FORMATS = ("16x9", "9x16")
PACKAGE_DIR = Path(__file__).resolve().parents[1]
characters = rough.characters


def durations():
    return {**rough.durations(), "normal_min": list(design_flow().standard_minutes)}


def plan_request(minutes):
    low, high = design_flow().standard_minutes
    if minutes is None or minutes == 2:
        return rough.plan_request(minutes)
    if low <= minutes <= high:
        return minutes, False, []
    return minutes, False, [{"campo": "duracion_min", "problema": f"use 2 for a test or {low} to {high} minutes"}]


create = rough.create
def design_flow():
    return load_flow(packages(settings.templates_dir)[DESIGN])

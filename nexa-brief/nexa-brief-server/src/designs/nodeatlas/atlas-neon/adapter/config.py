"""Configuration for the packaged Atlas Neón adapter."""
from pathlib import Path
from src.core.agent.orchestrator import load_flow
from src.core.agent.registry import packages
from src.config.settings import settings
from src.core.agente.designs import rough

NAME = DESIGN = "atlas"
PUBLISHES_BY_STAGE = BACKGROUND_MEDIA = STRICT_REVIEW = True
THUMBNAIL_FAMILY = "atlas"
REVIEW_FORMATS = ("16x9", "9x16")
PACKAGE_DIR = Path(__file__).resolve().parents[1]
characters = rough.characters
durations = rough.durations
plan_request = rough.plan_request
create = rough.create

def design_flow():
    return load_flow(packages(settings.templates_dir)[DESIGN])

def voice_profile():
    import json
    profile = json.loads((PACKAGE_DIR / "profiles/narration.json").read_text(encoding="utf-8"))
    source = settings.templates_dir / profile["source"]
    return json.loads(source.read_text(encoding="utf-8"))[profile["field"]]

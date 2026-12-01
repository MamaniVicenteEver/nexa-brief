"""Configuration, shared engine and production setup."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from src.config.settings import settings
from src.core.agente import catalog, flow, publication
from src.core.agente.designs import docs
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc

NAME = "noticiero"

DESIGN = "sandbox-a476d9552a6cf43f01c78eb8"

PUBLISHES_BY_STAGE = True

BACKGROUND_MEDIA = True

STRICT_REVIEW = True

REVIEW_FORMATS = ("16x9", "9x16")

COMMON = {"type", "t", "out", "dur", "exit", "x", "y", "at", "dx", "dy", "scale", "scalePortrait", "scaleLandscape",
          "font", "weight", "color", "upper", "tracking"}

EXCLUDED_TYPES = {"flag-fill"}

_ID = re.compile(r"^[a-z][a-z0-9_]{1,29}$")

_PLACE_KEYS = ("at", "from", "to")

_TOLERANCE_BEFORE, _TOLERANCE_AFTER = 1.0, 0.3

_MAX_ERRORS = 30

PACKAGE_DIR = Path(__file__).resolve().parents[1]

def design_flow():
    from src.core.agent.orchestrator import load_flow
    from src.core.agent.registry import DesignPackage
    manifest = json.loads((PACKAGE_DIR / "design.json").read_text(encoding="utf-8"))
    return load_flow(DesignPackage(PACKAGE_DIR, manifest))

def _entry() -> dict:
    found = catalog.design(DESIGN)
    if found is None:
        raise StageError([{"campo": "diseno", "problema": "not available"}], "ERR_NOT_FOUND")
    return found

def _contract_path() -> Path:
    _entry()
    return PACKAGE_DIR / "profiles/agent-contract.json"

def kit() -> Path:
    return settings.templates_dir / "nodeatlas/atlas-cinematico/_atlas/noticiero"

def contract() -> dict:
    return json.loads(_contract_path().read_text(encoding="utf-8"))


def _module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _check_module():
    return _module("noticiero_check", kit() / "tools" / "check.py")


def _scene_lib():
    sys.path.insert(0, str(kit() / "tools"))
    try:
        return _module("noticiero_escena_lib", kit() / "tools" / "escena_lib.py")
    finally:
        sys.path.remove(str(kit() / "tools"))


def _kit_dir() -> Path:
    from src.core.explainer.producer import KIT_DIR
    return KIT_DIR


def characters() -> list[dict]:
    return []


def styles() -> dict:
    from src.core.explainer import native_production as native
    return native.service().styles(DESIGN)


def durations() -> dict:
    return {"fija_s": contract()["limites"]["voz"]["duracion_s"], "nota": "duration must stay within the range set by the design"}


def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    return None, False, []

async def create(producer, *, category, design, topic, description, minutes, short, character, style=None,
                 creation_key=None, request_digest=None) -> dict:
    rec = await producer.submit(
        category_path=category, design=design, topic=topic, description=description, agent="claude",
        minutes=None, short_test=False, character_id=None, estilo=style, auto_record=False, not_before=flow.FAR_FUTURE,
        **flow.creation_options(creation_key, request_digest),
    )
    # El noticiero tiene estilo propio: sin arco narrativo ni nivel de titulo (GUION.md).
    await producer._update(rec["production_id"], narrative_id=None, title_level=None, target_minutes=3.0)
    rec = await flow.open_record(producer, producer.get(rec["production_id"]))
    root = root_of(producer, rec)
    from src.core.explainer import native_production as native
    native.scaffold(rec, root)
    producer._prepare_video(rec, root)
    (root / "work/voice.json").write_bytes((PACKAGE_DIR / "profiles/voices.json").read_bytes())
    return rec

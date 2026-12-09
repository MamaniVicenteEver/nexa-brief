"""Cara a Cara configuration and runtime setup."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc
from src.core.explainer import narrative

NAME = "cara-a-cara"

def design_flow():
    from src.core.agent.orchestrator import load_flow
    from src.core.agent.registry import DesignPackage
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "design.json").read_text(encoding="utf-8"))
    return load_flow(DesignPackage(root, manifest))

def characters() -> list[dict]:
    out = []
    for character_id in sorted(cc.CHARACTERS):
        try:
            data = cc.identity(character_id)
        except (ValueError, OSError):
            continue
        out.append({"id": character_id, "nombre": data.get("nombre", character_id),
                    "tema": data.get("tema", ""), "personalidad": data.get("personalidad", [])})
    return out


def durations() -> dict:
    rules = design_flow()
    return {"prueba_corta_min": [rules.short_test_minutes] * 2, "normal_min": list(rules.standard_minutes)}


def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    """(minutos, prueba corta, errores): este diseno acepta 2 (prueba corta) o 5 a 30."""
    fields, short = [], False
    if minutes is not None:
        if minutes < 2:
            fields.append({"campo": "duracion_min", "problema": "minimum 2 (short test) or 5 to 30"})
        elif minutes == 2:
            short = True
        elif minutes < 5:
            fields.append({"campo": "duracion_min", "problema": "use 2 (short test) or 5 to 30"})
    return minutes, short, fields


async def create(producer, *, category, design, topic, description, minutes, short, character,
                 creation_key=None, request_digest=None) -> dict:
    rec = await producer.submit(
        category_path=category, design=design, topic=topic, description=description, external_editorial=True,
        minutes=minutes, short_test=short, character_id=character, auto_record=False,
        **flow.creation_options(creation_key, request_digest),
    )
    return await recover_creation(producer, rec)


async def recover_creation(producer, rec: dict) -> dict:
    from pathlib import Path
    from tempfile import TemporaryDirectory

    rec = await flow.open_record(producer, rec)
    root = root_of(producer, rec)
    if not root.exists():
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".cara-a-cara-", dir=root.parent) as directory:
            initial = Path(directory) / "episode"
            cc.scaffold(rec, initial)
            initial.rename(root)
    producer._prepare_video(rec, root)
    return rec

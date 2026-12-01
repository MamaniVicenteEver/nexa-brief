"""Catalog-backed components and scene plan examples."""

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

from .config import COMMON, EXCLUDED_TYPES, contract, kit

PLAN_EXAMPLE = {
    "lugares": {"Washington": [-77.04, 38.9], "Kiev": [30.52, 50.45]},
    "regiones": {"UE27": ["AT", "BE", "BG"]},
    "cierre": {"tipo": 1},
    "segmentos": [{
        "id": "s01",
        "camara": [{"t": 0, "center": [-32, 14], "span": 125, "pitch": 0}],
        "piezas": [
            {"tipo": "highlight", "region": "US", "style": "blue", "t": 0.4},
            {"tipo": "topic", "text": "3 NOV · ELECCIONES", "slot": 0, "dot": "white", "t": "@democratas"},
            {"tipo": "counter", "value": 252, "label": "ESCAÑOS", "color": "blue", "t": "@252", "x": 0.27, "y": 0.64},
            {"tipo": "portrait", "src": "id-de-imagen", "name": "Nombre", "role": "Cargo", "at": "Washington", "t": "@presidente"}]}],
}

COMMON_FIELDS = {
    "t": "entry time: seconds or voice anchor (required)", "out": "exit time: seconds or anchor; defaults to the start of the next segment",
    "dur": "entry duration (s)", "exit": "exit duration (s)", "x/y": "fixed position as a fraction of the frame",
    "at": "place declared in `lugares` (v1) or `places` (v2), or [longitude, latitude]; replaces x,y", "dx/dy": "offset in design pixels",
    "scale/scalePortrait/scaleLandscape": "size multipliers", "color": "theme name (blue, red, yellow, green, orange, white) or hex",
    "font/weight/upper/tracking": "typography; inherits the theme by default",
}

def _components() -> list[dict]:
    return json.loads((kit() / contract()["catalogo"]).read_text(encoding="utf-8"))["components"]


def _by_type() -> dict[str, dict]:
    """tipo de pieza -> {target, resumen, params (union de las variantes), ejemplo}."""
    out: dict[str, dict] = {}
    for comp in _components():
        component_type = comp["params"].get("type", {}).get("default")
        if not component_type or component_type in EXCLUDED_TYPES:
            continue
        row = out.setdefault(component_type, {"target": comp["target"], "resumen": comp["summary"], "uso": comp.get("uso", ""),
                                    "params": {}, "ejemplo": comp.get("demo")})
        for key, spec in comp["params"].items():
            row["params"].setdefault(key, spec)
    return out


def catalog_view() -> list[dict]:
    """Lo que ve el asistente de cada pieza: para que sirve, campos propios y un ejemplo (sale del catalogo del motor)."""
    view = []
    for component_type, row in _by_type().items():
        fields = {}
        for key, spec in row["params"].items():
            if key in COMMON:
                continue
            default = spec.get("default")
            fields[key] = f"{spec.get('type')}" + (f" = {json.dumps(default, ensure_ascii=False)}" if default is not None else "") + \
                          f" · {spec.get('description', '')}"[:110]
        view.append({"tipo": component_type, "para_que": row["resumen"], "campos": fields,
                     "ejemplo": {k: v for k, v in (row["ejemplo"] or {}).items() if k != "type"} | {"tipo": component_type}})
    return view

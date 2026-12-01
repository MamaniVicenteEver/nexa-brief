"""Research and media limits."""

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

from .config import contract

def research_limits() -> dict:
    return contract()["limites"]["investigacion"]


def media_limits() -> dict:
    limits = contract()["limites"]["medios"]
    return {**limits, "imagenes_por_llamada": 12}

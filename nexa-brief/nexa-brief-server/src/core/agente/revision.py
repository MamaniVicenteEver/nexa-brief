"""Compatibilidad para los imports históricos del módulo de revisión."""
from __future__ import annotations

import sys

from src.core.agente import review as _implementation

sys.modules[__name__] = _implementation

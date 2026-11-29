"""Compatibilidad para los imports históricos del módulo de publicación."""
from __future__ import annotations

import sys

from src.core.agente import publication as _implementation

sys.modules[__name__] = _implementation

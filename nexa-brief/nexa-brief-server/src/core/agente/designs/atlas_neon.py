"""Compatibility alias for the packaged Atlas Neón adapter."""
from importlib import import_module
import sys
sys.modules[__name__] = import_module("src.designs.nodeatlas.atlas-neon.adapter")

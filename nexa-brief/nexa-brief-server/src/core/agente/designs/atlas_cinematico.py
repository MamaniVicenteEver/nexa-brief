"""Compatibility import for callers of the former Atlas Cinemático adapter."""

from importlib import import_module
import sys

sys.modules[__name__] = import_module("src.designs.nodeatlas.atlas-cinematic.adapter")

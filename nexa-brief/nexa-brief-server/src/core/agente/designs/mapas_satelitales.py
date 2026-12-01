"""Compatibility import for the packaged satellite maps design."""

from importlib import import_module
import sys

sys.modules[__name__] = import_module("src.designs.nodeatlas.satellite-maps.adapter")

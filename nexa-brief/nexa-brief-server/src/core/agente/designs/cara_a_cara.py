"""Compatibility import for the packaged Cara a Cara design."""

from importlib import import_module
import sys

sys.modules[__name__] = import_module("src.designs.nodeactualidad.cara-a-cara.adapter")

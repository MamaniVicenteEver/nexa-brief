"""Compatibility import for the packaged Atlas news design."""

from importlib import import_module
import sys

sys.modules[__name__] = import_module("src.designs.nodeatlas.atlas-news.adapter")

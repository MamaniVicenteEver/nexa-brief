"""Optional scene adapter from a registered design package."""

from importlib import import_module

from src.config.settings import BASE_DIR
from src.core.agent.registry import packages


def for_design(design_id):
    package = packages(BASE_DIR / "src/templates").get(design_id)
    if package and package.manifest.get("localization_adapter") is True:
        return import_module(f"{package.load_adapter().__name__}.localization")
    return None

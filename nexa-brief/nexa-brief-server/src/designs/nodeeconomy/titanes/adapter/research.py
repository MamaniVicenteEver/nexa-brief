"""Use shared evidence checks with TITANES documentary media limits."""

from src.core.agente.designs.rough import _targets, validate_research

from .config import design_flow


def research_limits():
    return design_flow().research_limits


def media_limits():
    return design_flow().media_limits


def minimum_images(record):
    return max(media_limits()["imagenes_min"], _targets(record)["photos"][0])


def media_complete(record, images, clips):
    return images >= minimum_images(record)

"""Research and media limits from the packaged flow."""

from .config import design_flow


def research_limits() -> dict:
    return dict(design_flow().research_limits)


def media_limits() -> dict:
    return dict(design_flow().media_limits)

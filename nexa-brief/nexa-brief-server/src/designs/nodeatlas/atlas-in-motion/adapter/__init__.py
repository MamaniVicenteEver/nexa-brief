"""Atlas in Motion entry point for the existing production service."""

from .config import (
    BACKGROUND_MEDIA, DESIGN, NAME, PUBLISHES_BY_STAGE, REVIEW_FORMATS, STRICT_REVIEW,
    THUMBNAIL_FAMILY, characters, design_flow, durations, media_limits, plan_request,
    research_limits,
)
from .instructions import brief
from .publication import brief_publicacion, brief_publication, deliver_publication, entregar_publicacion
from .research import validate_research
from .runtime import _service, create, prepare_review, styles
from .scenes import deliver_scene, progress, scene_context
from .script import audio, deliver_script

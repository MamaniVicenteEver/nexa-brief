"""Satellite maps adapter entry point."""

from .catalog import (
    capabilities,
    _entry_id,
    _entry_name,
    _entry_data,
    _supported,
    _params,
    _entry_view,
    _catalog,
    _entry_for,
    _value_matches,
    _validate_params,
)
from .config import (
    NAME,
    DESIGN,
    PUBLISHES_BY_STAGE,
    STRICT_REVIEW,
    BACKGROUND_MEDIA,
    THUMBNAIL_FAMILY,
    REVIEW_FORMATS,
    _ID,
    _SUPPORTED_PREFIXES,
    _SUPPORTED_EXACT,
    _PLAN_KEYS,
    _SEGMENT_KEYS,
    _CAMERA_KEYS,
    _LAYER_KEYS,
    _script,
    _read,
    _duration,
    characters,
    design_flow,
    durations,
    plan_request,
    media_limits,
    media_complete,
    kit,
)
from .instructions import _docs, _base, _narrative, _script_targets, _narrative_limits, brief
from .publication import deliver_publication
from .research import research_limits, validate_research
from .runtime import _native, _showcase, styles, create
from .scenes import (
    _transcript_rows,
    scene_context,
    _license_allowed,
    _accepted_media_catalog,
    _accepted_image,
    _plan_object,
    _component_params,
    _satellite_layers,
    _window_number,
    _media_windows,
    assemble,
    deliver_scene,
    progress,
)
from .script import deliver_script, audio
from .timing import (
    _normal_word,
    _timed_transcript_rows,
    _word_text,
    _transcript_rows_for_segment,
    _words_for_segment,
    _resolve_anchor,
    _anchor_phrase,
    _phrase_hits,
    _validate_global_anchor,
)

from src.core.agente import flow
from src.core.agente.flow import StageError, root_of

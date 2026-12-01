"""Atlas news adapter; public names retained for existing jobs."""

from .config import (NAME, DESIGN, PUBLISHES_BY_STAGE, BACKGROUND_MEDIA, STRICT_REVIEW, REVIEW_FORMATS,
    COMMON, EXCLUDED_TYPES, _ID, _PLACE_KEYS, _TOLERANCE_BEFORE, _TOLERANCE_AFTER, _MAX_ERRORS,
    PACKAGE_DIR, design_flow, _entry, _contract_path, contract, kit, _module, _check_module, _scene_lib,
    _kit_dir, characters, styles, durations, plan_request, create)
from .research import research_limits, media_limits
from .runtime import prepare_review
from .catalog import PLAN_EXAMPLE, COMMON_FIELDS, _components, _by_type, catalog_view
from .instructions import _docs, _base, brief
from .script import _run_check, _PUBLIC, _public, deliver_script, _restore, audio, _back_to_script
from .timing import (_lyric_words, _voice_end, _segment_ranges, _segment_word_groups,
    _segment_start_times, _video_category, _is_number, _kind_ok)
from .scenes import scene_context, _SceneBuilder, assemble, deliver_scene, progress
from .publication import _read_json, brief_publication, deliver_publication

_inicios_por_segmento = _segment_start_times
_categoria_del_video = _video_category
_leer_json = _read_json
brief_publicacion = brief_publication
_Plan = _SceneBuilder

"""Cara a Cara adapter entry point."""

from .config import NAME, design_flow, characters, durations, plan_request, create, recover_creation
from .research import research_limits, media_limits
from .instructions import _fragment, _words_range, _kit_dir, _identity, brief
from .publication import apply_publication
from .script import _apply_script, deliver_script, audio
from .scenes import (scene_context, _Strict, _Subject, _Shot, _Support, _Scenes,
                     _Sujeto, _Plano, _Apoyo, _Escenas, _shape, _scene_files, deliver_scene, progress)

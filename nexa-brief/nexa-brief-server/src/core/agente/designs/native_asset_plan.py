"""Validate and plan native scene assets without I/O or profile mutation.

The caller MUST authorize each supplied asset ID for its job before resolving it.
This module intentionally does not create a production or advertise support.
"""
from __future__ import annotations
import copy
import math
import re
from pathlib import Path

from .native_scene_preflight import validate

_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$')
_ALIAS = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
# External payloads may contain text and component IDs, never addressable URLs or paths.
_UNSAFE = re.compile(r'(?:https?:|file:|data:|[<>/\\\x00-\x1f\x7f])', re.I)
_UNSAFE_TEXT = re.compile(r'[<>\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
_ALLOWED_EXT = frozenset({'.png', '.jpg', '.jpeg', '.webp'})


class InvalidPlan(ValueError):
    pass


def _safe_strings(value, allow_plain_text=False, text_field=False):
    if isinstance(value, str):
        pattern = _UNSAFE_TEXT if allow_plain_text and text_field else _UNSAFE
        if len(value) > 10000 or pattern.search(value):
            raise InvalidPlan('Scene contains a URL or path')
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or _UNSAFE.search(key) or key.lower() in {'src', 'url', 'href', 'file'}:
                raise InvalidPlan('Scene contains an unsafe key')
            _safe_strings(item, allow_plain_text, key in {'text', 'word', 'label', 't'})
    elif isinstance(value, float) and not math.isfinite(value):
        raise InvalidPlan('Scene contains a non-finite number')
    elif isinstance(value, list):
        if len(value) > 10000:
            raise InvalidPlan('Scene contains too many items')
        for item in value: _safe_strings(item, allow_plain_text)


def plan(templates: Path, design: str, scene: dict, authorize, *, allow_plain_text=False, video_assets=()):
    """Return (scene, copies); authorize(id) returns an authorized file Path.

    Native Sovereign `assets` values are asset IDs. They are replaced by
    generated paths relative to scene.json. Stencil is intentionally silent.
    No arbitrary file names or paths are accepted from the client.
    """
    if design not in {'sovereign-reel', 'promo-silhouette'} or not isinstance(scene, dict):
        raise InvalidPlan('Unsupported scene')
    scene = copy.deepcopy(scene)
    _safe_strings(scene, allow_plain_text)
    if design == 'promo-silhouette':
        if 'audio' not in scene or scene['audio'] is not None:
            raise InvalidPlan('Stencil requires explicit silent audio')
        result = validate(templates, design, scene)
        if not result['valid']: raise InvalidPlan('Invalid scene')
        return scene, []
    if 'audio' in scene:
        raise InvalidPlan('Sovereign audio integration is not implemented')
    assets = scene.get('assets', {})
    if not isinstance(assets, dict) or len(assets) > 200:
        raise InvalidPlan('Invalid asset map')
    video_assets = set(video_assets)
    if not video_assets.issubset(assets):
        raise InvalidPlan('Invalid video asset map')
    copies = []
    for alias, asset_id in assets.items():
        if not isinstance(alias, str) or not _ALIAS.fullmatch(alias) or not isinstance(asset_id, str) or not _ID.fullmatch(asset_id):
            raise InvalidPlan('Invalid asset ID')
        source = authorize(asset_id)
        if not isinstance(source, Path) or source.is_symlink() or not source.is_file():
            raise InvalidPlan('Asset unavailable or unauthorized')
        ext = source.suffix.lower()
        if (alias in video_assets and ext != '.mp4') or (alias not in video_assets and ext not in _ALLOWED_EXT):
            raise InvalidPlan('Unsupported asset type')
        destination = f'media/{alias}{ext}'
        scene['assets'][alias] = destination
        copies.append((source, destination))
    # Check every asset reference, including nested layer and texture data.
    known=set(assets)
    def check_refs(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if key in {'asset','image'} and item is not None and (not isinstance(item,str) or item not in known):
                    raise InvalidPlan('Scene refers to an unavailable asset')
                check_refs(item)
        elif isinstance(value,list):
            for item in value: check_refs(item)
    check_refs({k:v for k,v in scene.items() if k != 'assets'})
    result = validate(templates, design, scene)
    if not result['valid']: raise InvalidPlan('Invalid scene')
    return scene, copies

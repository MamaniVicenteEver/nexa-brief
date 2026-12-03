"""Bounded NodeMotion context for each step of an assistant preparation."""

import json
import math
import re
import unicodedata

from src.config.settings import settings
from src.config.template_manifest import get_template_inputs
from src.core.agent.registry import packages

CATEGORY = "node_motion"
LIMIT = 8


def package_for(design: str):
    return packages(settings.templates_dir, content_kind="nodemotion").get(design)


def _timed_word(word) -> bool:
    if not isinstance(word, dict) or not isinstance(word.get("word"), str) or not word["word"].strip():
        return False
    start, end = word.get("start"), word.get("end")
    return (type(start) in {int, float} and type(end) in {int, float}
            and 0 <= start < end and math.isfinite(end))


def _is_candidate(track) -> bool:
    from src.core.image_posts.image_licensing import accepted_license

    return (track.source != "template" and not track.bundled_key and track.has_lyrics_cache
            and "descartad" not in track.license_note.casefold()
            and accepted_license(track.license_note.split(" — ", 1)[0]))


def _has_words(timing) -> bool:
    if not isinstance(timing, dict):
        return False
    metadata = timing.get("metadata")
    segments = timing.get("segments")
    if (not isinstance(metadata, dict) or not metadata.get("model")
            or "promo" in str(metadata.get("kind", "")).casefold() or not isinstance(segments, list)):
        return False
    return any(
        _timed_word(word)
        for segment in segments if isinstance(segment, dict) and isinstance(segment.get("words"), list)
        for word in segment["words"]
    )


def eligible_song(asset_id: str):
    from src.core.library import asset_library
    from src.core.library.resource_metadata import belongs_to

    try:
        track = asset_library.get_music_entry(asset_id)
        if (_is_candidate(track) and belongs_to(track, CATEGORY)
                and _has_words(asset_library.get_lyrics_cache(asset_id))
                and asset_library.resolve_music_path(asset_id).is_file()):
            return track
    except (OSError, ValueError, KeyError, asset_library.AssetNotFoundError):
        pass
    return None


def _track_view(track) -> dict:
    return {
        "asset_id": track.asset_id,
        "title": (track.track_name or track.display_name)[:100],
        "artist": track.artist[:80],
        "language": track.language[:12],
        "duration_seconds": track.duration_seconds or None,
        "license": track.license_note[:320],
    }


def songs(query: str) -> list[dict]:
    from src.core.data import documents
    from src.core.library import asset_library
    from src.core.library.resource_metadata import belongs_to

    tracks = asset_library.search_assets("music", q=query, category=CATEGORY)
    cache = documents("lyrics").all_documents()
    result = []
    for track in sorted(tracks, key=lambda track: ((track.track_name or track.display_name).casefold(), track.asset_id)):
        if not (_is_candidate(track) and belongs_to(track, CATEGORY) and _has_words(cache.get(track.asset_id))):
            continue
        try:
            if not asset_library.resolve_music_path(track.asset_id).is_file():
                continue
        except (OSError, ValueError, KeyError, asset_library.AssetNotFoundError):
            continue
        result.append(_track_view(track))
        if len(result) == LIMIT:
            break
    return result


def visual_candidates(kind: str, query: str) -> list[dict]:
    from src.core.library import asset_library

    if not query.strip():
        return []
    assets = asset_library.search_assets(kind, q=query, category=CATEGORY)
    result = []
    for asset in assets:
        if not eligible_visual(kind, asset.asset_id):
            continue
        result.append({
            "asset_id": asset.asset_id,
            "kind": kind,
            "label": asset.display_name[:100],
            "orientation": getattr(asset, "orientation", None),
            "duration_seconds": getattr(asset, "duration_seconds", None),
            "license": asset.license_note[:220],
        })
        if len(result) == LIMIT:
            break
    return result


def eligible_visual(kind: str, asset_id: str) -> bool:
    from src.core.image_posts.image_licensing import accepted_license
    from src.core.library import asset_library
    from src.core.library.resource_metadata import belongs_to

    try:
        asset = asset_library.get_entry(kind, asset_id)
        license_note = asset.license_note.split(" — ", 1)[0]
        rights = accepted_license(license_note) or (
            asset.provider in {"pexels", "pixabay", "unsplash"}
            and asset.provider in license_note.casefold() and "license" in license_note.casefold()
        )
        return bool(
            belongs_to(asset, CATEGORY) and asset.source != "template" and not asset.bundled_key
            and "descartad" not in asset.license_note.casefold() and rights
            and asset_library.resolve_asset_path(kind, asset_id).is_file()
        )
    except (OSError, ValueError, KeyError, asset_library.AssetNotFoundError):
        return False


def _fold(value: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(char))


def promo_visual_candidates(kind: str, query: str) -> list[dict]:
    from src.config.profile_layout import layout_for_settings
    from src.core.explainer.agent_context import _safe
    from src.core.library import asset_library
    from src.core.nodemotion.promo.reports import _json

    terms = _fold(query).split()
    if not terms:
        return []
    folder = "images" if kind == "image" else "videos"
    root = layout_for_settings(settings).resources_dir
    result = []
    for sidecar in sorted((root / folder).glob("*/resource.json")):
        asset_id = sidecar.parent.name
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", asset_id):
            continue
        entry = _json(root, folder, asset_id, "resource.json")
        if (not isinstance(entry, dict) or entry.get("type") != kind or entry.get("id") != asset_id
                or entry.get("approved") is False or entry.get("orientation") != "landscape"
                or entry.get("source") in {"template", "demo"}
                or not all(entry.get(field) for field in ("name", "author", "license", "license_url", "source_url", "file"))):
            continue
        description = _fold(" ".join(str(entry.get(field) or "") for field in ("name", "description", "tags", "query")))
        if not all(term in description for term in terms):
            continue
        try:
            native_file = _safe(root, folder, asset_id, entry["file"])
            if not native_file.is_file() or native_file.resolve() != asset_library.resolve_asset_path(kind, asset_id).resolve():
                continue
            if kind == "video" and (not entry.get("ready_file")
                    or not _safe(root, folder, asset_id, entry["ready_file"]).is_file()):
                continue
        except (OSError, ValueError, TypeError, asset_library.AssetNotFoundError):
            continue
        result.append({
            "asset_id": asset_id, "kind": kind, "label": str(entry["name"])[:100],
            "orientation": entry["orientation"], "duration_seconds": entry.get("duration_seconds"),
            "license": str(entry["license"])[:220],
        })
        if len(result) == LIMIT:
            break
    return result


def _promo_contract(design: str) -> dict:
    from src.core.nodemotion.promo.prompts import SKILL

    return json.loads((SKILL / "templates" / f"{design}.json").read_text(encoding="utf-8"))


def _promo_schema(name: str) -> dict:
    from src.core.nodemotion.promo.prompts import SKILL

    return json.loads((SKILL / "schemas" / f"{name}.json").read_text(encoding="utf-8"))


def context(design: str, stage: str, query: str = "") -> dict | None:
    package = package_for(design)
    if package is None:
        return None
    workflow = package.manifest["workflow"]
    allowed = {"audio", "media", "publication"} if workflow == "lyrics" else {
        "brief", "research", "script", "media", "publication",
    }
    if stage not in allowed or (query and stage not in {"audio", "media"}):
        return None
    result = {"workflow": workflow, "stage": stage}
    if workflow == "promo":
        from src.core.nodemotion.promo.prompts import compose, reference

        version = reference()["version"]
        prompt_stages = {
            "brief": ("contexto",),
            "research": ("investigar",),
            "script": ("escribir", "ritmo"),
            "media": ("medios",),
            "publication": ("publicar", "miniaturas"),
        }
        result["prompt_version"] = version
        result["instructions"] = [
            compose(prompt_stage, version=version, include_base=stage == "brief")
            for prompt_stage in prompt_stages[stage]
        ]
    if stage == "audio":
        return {**result, "tracks": songs(query), "next_tool": "v2_create_video"}
    if stage == "media":
        if workflow == "promo":
            contract = _promo_contract(design)
            kinds = {item["id"]: item["type"] for item in contract["default_media"]}
            uses = [{"scene": number, "slot": slot, "kind": kinds[slot]}
                    for number, scene in enumerate(contract["default_scenes"], 1) for slot in scene.get("media", [])]
            used = {use["slot"] for use in uses}
            slots = [item for item in contract["default_media"] if item["id"] in used]
            return {**result, "slots": slots, "scene_slot_uses": uses, "schema": _promo_schema("media-plan"),
                    "images": promo_visual_candidates("image", query) if slots else [],
                    "videos": promo_visual_candidates("video", query) if slots else [],
                    "selection": "Submit one item per scene_slot_uses entry with query and required_terms. "
                                 "Reuse the same asset_id on every use of a shared slot when suitable."}
        slots = [{"slot": "background", "kind": "image|video", "min": 1, "max": 1,
                  "label": "Fondo propio", "hint": "Elige una imagen o un video nocturno con derechos documentados."}]
        return {**result, "slots": slots, "images": visual_candidates("image", query),
                "videos": visual_candidates("video", query),
                "selection": "Choose a suitable NodeMotion asset or register a licensed background."}
    if stage == "script":
        contract = _promo_contract(design)
        return {**result, "components": contract["default_scenes"], "schema": _promo_schema("script"),
                "rhythm": contract["rhythm"], "script": contract["script"]}
    if stage == "brief":
        return {**result, "inputs": (get_template_inputs(design) or {}).get("texts", []),
                "schema": _promo_schema("brief"), "design_schema": _promo_schema(f"build-{design.removeprefix('promo-')}"),
                "handoff": "Use promo_plan in v2_create_video after authoring all five stages."}
    if stage == "research":
        return {**result, "schema": _promo_schema("research"),
                "guidance": "Use at least two independent public sources. Cite facts and label campaign language as creative."}
    from src.core.draft_details import PLATFORMS

    result.update(outputs=list(PLATFORMS), thumbnails=["A", "B"], human_approval=package.manifest["human_approval"])
    if workflow == "promo":
        from src.core.nodemotion.promo.models import PromoPublication

        result["schema"] = PromoPublication.model_json_schema()
        result["thumbnail_design"] = _promo_contract(design)["thumbnail"]
    return result

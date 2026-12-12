"""Rough's live YouTube covers and their independent, per-edition selection."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlencode

from src.config.content_paths import preview_directory
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.agent.registry import definition_file
from src.core.explainer import native_covers
from src.core.explainer.catalog import KIT_DIR
from src.core.explainer.editions.io import safe, write
from src.core.explainer.publishing.opening import CHOSEN_TO_OPTION

FONTS = KIT_DIR / "vendor/fonts"


def definitions():
    common = json.loads((KIT_DIR / "designs/common/thumbnails.json").read_text())
    rough = json.loads((KIT_DIR / "designs/rough/components/thumbnails.json").read_text())
    definition = definition_file(settings.templates_dir, "rough")
    choices = json.loads(definition.read_text())["youtube_thumbnails"]
    palette = json.loads((KIT_DIR / "designs/rough/design.json").read_text())["defaults"]["palette"]
    return common, rough, choices, palette


def specs(video, intros):
    """Adapt the existing editorial proposals to covers. The intros remain separate."""
    if not intros:
        return {}
    common, rough, choices, palette = definitions()
    result = {}
    for option, intro in intros.items():
        if option not in common:
            continue
        params = intro["params"]
        if not str(params.get("text") or "").strip():
            continue
        choice = choices.get(option, {})
        layout = common[option]
        if choice.get("component") == rough.get(option, {}).get("id"):
            layout = {**layout, **rough[option]}
        colors = {**palette, **layout.get("colors", {})}
        if params.get("palette") == "alert":
            colors.update(bg="#080808", ink="#ffd400", accent="#ffffff", accentInk="#080808")
        result[option] = {
            "component": layout["id"],
            "layout": {**layout, "colors": colors},
            "params": {**params, "accent": params.get("accent") or params.get("highlight", ""),
                       "image": Path(params["src"]).name if params.get("src") else None,
                       "imageAfter": Path(params["srcAfter"]).name if params.get("srcAfter") else None},
            "intro_ref": (choice.get("intro_ref") if video.design == "rough" else intro["component"]),
            "intro_params": params,
        }
    return result


def storage(video):
    layout = layout_for_settings(settings)
    if layout.schema_version < 2:
        return safe(video.edition_path or preview_directory(video.path), "youtube-covers")
    return safe(layout.data_dir, "explainer", "youtube-covers", video.video_id,
                video.locale, video.revision or "original")


def chosen(video, available, package):
    target = safe(storage(video), "choice.json")
    if target.is_file():
        selection = json.loads(target.read_text()).get("option")
        if selection in available:
            return selection
    if "C" in available:
        return "C"
    if package is not None:
        saved = CHOSEN_TO_OPTION[package.thumbnail.chosen]
        if saved in available:
            return saved
    return next(iter(available), None)


def choose(video, option):
    write(safe(storage(video), "choice.json"), {"option": option})


def _photo_path(video, name):
    return safe(video.path, "assets", "media", name)


def fingerprint(video, spec):
    # The reference is navigation metadata. Only visual inputs invalidate a cover.
    visual = (spec["layout"], spec["params"])
    digest = hashlib.sha256(json.dumps(visual, sort_keys=True).encode())
    for path in (Path(native_covers.__file__), FONTS / "Inter-900.ttf",
                 FONTS / "Anton-Regular.ttf", FONTS / "Nexa-CJK-SC-700.woff2"):
        if path.is_file():
            stat = path.stat()
            digest.update(f"{stat.st_mtime_ns}:{stat.st_size}".encode())
    for key in ("image", "imageAfter"):
        name = spec["params"].get(key)
        if name:
            stat = _photo_path(video, name).stat()
            digest.update(f"{stat.st_mtime_ns}:{stat.st_size}".encode())
    return digest.hexdigest()[:24]


def url(video, option, version, *, exported=False):
    query = {"locale": video.locale, "v": version}
    if video.revision:
        query["revision"] = video.revision
    suffix = "/jpg" if exported else ""
    return (f"/api/v1/explainer/videos/{quote(video.video_id, safe='')}/youtube-covers/{option}{suffix}?"
            + urlencode(query))


def exported_path(video, option, version):
    return safe(storage(video), f"thumbnail-{option}-{version}.jpg")


def jpeg(video, spec):
    for key in ("image", "imageAfter"):
        if name := spec["params"].get(key):
            _photo_path(video, name)
    return native_covers.youtube_cover_jpeg(video.path, FONTS, spec)


def _save_jpeg(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(prefix=".cover-", dir=path.parent, delete=False) as temp:
        pending = Path(temp.name)
        try:
            temp.write(data)
            temp.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def export(video, variants, selected, destination):
    """Save the current alternatives and take an immutable copy for this recording."""
    selected_path = None
    for option, spec in variants.items():
        version = fingerprint(video, spec)
        path = exported_path(video, option, version)
        data = path.read_bytes() if path.is_file() else jpeg(video, spec)
        if not path.is_file():
            _save_jpeg(path, data)
        if option == selected:
            selected_path = destination / "thumbnail.jpg"
            _save_jpeg(selected_path, data)
            _save_jpeg(destination / "thumbnail-16x9.jpg", data)
    return selected_path


def validate(video, variants, required):
    missing = set(required) - set(variants)
    if missing:
        raise ValueError(f"Faltan miniaturas {', '.join(sorted(missing))}")
    for option in required:
        jpeg(video, variants[option])


def showcase_covers():
    common, rough, choices, palette = definitions()
    demo = settings.templates_dir / "nodetech" / "lo-que-le-contas-a-la-ia-no-es-privado-tus-chats"
    examples = {
        "A": {"text": "LO BORRASTE\nPERO ALGUIEN\nLO GUARDÓ", "accent": "LO GUARDÓ"},
        "B": {"text": "NO ERA PRIVADO", "image": "preocupada.jpg"},
        "C": {"text": "TUS CHATS ANTE UN JUEZ", "accent": "JUEZ", "image": "chat-juicio.png",
              "bullet": "20 MILLONES", "focus": [0.72, 0.55, 0.15]},
    }
    result = {}
    for option, overrides in rough.items():
        variant = {**common[option], **overrides}
        result[variant["id"]] = {
            "layout": {**variant, "colors": {**palette, **variant.get("colors", {})}},
            "params": examples[option],
            "intro_ref": choices.get(option, {}).get("intro_ref"),
        }
    return demo, result

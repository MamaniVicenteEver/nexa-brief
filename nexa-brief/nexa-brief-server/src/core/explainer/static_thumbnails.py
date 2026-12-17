"""Rough's live YouTube covers and their independent, per-edition selection."""
from __future__ import annotations

import hashlib
import json
import os
from threading import BoundedSemaphore
from pathlib import Path
from functools import lru_cache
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
_RENDER_SLOTS = BoundedSemaphore(2)


@lru_cache(maxsize=4)
def _rough_definition(templates):
    return definition_file(templates, "rough")


@lru_cache(maxsize=4)
def _read_definitions(paths, versions):
    common, rough, design, rough_design = (json.loads(path.read_text()) for path in paths)
    return common, rough, design["youtube_thumbnails"], rough_design["defaults"]["palette"]


def definitions(templates: Path | None = None):
    templates = templates or settings.templates_dir
    kit = KIT_DIR if templates == settings.templates_dir else templates / "_tools/explainer-kit"
    paths = (kit / "designs/common/thumbnails.json",
             kit / "designs/rough/components/thumbnails.json",
             _rough_definition(templates),
             kit / "designs/rough/design.json")
    versions = tuple((path.stat().st_mtime_ns, path.stat().st_size) for path in paths)
    return _read_definitions(paths, versions)


def default_layout(option, common, rough, choices, palette):
    layout = common[option]
    overrides = rough.get(option)
    if overrides and choices.get(option, {}).get("component") == overrides.get("id"):
        layout = {**layout, **overrides}
    return {**layout, "colors": {**palette, **layout.get("colors", {})}}


@lru_cache(maxsize=128)
def _design_definition_path(templates, design):
    return definition_file(templates, design)


@lru_cache(maxsize=128)
def _load_design_overrides(path, version):
    if version is None:
        return {}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    value = manifest.get("youtube_thumbnails", {})
    return value if isinstance(value, dict) else {}


def design_overrides(design):
    """Read optional per-design cover configuration from the design registry."""
    try:
        path = _design_definition_path(settings.templates_dir, design)
        stat = path.stat()
        return _load_design_overrides(path, (stat.st_mtime_ns, stat.st_size))
    except FileNotFoundError:
        return {}


def atlas_profile(design, categories):
    overrides = design_overrides(design)
    if any(path.split("/", 1)[0] == overrides.get("category") for path in categories):
        return overrides.get("profile")
    return None


@lru_cache(maxsize=128)
def _geo_document(path, version):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _geo_point(value):
    if (isinstance(value, (list, tuple)) and len(value) == 2
            and all(isinstance(x, (int, float)) for x in value)
            and -180 <= value[0] <= 180 and -90 <= value[1] <= 90):
        return list(value)
    return None


def atlas_geo(folder):
    def read(name):
        path = folder / "assets" / name
        try:
            stat = path.stat()
        except OSError:
            return {}
        value = _geo_document(path, (stat.st_mtime_ns, stat.st_size))
        return value if isinstance(value, dict) else {}

    scene = read("scene.json")
    places = scene.get("places") or {}

    def point(value):
        return _geo_point(places.get(value) if isinstance(value, str) and isinstance(places, dict) else value)

    overview = {}
    for camera in scene.get("camera") or ():
        if not isinstance(camera, dict):
            continue
        center = point(camera.get("center") or camera.get("c") or camera.get("focus"))
        if center is not None:
            span = camera.get("span")
            span = max(8, min(150, span)) if isinstance(span, (float, int)) else 24
            view = {"center": center, "span": span}
            if span <= 100:
                return view
            overview = overview or view
    if overview:
        return overview
    for beat in read("storyboard.json").get("beats") or ():
        params = (beat.get("params") or {}) if isinstance(beat, dict) else {}
        if not isinstance(params, dict):
            continue
        center = point(params.get("pin") or params.get("center"))
        country = params.get("country")
        if center is not None or isinstance(country, str):
            return {"center": center, "country": country if isinstance(country, str) else None}
    return {}


def engine_map_path(video):
    layout = layout_for_settings(settings)
    return safe(layout.data_dir, "explainer", "nodeatlas-maps", video.video_id, "engine-v1.jpg")


def _atlas_layout(option, own, profile, common):
    return {
        **common[option], **profile, "id": own["component"], "label": own["label"],
        "renderer": "nodeatlas", "option": option,
    }


def specs(video, intros):
    """Adapt the existing editorial proposals to covers. The intros remain separate."""
    if not intros:
        return {}
    common, rough, choices, palette = definitions()
    overrides = design_overrides(video.design)
    profile = atlas_profile(video.design, video.category_paths)
    cover_style = profile.get("cover_style") if profile else None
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
        own = overrides.get(option, {}) if not overrides.get("profile") or profile else {}
        if profile:
            layout = _atlas_layout(option, own, profile, common)
        elif video.design != "rough" and isinstance(own, dict):
            custom = own.get("layout", {})
            if isinstance(custom, dict):
                layout = {**layout, **custom}
            if isinstance(own.get("component"), str):
                layout = {**layout, "id": own["component"]}
            if layout.get("renderer") not in (None, "atlas-map"):
                raise ValueError("Motor de miniatura desconocido")
        colors = {**palette, **layout.get("colors", {})}
        if not profile and params.get("palette") == "alert":
            colors.update(bg="#080808", ink="#ffd400", accent="#ffffff", accentInk="#080808")
        result[option] = {
            "component": layout["id"],
            "layout": {**layout, "colors": colors},
            "params": {**params, "accent": params.get("accent") or params.get("highlight", ""),
                       "image": Path(params["src"]).name if params.get("src") else None,
                       "imageAfter": Path(params["srcAfter"]).name if params.get("srcAfter") else None},
            "intro_ref": (choice.get("intro_ref") if video.design == "rough" else
                          own.get("intro_ref", intro["component"]) if isinstance(own, dict) else intro["component"]),
            "intro_params": params,
        }
        if cover_style and cover_style != "tactical" and option in {"B", "C"}:
            cover_params = result[option]["params"]
            if not cover_params["image"]:
                fallback = overrides.get("episode_images", {}).get(video.video_id)
                if fallback and _photo_path(video, fallback).is_file():
                    cover_params["image"] = fallback
        if profile and (cover_style or option == "C" or option == "B" and not params.get("src")):
            map_path = engine_map_path(video)
            if cover_style and cover_style != "tactical" and option == "C":
                impact = map_path.with_name("impact-v1.jpg")
                if impact.is_file():
                    map_path = impact
            if map_path.is_file():
                result[option]["engine_map"] = map_path
        if profile and profile.get("font_asset"):
            result[option]["title_font"] = safe(settings.templates_dir, *Path(profile["font_asset"]).parts)
        if profile and profile["motif"] == "scan":
            scene_path = video.path / "assets/scene.json"
            try:
                stamp = scene_path.stat()
            except OSError:
                pass
            else:
                scene = _geo_document(scene_path, (stamp.st_mtime_ns, stamp.st_size))
                if isinstance(scene, dict):
                    result[option]["params"]["atlas_style"] = scene.get("estilo")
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
    if package is not None and getattr(package, "recipe_thumbnails", None) is not None:
        return package.recipe_thumbnails.chosen
    preferred = design_overrides(video.design).get("default")
    if preferred in available:
        return preferred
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
    if proposal := spec.get("recipe"):
        from src.core.thumbnails.proposals import media_path

        digest = hashlib.sha256(proposal.model_dump_json().encode())
        for filename in proposal.inputs.images.values():
            stat = media_path(video.path, filename).stat()
            digest.update(f"{stat.st_size}:{stat.st_mtime_ns}".encode())
        return digest.hexdigest()[:24]
    # The reference is navigation metadata. Only visual inputs invalidate a cover.
    visual = (spec["layout"], spec["params"])
    digest = hashlib.sha256(json.dumps(visual, sort_keys=True).encode())
    for path in (Path(native_covers.__file__), FONTS / "Inter-900.ttf",
                 FONTS / "Anton-Regular.ttf", FONTS / "Nexa-CJK-SC-700.woff2",
                 FONTS / spec["layout"].get("font", "Inter-900.ttf")):
        if path.is_file():
            stat = path.stat()
            digest.update(f"{stat.st_mtime_ns}:{stat.st_size}".encode())
    if spec["layout"].get("renderer") == "atlas-map":
        path = FONTS.parent / "geo/countries-110m.js"
        stat = path.stat()
        digest.update(f"{stat.st_mtime_ns}:{stat.st_size}".encode())
    for source in (spec.get("engine_map"), spec.get("title_font")):
        if source is not None:
            stat = source.stat()
            digest.update(f"{stat.st_mtime_ns}:{stat.st_size}".encode())
    if style := spec["layout"].get("cover_style"):
        # Scene data is also used when a prepared map is not yet available.
        paths = [video.path / "assets/scene.json", video.path / "assets/storyboard.json",
                 FONTS / "Oswald-700.ttf"]
        if style != "tactical":
            paths.append(Path(native_covers.__file__).with_name("atlas_editorial_covers.py"))
            if spec["params"].get("atlas_style") == "dynamic":
                paths.append(FONTS / "Archivo-900.ttf")
        for source in paths:
            if source.is_file():
                stat = source.stat()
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


def recording_snapshot(video, variants=None):
    from src.core.explainer import thumbnails

    if variants is None:
        variants = thumbnails.youtube_specs(video)
    if not variants or (selected := thumbnails.chosen_youtube_option(video, variants)) not in variants:
        return None
    spec = variants[selected]
    if "recipe" not in spec:
        return None
    return {"option": selected, "version": fingerprint(video, spec),
            "locale": video.locale, "revision": video.revision}


def export_snapshot(video, variants, snapshot, destination):
    selection, version = snapshot["option"], snapshot["version"]
    if (snapshot["locale"], snapshot["revision"]) != (video.locale, video.revision):
        raise ValueError("La portada programada pertenece a otra edición del video")
    cached = exported_path(video, selection, version)
    preview = safe(storage(video), f"preview-{selection}-{version}.jpg")
    if cached.is_file():
        data = cached.read_bytes()
    elif preview.is_file():
        data = preview.read_bytes()
    elif (spec := variants.get(selection)) and fingerprint(video, spec) == version:
        data = jpeg(video, spec)
    else:
        raise ValueError("La portada programada cambió. Revisa la miniatura y vuelve a programar.")
    selected_path = destination / "thumbnail.jpg"
    _save_jpeg(selected_path, data)
    _save_jpeg(destination / "thumbnail-16x9.jpg", data)
    return selected_path

def jpeg(video, spec):
    if proposal := spec.get("recipe"):
        from src.core.thumbnails import catalog, render
        from src.core.thumbnails.proposals import media_path

        version = fingerprint(video, spec)
        exported = exported_path(video, spec["option"], version)
        if exported.is_file():
            return exported.read_bytes()
        cache = safe(storage(video), f"preview-{spec['option']}-{version}.jpg")
        if cache.is_file():
            return cache.read_bytes()
        if proposal.revision != catalog.revision(proposal.recipe_id):
            raise ValueError("The saved thumbnail recipe has changed")
        paths = {key: media_path(video.path, filename) for key, filename in proposal.inputs.images.items()}
        png = render.render_png(proposal.recipe_id, proposal.inputs.model_dump(exclude_none=True), paths)
        data = render.encode_image(png)
        _save_jpeg(cache, data)
        return data
    for key in ("image", "imageAfter"):
        if name := spec["params"].get(key):
            _photo_path(video, name)
    with _RENDER_SLOTS:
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


def showcase_covers(design="rough", category="node_tech"):
    from src.core.explainer.catalog import get_video
    from src.core.explainer.thumbnails import youtube_specs

    common, rough, choices, palette = definitions()
    override = design_overrides(design)
    if profile := override.get("profile"):
        for sample_id in (override["sample_video"], override.get("sample_fallback")):
            if not sample_id:
                continue
            sample = get_video(sample_id)
            if sample is not None and sample.design == design:
                return sample.path, {spec["component"]: spec for spec in youtube_specs(sample).values()}
        return settings.templates_dir, {
            own["component"]: {
                "layout": _atlas_layout(option, own, profile, common),
                "params": {"text": profile["name"]},
                "intro_ref": None,
            }
            for option in ("A", "B", "C") if (own := override.get(option))
        }

    demo = settings.templates_dir / "nodetech" / "lo-que-le-contas-a-la-ia-no-es-privado-tus-chats"
    examples = {
        "A": {"text": "LO BORRASTE\nPERO ALGUIEN\nLO GUARDÓ", "accent": "LO GUARDÓ"},
        "B": {"text": "NO ERA PRIVADO", "image": "preocupada.jpg"},
        "C": {"text": "TUS CHATS ANTE UN JUEZ", "accent": "JUEZ", "image": "chat-juicio.png",
              "bullet": "20 MILLONES", "focus": [0.72, 0.55, 0.15]},
    }
    result = {}
    own_choices = design_overrides(design)
    for option, overrides in rough.items():
        variant = {**common[option], **overrides}
        own = own_choices.get(option, {})
        if design != "rough" and isinstance(own, dict):
            custom = own.get("layout", {})
            if isinstance(custom, dict):
                variant = {**variant, **custom}
            if isinstance(own.get("component"), str):
                variant["id"] = own["component"]
            if variant.get("renderer") not in (None, "atlas-map"):
                raise ValueError("Motor de miniatura desconocido")
        result[variant["id"]] = {
            "layout": {**variant, "colors": {**palette, **variant.get("colors", {})}},
            "params": examples[option],
            "intro_ref": (own.get("intro_ref") if design != "rough" and isinstance(own, dict)
                          else choices.get(option, {}).get("intro_ref")),
        }
    return demo, result

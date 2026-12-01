"""Satellite maps scenes responsibilities."""

from __future__ import annotations

import asyncio
import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Any
from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of

from .catalog import _catalog, _entry_data, _entry_for, _entry_id, _entry_name, _params, _validate_params
from .config import (
    DESIGN,
    REVIEW_FORMATS,
    _CAMERA_KEYS,
    _LAYER_KEYS,
    _PLAN_KEYS,
    _SEGMENT_KEYS,
    _SUPPORTED_PREFIXES,
    _duration,
    _read,
    _script,
)
from .runtime import _showcase, styles
from .timing import _resolve_anchor, _validate_global_anchor


def _transcript_rows(root: Path) -> list[dict]:
    lyrics = _read(root, "assets/lyrics.json", {})
    rows = lyrics.get("segments", []) if isinstance(lyrics, dict) else []
    return rows if isinstance(rows, list) else []

def scene_context(root: Path, rec: dict) -> dict:
    script = _script(root).get("segments", [])
    lyric_rows = _transcript_rows(root)
    spoken = [word for row in lyric_rows if not row.get("outro") for word in row.get("words", [])]
    output, cursor = [], 0
    for i, row in enumerate(script, 1):
        words_count = len(str(row.get("text", "")).split())
        words = spoken[cursor:cursor + words_count]
        cursor += words_count
        item = {"segmento": row.get("id") or f"s{i:02d}", "texto_guion": str(row.get("text", "")),
                "transcripcion": " ".join(str(word.get("word", "")).strip() for word in words)}
        if words:
            item["inicio_s"] = round(float(words[0].get("start", 0)), 1)
            item["fin_s"] = round(float(words[-1].get("end", words[-1].get("start", 0))), 1)
        output.append(item)
    return {"segmentos": output, "duracion_s": round(_duration(root), 1),
            "imagenes_disponibles": _accepted_media_catalog(root)}

def _license_allowed(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    normalized = unicodedata.normalize("NFKD", value.casefold())
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    if "public domain" in normalized or "dominio publico" in normalized:
        return True
    if re.search(r"\bcc0(?:\s|$)", normalized) or "creative commons zero" in normalized:
        return True
    if "pexels" in normalized or "pixabay" in normalized:
        return True
    if re.search(r"\bcc by (?:nc|nd|sa nc|sa nd)(?:\s|$)", normalized):
        return False
    if re.search(r"\bcc by sa(?:\s|$)", normalized):
        return True
    if re.search(r"\bcc by(?:\s|$)", normalized) and not re.search(r"\bcc by (?:nc|nd)(?:\s|$)", normalized):
        return True
    return False

def _accepted_media_catalog(root: Path) -> list[dict]:
    manifest = _read(root, "licencias.json", {})
    rows = manifest.get("medios", []) if isinstance(manifest, dict) else []
    if not isinstance(rows, list):
        return []
    output = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        ident = row.get("id")
        path = root / "assets/media" / f"{ident}.jpg" if isinstance(ident, str) else None
        if (not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", ident) or
                not path or not path.is_file() or row.get("archivo") != f"assets/media/{ident}.jpg"):
            continue
        if (not _license_allowed(row.get("licencia")) or not isinstance(row.get("credito"), str) or
                not row["credito"].strip()):
            continue
        sample = row.get("muestra", "")
        if not isinstance(sample, str):
            continue
        output.append({"id": ident, "muestra": clean(sample, "imagen.muestra", max_len=300),
                       "credito": clean(row["credito"], "imagen.credito", max_len=300),
                       "licencia": clean(row["licencia"], "imagen.licencia", max_len=300)})
    return sorted(output, key=lambda row: row["id"])

def _accepted_image(root: Path, ident: Any, field: str) -> dict:
    if not isinstance(ident, str):
        raise StageError([{"campo": field, "problema": "use a submitted image ID with credit and an allowed license"}])
    for row in _accepted_media_catalog(root):
        if row["id"] == ident:
            return row
    raise StageError([{"campo": field, "problema": "the image must be submitted, credited and use an allowed license"}])

def _plan_object(value: Any, field: str, allowed: set[str]) -> dict:
    if not isinstance(value, dict):
        raise StageError([{"campo": field, "problema": "must be an object"}])
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise StageError([{"campo": f"{field}.{key}", "problema": "field not allowed"} for key in unknown[:20]])
    return value

def _component_params(catalog: dict, piece: Any, raw: Any, field: str, *, reserved: set[str] | None = None) -> tuple[Any, dict]:
    entry = _entry_for(catalog, piece, f"{field}.pieza")
    values = _validate_params(entry, raw, f"{field}.parametros", supplied_by_server=reserved)
    return entry, values

def _satellite_layers(root: Path, catalog: dict, raw_rows: Any) -> list[dict]:
    if not isinstance(raw_rows, list) or len(raw_rows) > 8:
        raise StageError([{"campo": "satelites", "problema": "submit at most 8 satellite images"}])
    output, seen = [], set()
    for index, raw in enumerate(raw_rows):
        field = f"satelites[{index}]"
        item = _plan_object(raw, field, {"pieza", "parametros"})
        entry = _entry_for(catalog, item.get("pieza"), f"{field}.pieza")
        if _entry_id(entry) != "map.satellite":
            raise StageError([{"campo": f"{field}.pieza", "problema": "select map.satellite"}])
        params = _plan_object(item.get("parametros", {}), f"{field}.parametros", {"id", "bounds"})
        ident = params.get("id")
        media = _accepted_image(root, ident, f"{field}.parametros.id")
        if ident in seen:
            raise StageError([{"campo": f"{field}.parametros.id", "problema": "do not repeat the same satellite image"}])
        seen.add(ident)
        bounds = params.get("bounds")
        if (not isinstance(bounds, list) or len(bounds) != 4 or
                any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) for value in bounds)):
            raise StageError([{"campo": f"{field}.parametros.bounds", "problema": "use [west longitude, east longitude, south latitude, north latitude]"}])
        west, east, south, north = bounds
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise StageError([{"campo": f"{field}.parametros.bounds", "problema": "bounds must be within Earth’s range and in increasing order"}])
        _, native_values = _component_params(catalog, "map.satellite", {"bounds": bounds}, field,
                                             reserved={"src"})
        output.append({"src": f"assets/media/{media['id']}.jpg", **native_values})
    return output

def _window_number(value: Any, field: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not minimum <= value <= maximum:
        raise StageError([{"campo": field, "problema": f"use a number between {minimum:g} and {maximum:g}"}])
    return value

def _media_windows(root: Path, catalog: dict, raw: Any) -> dict:
    if raw is None:
        return {"defaults": {}, "items": []}
    envelope = _plan_object(raw, "ventanas", {"pieza", "parametros"})
    entry = _entry_for(catalog, envelope.get("pieza"), "ventanas.pieza")
    if _entry_id(entry) != "proto.media-window":
        raise StageError([{"campo": "ventanas.pieza", "problema": "select proto.media-window"}])
    values = dict(_plan_object(envelope.get("parametros", {}), "ventanas.parametros",
                               set(_params(entry))))
    raw_items = values.pop("items", [])
    settings = _validate_params(entry, values, "ventanas.parametros", supplied_by_server={"overlaysUrl"})
    if not isinstance(raw_items, list) or len(raw_items) > 24:
        raise StageError([{"campo": "ventanas.parametros.items", "problema": "submit at most 24 photo windows"}])
    allowed = {"id", "at", "dur", "kind", "aspect", "caption", "opacity", "w", "margin", "corner",
               "x", "y", "h", "focus", "kenburns", "context"}
    aspects = {"16:9", "4:5", "9:16", "1:1", "3:2", "2:3"}
    items, seen = [], set()
    for index, raw_item in enumerate(raw_items):
        field = f"ventanas.parametros.items[{index}]"
        item = _plan_object(raw_item, field, allowed)
        ident = item.get("id")
        media = _accepted_image(root, ident, f"{field}.id")
        if ident in seen:
            raise StageError([{"campo": f"{field}.id", "problema": "do not repeat an image in the same window plan"}])
        seen.add(ident)
        if item.get("kind", "photo") != "photo":
            raise StageError([{"campo": f"{field}.kind", "problema": "Mapas Satelitales supports photo windows only; clips are disabled"}])
        anchor = _validate_global_anchor(root, item.get("at"), f"{field}.at")
        duration = _window_number(item.get("dur"), f"{field}.dur", 0.5, 30)
        aspect = item.get("aspect", "16:9")
        if aspect not in aspects:
            raise StageError([{"campo": f"{field}.aspect", "problema": "select a supported aspect ratio: 16:9, 4:5, 9:16, 1:1, 3:2 or 2:3"}])
        output = {"id": ident, "at": anchor, "dur": duration, "kind": "photo",
                  "src": f"assets/media/{ident}.jpg", "aspect": aspect,
                  "credit": f"{media['credito']} · {media['licencia']}"}
        if "caption" in item:
            output["caption"] = clean(item["caption"], f"{field}.caption", max_len=120)
        for key, lower, upper in (("opacity", 0, 1), ("w", 1, 100), ("margin", 0, 20),
                                  ("x", 0, 100), ("y", 0, 100), ("h", 0.1, 46), ("kenburns", 1, 1.5)):
            if key in item:
                output[key] = _window_number(item[key], f"{field}.{key}", lower, upper)
        if "corner" in item:
            if item["corner"] not in {"auto", "tl", "tr", "bl", "br"}:
                raise StageError([{"campo": f"{field}.corner", "problema": "select auto, tl, tr, bl or br"}])
            output["corner"] = item["corner"]
        if "focus" in item:
            focus = item["focus"]
            if (not isinstance(focus, list) or len(focus) != 2 or
                    any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not 0 <= value <= 1 for value in focus)):
                raise StageError([{"campo": f"{field}.focus", "problema": "use [x, y] between 0 and 1"}])
            output["focus"] = focus
        if "context" in item:
            if not isinstance(item["context"], bool):
                raise StageError([{"campo": f"{field}.context", "problema": "must be true or false"}])
            output["context"] = item["context"]
        items.append(output)
    defaults = {key: settings[key] for key in ("opacity", "w", "margin") if key in settings}
    return {"defaults": defaults, "items": items}

def assemble(root: Path, rec: dict, plan: dict) -> dict:
    """Convierte el plan MCP a escena y valida campos contra el catálogo seleccionado."""
    plan = _plan_object(plan, "escenas", _PLAN_KEYS)
    style = str(rec.get("estilo") or styles().get("default") or "")
    catalog = _catalog(style)
    satellites = _satellite_layers(root, catalog, plan.get("satelites", []))
    if "ventanas" in plan:
        _media_windows(root, catalog, plan["ventanas"])
    script_rows = _script(root).get("segments", [])
    if not isinstance(script_rows, list) or not script_rows:
        raise StageError([{"campo": "guion", "problema": "the script has no segments"}], "ERR_WRONG_STAGE")
    segments = plan.get("segmentos")
    if not isinstance(segments, list) or len(segments) != len(script_rows):
        raise StageError([{"campo": "segmentos", "problema": "submit one plan per segment in the same order"}])
    expected = [str(row.get("id") or f"s{i:02d}") for i, row in enumerate(script_rows, 1)]
    given = [str(row.get("id", "")) if isinstance(row, dict) else "" for row in segments]
    allowed_ids = {tuple(expected), tuple(f"s{i:02d}" for i in range(1, len(expected) + 1))}
    if tuple(given) not in allowed_ids:
        raise StageError([{"campo": "segmentos", "problema": "use script IDs or s01, s02… and preserve order"}])

    places, regions = plan.get("lugares", {}), plan.get("regiones", {})
    place_entry = _entry_for(catalog, "map.place", "lugares")
    region_entry = _entry_for(catalog, "map.region", "regiones")
    if not isinstance(places, dict) or len(places) > 100:
        raise StageError([{"campo": "lugares", "problema": "declare at most 100 places"}])
    clean_places = {}
    for name, location in places.items():
        clean_name = clean(name, "lugares.nombre", max_len=100)
        _validate_params(place_entry, {"place": location}, f"lugares.{clean_name}")
        if isinstance(location, list) and (len(location) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(float(x)) for x in location) or not -180 <= location[0] <= 180 or not -90 <= location[1] <= 90):
            raise StageError([{"campo": f"lugares.{clean_name}.place", "problema": "use [longitude, latitude] within Earth’s range"}])
        clean_places[clean_name] = location
    if not isinstance(regions, dict) or len(regions) > 100:
        raise StageError([{"campo": "regiones", "problema": "declare at most 100 regions"}])
    clean_regions = {}
    for name, params in regions.items():
        clean_name = clean(name, "regiones.nombre", max_len=100)
        clean_regions[clean_name] = _validate_params(region_entry, params, f"regiones.{clean_name}")

    scene: dict[str, Any] = {"version": 1, "estilo": style, "camera": [], "layers": []}
    if clean_places:
        scene["places"] = clean_places
    if clean_regions:
        scene["regions"] = clean_regions
    if satellites:
        scene["sat"] = satellites
    for i, raw_segment in enumerate(segments):
        field = f"segmentos[{i}]"
        segment = _plan_object(raw_segment, field, _SEGMENT_KEYS)
        segment_id = expected[i]
        camera_rows = segment.get("camara", [])
        layers = segment.get("capas", [])
        if not isinstance(camera_rows, list) or not isinstance(layers, list):
            raise StageError([{"campo": field, "problema": "camera and layers must be lists"}])
        if len(camera_rows) > 20 or len(layers) > 100:
            raise StageError([{"campo": field, "problema": "exceeds the camera or layer limit per segment"}])
        for j, raw_camera in enumerate(camera_rows):
            camera_field = f"{field}.camara[{j}]"
            camera = _plan_object(raw_camera, camera_field, _CAMERA_KEYS)
            anchor = _resolve_anchor(root, camera.get("ancla"), camera_field + ".ancla", segment_id)
            entry, values = _component_params(catalog, "map.camera.key", camera.get("campos", {}), camera_field, reserved={"t"})
            scene["camera"].append({"t": anchor, **values})
        for j, raw_layer in enumerate(layers):
            layer_field = f"{field}.capas[{j}]"
            layer = _plan_object(raw_layer, layer_field, _LAYER_KEYS)
            entry = _entry_for(catalog, layer.get("pieza"), layer_field + ".pieza")
            name = _entry_name(entry)
            if not (name.startswith(_SUPPORTED_PREFIXES)):
                raise StageError([{"campo": layer_field + ".pieza", "problema": "this component is not a map layer"}])
            anchor = _resolve_anchor(root, layer.get("ancla"), layer_field + ".ancla", segment_id)
            params = _validate_params(entry, layer.get("parametros", {}), layer_field + ".parametros", supplied_by_server={"t", "type"})
            native_type = _entry_data(entry).get("native_type") or name.removeprefix("map.layer.").removeprefix("map.transition.")
            params.pop("t", None)
            params.pop("type", None)
            if name == "map.layer.photo":
                media = _accepted_image(root, params.get("src"), layer_field + ".parametros.src")
                params["src"] = f"assets/media/{media['id']}.jpg"
            output = {"type": native_type, "t": anchor, **params}
            if layer.get("salida") is not None:
                output["out"] = _resolve_anchor(root, layer["salida"], layer_field + ".salida", segment_id)
            scene["layers"].append(output)

    for key, piece_id in (("intro", "proto.intro"), ("captions", "proto.captions")):
        if key not in plan:
            continue
        raw = _plan_object(plan[key], key, {"pieza", "parametros"})
        entry, params = _component_params(catalog, raw.get("pieza"), raw.get("parametros", {}), key)
        if _entry_id(entry) != piece_id:
            raise StageError([{"campo": key + ".pieza", "problema": f"select {piece_id}"}])
        scene[key] = params

    try:
        from src.core.showcase.prepare import prepare_scene
        prepared = prepare_scene(_showcase(), DESIGN, estilo=style, scene=scene,
                                 config={"configs": [{"design": DESIGN, "estilo": style}]}, format="16x9")
    except Exception as exc:
        from src.core.showcase.ports import ShowcaseInvalid
        if isinstance(exc, ShowcaseInvalid):
            raise StageError([{"campo": "escenas", "problema": str(exc)[:300]}]) from None
        raise
    return prepared["scene"]

async def deliver_scene(producer, rec, plan: dict) -> dict:
    if rec.get("agente_audio") != "ready":
        raise StageError([{"campo": "job", "problema": "voice preparation is still running"}], "ERR_WRONG_STAGE")
    from src.core.explainer.producer import _script_hash, _write_phase
    root = root_of(producer, rec)
    style = str(rec.get("estilo") or styles().get("default") or "")
    expected_revision = rec.get("style_revision")
    if expected_revision:
        for format_id in REVIEW_FORMATS:
            selected = _showcase().style(DESIGN, style, format=format_id)
            if selected.get("revision") != expected_revision:
                raise StageError([{"campo": "estilo", "problema": "the style changed; select the design again"}])
    scene = await asyncio.to_thread(assemble, root, rec, plan)
    overlays = _media_windows(root, _catalog(style), plan.get("ventanas"))
    config = _read(root, "assets/config.json", {"configs": [{}]})
    if not isinstance(config, dict):
        config = {"configs": [{}]}
    configs = config.get("configs")
    if not isinstance(configs, list) or not configs or not isinstance(configs[0], dict):
        configs = [{}]
        config["configs"] = configs
    configs[0].update({"design": DESIGN, "estilo": style, "sceneUrl": "assets/scene.json",
                       "lyricsUrl": "assets/lyrics.json", "overlaysUrl": "assets/overlays.json",
                       "audio": {"src": "assets/song.mp3"}})
    duration = _duration(root)
    if not math.isfinite(duration) or duration <= 0:
        raise StageError([{"campo": "escenas", "problema": "voice duration is unavailable"}])
    (root / "assets/scene.json").write_text(json.dumps(scene, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "assets/config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "assets/overlays.json").write_text(json.dumps(overlays, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_phase(root, "scene_ready", _script_hash(root))
    await flow.start_post(producer, rec, root, duration=duration)
    return {"etapa": "revision", "estado": "processing", "siguiente": "consultar_trabajo",
            "duracion_s": round(duration, 1), "capas": len(scene.get("layers", []))}

def progress(root: Path) -> list[dict]:
    scene = _read(root, "assets/scene.json", {})
    return [{"n": i + 1, "segundo": row.get("t"), "pieza": row.get("type")}
            for i, row in enumerate(scene.get("layers", []))]

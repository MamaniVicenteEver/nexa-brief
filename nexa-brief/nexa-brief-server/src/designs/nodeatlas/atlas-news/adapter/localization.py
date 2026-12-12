"""Localize Atlas news text and retime its original scene to the new narration."""

from bisect import bisect_right
from copy import deepcopy
import math
import re

from src.core.editions.strings import apply_strings
from src.core.explainer.editions.alignment import align, phrase_matches, words_of
from src.core.explainer.editions.io import active_config, read, safe, write
from src.core.localization.texts import tokens

_SCENE = "assets/scene.json"
_TIMED_TRACKS = ("camera", "layers", "hud", "media")
_TIMES = ("t", "out", "end", "until")
_DATA_HUD = {"bar-compare", "line-series", "delta", "ranking", "stacked-bar", "ticker"}
_ANCHOR = re.compile(r"^@(.+?)(?:#([1-9][0-9]*))?(:end)?([+-][0-9]+(?:\.[0-9]+)?)?$")


def _scene(production):
    config = active_config(production)
    if config.get("sceneUrl", _SCENE) != _SCENE:
        raise ValueError("La edición de Atlas requiere la escena principal del episodio.")
    data = read(safe(production, _SCENE))
    if data.get("format") != "atlas-v1" or not data.get("camera") or not data.get("hud"):
        raise ValueError("La escena del original no cumple el formato Atlas.")
    return data


def _text_elements(scene):
    for index, item in enumerate(scene["hud"]):
        yield ("hud", index), "atlas.hud", item
    for name, region in scene.get("regions", {}).items():
        if isinstance(region, dict) and isinstance(region.get("label"), str):
            yield ("regions", name), "atlas.region", region


def _timed_items(scene):
    for track in _TIMED_TRACKS:
        yield from scene.get(track, [])
    for item in scene["hud"]:
        yield from item.get("steps", [])


def _localize_bar_highlights(source, target):
    # The renderer uses bar labels as keys for interpolation and highlighting.
    states = [(source, target), *zip(source.get("steps", []), target.get("steps", []), strict=True)]
    labels = {}
    for before, after in states:
        for original, localized in zip(before.get("bars", []), after.get("bars", []), strict=True):
            if isinstance(label := original.get("label"), str):
                localized["label"] = labels.setdefault(label, localized["label"])
    for before, after in states:
        if before.get("highlight") in labels:
            after["highlight"] = labels[before["highlight"]]


def source_storyboard(production):
    # The common editorial contract sees only fields declared in localizable.json.
    return {"beats": [{"use": use, "params": item} for _, use, item in _text_elements(_scene(production))]}


def _seconds(value, words):
    if isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    expression = _ANCHOR.fullmatch(value) if isinstance(value, str) else None
    if expression:
        text, occurrence, end, offset = expression.groups()
        index = int(occurrence or 1) - 1
        matches = phrase_matches(text, words)
        if index < len(matches):
            first = matches[index]
            last = first
            if end:
                needed = len(tokens(text))
                while last < len(words) - 1 and needed > len(tokens(words[last]["word"])):
                    needed -= len(tokens(words[last]["word"]))
                    last += 1
            return float(words[last]["end"] if end else words[first]["start"]) + float(offset or 0)
    raise ValueError(f"Atlas no pudo ubicar el tiempo original {value!r}.")


def _retime(source, target, source_end, target_end):
    points = {0.0: 0.0}
    for ident, interval in source["segments"].items():
        for edge in ("start", "end"):
            points[float(interval[edge])] = float(target["segments"][ident][edge])
    points[float(source_end)] = float(target_end)
    points[0.0] = 0.0
    starts = sorted(points)

    def map_time(value):
        if value <= 0:
            return 0.0
        i = bisect_right(starts, value) - 1
        if i >= len(starts) - 1:
            return round(target_end, 3)
        lower, upper = starts[i:i + 2]
        fraction = (value - lower) / (upper - lower)
        return round(min(target_end, points[lower] + fraction * (points[upper] - points[lower])), 3)

    return map_time


def validate_source(production):
    source = _scene(production)
    words = words_of(read(safe(production, "assets/lyrics.json")))
    for item in _timed_items(source):
        for field in _TIMES:
            if field in item:
                _seconds(item[field], words)


def edition_config(config, edition):
    cfg = {**config, "sceneUrl": edition.paths.storyboard.replace("storyboard.json", "scene.json")}
    return {"activeId": cfg.get("id", "default"), "configs": [cfg]}


def render_scene(production, stage, extracted, output, edition, alignment, duration):
    original = _scene(production)
    translated = {pointer: output.strings[key] for key, pointer in extracted.pointers.items()
                  if pointer.startswith("/storyboard/")}
    _, board = apply_strings(extracted.script, extracted.storyboard, translated, edition.localizable)
    final = deepcopy(original)
    for (path, _, _), beat in zip(_text_elements(final), board["beats"], strict=True):
        final[path[0]][path[1]] = beat["params"]
    source_lyrics = read(safe(production, "assets/lyrics.json"))
    source_alignment, _ = align(extracted.script, source_lyrics)
    words = words_of(source_lyrics)
    source_end = max(float(original.get("duration", 0)), float(words[-1]["end"]))
    map_time = _retime(source_alignment, alignment, source_end, duration)
    for item in _timed_items(final):
        start = _seconds(item.get("t", 0), words)
        for field in _TIMES:
            if field in item:
                item[field] = map_time(_seconds(item[field], words))
        if "dur" in item:
            item["dur"] = round(max(.001, map_time(start + float(item["dur"])) - map_time(start)), 3)
    for source_item, item in zip(original["hud"], final["hud"], strict=True):
        if item.get("type") in _DATA_HUD:
            item["locale"] = edition.locale
            for step in item.get("steps", []):
                if "locale" in step:
                    step["locale"] = edition.locale
        if item.get("type") == "bar-compare":
            _localize_bar_highlights(source_item, item)
    final.update(lang=edition.transcription["language"], duration=round(duration, 3))
    write(safe(stage, "scene.json"), final)
    return board, []

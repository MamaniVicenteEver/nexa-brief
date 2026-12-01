"""Satellite maps timing responsibilities."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Any
from src.core.agente.flow import StageError, clean, root_of

from .config import _script


def _normal_word(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return "".join(ch for ch in normalized if not unicodedata.combining(ch) and ch.isalnum())

def _timed_transcript_rows(root: Path) -> list[dict]:
    try:
        data = json.loads((root / "assets/lyrics.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get("words") or [w for segment in data.get("segments", []) for w in segment.get("words", [])]
    else:
        return []
    return [row for row in rows if isinstance(row, dict)]

def _word_text(row: dict) -> str:
    return str(row.get("word", row.get("text", ""))).strip()

def _transcript_rows_for_segment(root: Path, segment_id: str) -> list[dict]:
    script_rows = _script(root).get("segments", [])
    words = _timed_transcript_rows(root)
    if not isinstance(script_rows, list):
        return []
    cursor = 0
    for i, row in enumerate(script_rows, 1):
        count = len(str(row.get("text", "")).split())
        group = words[cursor:cursor + count]
        cursor += count
        ident = str(row.get("id") or f"s{i:02d}")
        if ident == segment_id:
            return group
    return []

def _words_for_segment(root: Path, segment_id: str) -> list[str]:
    return [_word_text(row) for row in _transcript_rows_for_segment(root, segment_id)]

def _resolve_anchor(root: Path, anchor: Any, field: str, segment_id: str) -> float:
    if not isinstance(anchor, str) or not anchor.startswith("@") or len(anchor) > 200:
        raise StageError([{"campo": field, "problema": "use an exact spoken phrase preceded by @"}])
    phrase, occurrence, at_end, offset = _anchor_phrase(anchor)
    wanted = [_normal_word(word) for word in phrase.split()]
    wanted = [word for word in wanted if word]
    rows = _transcript_rows_for_segment(root, segment_id)
    transcript = [_normal_word(_word_text(row)) for row in rows]
    hits = _phrase_hits(transcript, wanted)
    if not wanted or not hits:
        raise StageError([{"campo": field, "problema": "the phrase does not appear in the transcript"}])
    selected_occurrence = 1 if occurrence is None else occurrence
    if selected_occurrence < 1 or selected_occurrence > len(hits) or abs(offset) > 10:
        raise StageError([{"campo": field, "problema": "use a valid occurrence and an offset between -10 and 10 seconds"}])
    first_index = hits[selected_occurrence - 1]
    first, last = rows[first_index], rows[first_index + len(wanted) - 1]
    try:
        start = float(first.get("start", first.get("t")))
        end = float(last.get("end", last.get("start", last.get("t"))))
        resolved = (end if at_end else start) + offset
    except (TypeError, ValueError):
        raise StageError([{"campo": field, "problema": "the voice has no usable timing for this anchor"}]) from None
    if not all(math.isfinite(value) for value in (start, end, resolved)):
        raise StageError([{"campo": field, "problema": "the voice has no usable timing for this anchor"}])
    return resolved

def _anchor_phrase(anchor: str) -> tuple[str, int | None, bool, float]:
    suffix = re.search(r"(?:#(\d+))?(:end)?([+-]\d+(?:\.\d+)?)?$", anchor[1:])
    if not suffix:
        return anchor[1:].strip(), None, False, 0.0
    phrase = anchor[1:1 + suffix.start()].strip()
    occurrence = int(suffix.group(1)) if suffix.group(1) else None
    at_end = suffix.group(2) is not None
    offset = float(suffix.group(3)) if suffix.group(3) else 0.0
    return phrase, occurrence, at_end, offset

def _phrase_hits(words: list[str], wanted: list[str]) -> list[int]:
    if not wanted:
        return []
    return [index for index in range(len(words) - len(wanted) + 1)
            if words[index:index + len(wanted)] == wanted]

def _validate_global_anchor(root: Path, anchor: Any, field: str) -> str:
    if not isinstance(anchor, str) or not anchor.startswith("@") or len(anchor) > 200:
        raise StageError([{"campo": field, "problema": "use an exact spoken phrase preceded by @"}])
    phrase, occurrence, _at_end, offset = _anchor_phrase(anchor)
    wanted = [_normal_word(word) for word in phrase.split()]
    spoken = []
    for i, row in enumerate(_script(root).get("segments", []), 1):
        ident = str(row.get("id") or f"s{i:02d}")
        spoken.extend(_normal_word(word) for word in _words_for_segment(root, ident))
    hits = _phrase_hits(spoken, wanted)
    if not wanted or not hits:
        raise StageError([{"campo": field, "problema": "the phrase does not appear in the transcript"}])
    if (occurrence is not None and (occurrence < 1 or occurrence > len(hits))) or abs(offset) > 10:
        raise StageError([{"campo": field, "problema": "use a valid occurrence and an offset between -10 and 10 seconds"}])
    return anchor

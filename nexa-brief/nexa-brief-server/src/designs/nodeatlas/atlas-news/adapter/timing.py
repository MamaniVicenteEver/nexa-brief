"""Transcript anchors and validation helpers."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from src.config.settings import settings
from src.core.agente import catalog, flow, publication
from src.core.agente.designs import docs
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc

from .config import contract

def _lyric_words(root: Path) -> list[dict]:
    lyrics = json.loads((root / "assets/lyrics.json").read_text())
    return [w for s in lyrics.get("segments", []) for w in s.get("words", [])]


def _voice_end(root: Path) -> float:
    lyrics = json.loads((root / "assets/lyrics.json").read_text())
    return float(lyrics.get("metadata", {}).get("duration") or lyrics["segments"][-1]["end"] + 2)


def _segment_ranges(root: Path) -> list[tuple[str, float, float]]:
    """(id, inicio, fin) de cada segmento segun la voz; mismo conteo de palabras que usa check.py."""
    words = _lyric_words(root)
    script = json.loads((root / "assets/script.json").read_text())
    out, pos = [], 0
    for seg in script["segments"]:
        n = len(seg["text"].split())
        first, last = min(pos, len(words) - 1), min(pos + n - 1, len(words) - 1)
        out.append((seg["id"], float(words[first]["start"]), float(words[last]["end"])))
        pos += n
    return out


def _segment_word_groups(root: Path, words: list[dict] | None = None) -> list[list[dict]]:
    """Spoken word slices per script segment, aligned with the plan validator."""
    words = _lyric_words(root) if words is None else words
    script = json.loads((root / "assets/script.json").read_text())
    groups, position = [], 0
    for segment in script["segments"]:
        count = len(segment["text"].split())
        groups.append(words[position:position + count])
        position += count
    return groups


def _segment_start_times(root: Path) -> dict[str, float]:
    """Inicio de cada segmento con el id que usa el asistente (s01, s02...) y con el id del guion."""
    out: dict[str, float] = {}
    for i, (sid, t0, _t1) in enumerate(_segment_ranges(root), start=1):
        out[f"s{i:02d}"] = t0
        out[sid] = t0
    return out


def _video_category(root: Path) -> str:
    """Categoria del video, la que usa la revision de la app; la del contrato solo es respaldo."""
    from src.core.explainer.catalog import load_video
    video = load_video(root)
    if video is not None and video.category_path:
        return video.category_path.split("/")[0]
    return contract()["publicacion"]["categoria"]


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _kind_ok(value, declared: str) -> bool:
    checks = {"number": _is_number, "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
              "string": lambda v: isinstance(v, str), "boolean": lambda v: isinstance(v, bool),
              "array": lambda v: isinstance(v, list), "object": lambda v: isinstance(v, dict)}
    return value is None or any(checks.get(kind, lambda v: True)(value) for kind in declared.split("|"))

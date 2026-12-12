"""Reuse a verified Mandarin take only when the spoken inputs match."""

from __future__ import annotations

import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from src.core.editions.schemas import Edition
from src.core.explainer.runtime import named_lock
from src.core.localization import mandarin
from .checkpoints import Checkpoints, digest, file_hash
from .io import active_revision, profile_for, read, safe, write

_AUDIO = ("song.mp3", "song-with-outro.mp3", "lyrics.json", "lyrics.narration.json", "transcript-raw.json")
_FILES = (*_AUDIO, "outro-timing.json")


def fingerprint(edition, script):
    closure = edition.outro_spoken.model_dump() if edition.outro_spoken else {}

    def normalized(value):
        if isinstance(value, str):
            return mandarin.simplified(value)
        if isinstance(value, dict):
            return {k: normalized(v) for k, v in value.items()}
        return value

    return digest({
        "schema": 1, "episode": edition.production_id, "source": edition.source_revision,
        "design": edition.design_id, "format": edition.format_id,
        "segments": [(s["id"], mandarin.simplified(s["text"].strip())) for s in script["segments"]],
        "voice": edition.voice.model_dump(), "lexicon": edition.lexicon,
        "transcription": edition.transcription, "closure": normalized(closure),
    })


def _snapshot(folder: Path, cache: Path) -> None:
    if not all(safe(folder, name).is_file() for name in _AUDIO):
        return
    cache.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".audio-", dir=cache.parent) as work:
        temp = Path(work) / "take"
        temp.mkdir(mode=0o700)
        for name in _AUDIO:
            shutil.copyfile(safe(folder, name), temp / name)
        write(temp / "outro-timing.json", read(safe(folder, "config.json"))["outro"])
        write(temp / "hashes.json", {name: file_hash(temp / name) for name in _FILES})
        os.replace(temp, cache)


def _restore(cache: Path, stage: Path, edition) -> bool:
    if not cache.is_dir():
        return False
    try:
        hashes = read(safe(cache, "hashes.json"))
        valid = hashes == {name: file_hash(safe(cache, name)) for name in _FILES}
    except (OSError, ValueError):
        valid = False
    if not valid:
        shutil.rmtree(cache)
        return False
    for name in _AUDIO:
        shutil.copyfile(safe(cache, name), safe(stage, name))
    cfg = read(safe(stage, "config.json"))
    outro = read(safe(cache, "outro-timing.json"))
    for field in ("thanks", "cta", "support", "channel", "handle"):
        outro[field] = getattr(edition.outro, field)
    cfg["outro"] = outro
    write(safe(stage, "config.json"), cfg)
    return True


def localize_captions(stage, locale):
    if not mandarin.is_mandarin(locale):
        return
    convert = mandarin.traditional if locale == "zh-TW" else mandarin.simplified
    path = safe(stage, "lyrics.json")
    data = read(path)
    for segment in data["segments"]:
        segment["text"] = convert(segment["text"])
        words = segment["words"]
        source = "".join(word["word"] for word in words)
        localized = convert(source)
        if len(source) != len(localized):
            for word in words:
                word["word"] = convert(word["word"])
            continue
        offset = 0
        for word in words:
            end = offset + len(word["word"])
            word["word"] = localized[offset:end]
            offset = end
    write(path, data)


@asynccontextmanager
async def shared_audio(production, stage, edition, script):
    if not mandarin.is_mandarin(edition.locale):
        yield False
        return
    key = fingerprint(edition, script)
    cache = safe(profile_for(production).runtime_dir, "mandarin-audio", key)
    async with named_lock("mandarin-audio-" + key):
        if not cache.exists():
            alternate = "zh-TW" if edition.locale == "zh-CN" else "zh-CN"
            folder = active_revision(production, alternate)
            if folder and all(safe(folder, name).is_file() for name in (*_AUDIO, "edition.json", "script.json", "checkpoints.json")):
                previous = Edition.model_validate(read(safe(folder, "edition.json")))
                if key == fingerprint(previous, read(safe(folder, "script.json"))):
                    try:
                        Checkpoints(folder, previous).verify()
                    except (ValueError, OSError):
                        pass
                    else:
                        _snapshot(folder, cache)
        reused = _restore(cache, stage, edition)
        yield reused
        if not reused:
            _snapshot(stage, cache)

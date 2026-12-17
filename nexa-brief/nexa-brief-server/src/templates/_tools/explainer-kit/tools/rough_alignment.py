"""Comparta la lectura de Whisper de la locución final solo si el audio sigue idéntico."""
import hashlib
import json
import os
from pathlib import Path


def model():
    # El modelo multilingüe montado en el host sirve también para el control español.
    directory = Path(os.environ.get("NEXA_MANDARIN_WHISPER_MODEL_DIR", ""))
    if directory.is_absolute() and all((directory / f).is_file() for f in ("model.bin", "tokenizer.json", "config.json")):
        return str(directory)
    return "large-v3"


def fingerprint(audio):
    h = hashlib.sha256()
    with Path(audio).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def save(audio, segments, duration):
    words = [{"end": s.end, "words": [{"word": w.word, "start": w.start, "end": w.end, "probability": w.probability}
                                        for w in (s.words or [])]} for s in segments]
    target = audio.with_name("narration.alignment.json")
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps({"version": 1, "sha256": fingerprint(audio), "segments": words,
                                "duration": duration}, ensure_ascii=False), encoding="utf-8")
    temp.replace(target)


def read(audio):
    path = Path(audio).parent.parent / "work/narration.alignment.json"
    if not path.is_file() or path.is_symlink():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if (data.get("version") == 1 and data.get("segments") and data.get("duration", 0) > 0
                and data["sha256"] == fingerprint(audio)):
            return data
    except (ValueError, TypeError, AttributeError, KeyError, OSError):
        pass
    return None

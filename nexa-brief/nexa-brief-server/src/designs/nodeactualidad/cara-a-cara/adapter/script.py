"""Script validation and voice preparation."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc
from src.core.explainer import narrative

from .instructions import _identity, _kit_dir
from .publication import apply_publication

def _apply_script(root: Path, rec: dict, segments: list[dict], publication: dict, sources: list[dict]):
    script_path = root / "assets/script.json"
    script = json.loads(script_path.read_text())
    out = []
    for i, seg in enumerate(segments):
        required = ("act", "tone", "intensity") if rec.get("narrative_id") else ("tone", "intensity")
        missing = [key for key in required if seg.get(key) in (None, "")]
        if missing:
            raise StageError([{"campo": f"segmentos[{i}].{key}", "problema": "required for this design"} for key in missing])
        row = {"id": seg["id"], "text": clean(seg["text"], f"segmentos[{i}].text", max_len=2500),
               "tone": clean(seg["tone"], f"segmentos[{i}].tone", max_len=80), "intensity": seg["intensity"]}
        if seg.get("act"):
            row["act"] = clean(seg["act"], f"segmentos[{i}].act", max_len=30)
        if seg.get("on_screen_question"):
            row["on_screen_question"] = clean(seg["on_screen_question"], f"segmentos[{i}].on_screen_question", max_len=120)
        out.append(row)
    script["segments"] = out
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    apply_publication(root, publication, sources)
    return script


async def deliver_script(producer, rec, segments, publication) -> dict:
    from src.core.explainer.producer import _validate_script
    root = root_of(producer, rec)
    sources = []
    try:
        sources = json.loads((root / "research.json").read_text()).get("sources", [])
    except (OSError, ValueError):
        pass
    backup = {p: (root / p).read_bytes() for p in ("assets/script.json", "publish.json")}
    try:
        script = _apply_script(root, rec, segments, publication, sources)
        errors = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
        errors += cc._voice_errors(script)
        errors += cc._publication_errors(root)
        opening = " ".join(s["text"] for s in script["segments"])[:220].casefold()
        if re.match(r"\s*[¡¿]?\s*(hola\b|bienvenid[oa]s?\b|soy\b|me llamo\b)", opening):
            errors.append("The opening introduces the character instead of entering the topic")
    except StageError:
        for p, data in backup.items():
            (root / p).write_bytes(data)
        raise
    if errors:
        for p, data in backup.items():
            (root / p).write_bytes(data)
        raise StageError([{"campo": "guion", "problema": e} for e in errors])
    return await flow.start_audio(producer, rec)


async def audio(producer, production_id: str) -> None:
    from src.core.explainer.native_production import command
    from src.core.explainer.producer import _read_phase, _script_hash, _write_phase, host_timeout_seconds
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    ident = _identity(rec)
    voice, digest = ident["voz"], _script_hash(root)
    design = {"voice": {"voice": voice["nombre"], "models": [voice.get("modelo", "gemini-3.8-flash-tts")],
                        "base": voice.get("direccion", "Español latinoamericano, directo y natural."),
                        "lead": 0.2, "tail": 0.5}}
    timeout = host_timeout_seconds(rec.get("target_minutes"))
    kit = _kit_dir()
    design_file = root / "work/voice-design.json"
    song = root / "assets/song.mp3"
    phase = _read_phase(root)
    voice_ready = False
    if digest and phase.get("phase") == "voice_ready" and phase.get("script_sha256") == digest:
        try:
            voice_ready = song.stat().st_size > 0 and json.loads(design_file.read_text()) == design
        except (OSError, ValueError):
            pass
    if not voice_ready:
        cc._json(design_file, design)
        await command([sys.executable, kit / "tools/narrate.py", root / "assets/script.json", root / "work/narration",
                       "--design", design_file, "--voice", voice["nombre"],
                       "--model", voice.get("modelo", "gemini-3.8-flash-tts"), "--lead", "0.2", "--tail", "0.5"], log, timeout)
        qc = json.loads((root / "work/narration.qc.json").read_text())
        if qc.get("voice") != voice["nombre"] or float(qc.get("wer_aprox", 1)) > 0.25:
            raise ValueError("qc de voz")
        shutil.copyfile(root / "work/narration.mp3", song)
        _write_phase(root, "voice_ready", digest)
    duration = cc._audio_duration(root)
    if not 90 <= duration <= 300:
        words = len(" ".join(s["text"] for s in json.loads((root / "assets/script.json").read_text())["segments"]).split())
        await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none", phase="guion",
                               agente_msg=(f"Narration lasted {duration:.0f} s with {words} words; it must last 90 to 300 s "
                                           "(around 130 words per minute). Rewrite the script to the appropriate length."))
        return
    await producer._update(production_id, phase="transcribe")
    await command([sys.executable, kit / "tools/transcribe.py", song, root / "assets/script.json",
                   root / "assets/lyrics.json"], log, timeout)
    if not (root / "assets/lyrics.json").exists():
        raise ValueError("sin transcripcion")
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")

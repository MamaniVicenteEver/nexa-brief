"""Script and voice preparation."""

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

from .config import _ID, _kit_dir, contract, kit

def _run_check(root: Path, *, late: bool, allow_style: bool = False) -> tuple[list[str], list[str], dict | None]:
    """Ejecuta el validador del kit (tools/check.py): (errores, avisos, resumen)."""
    cmd = [sys.executable, str(kit() / "tools/check.py"), str(root)] + (["--tarde"] if late else [])
    if allow_style:
        cmd.append("--permitir-estilo")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    errors, warnings, summary = [], [], None
    for line in result.stdout.splitlines():
        if line.startswith("E "):
            errors.append(line[2:].strip())
        elif line.startswith("A "):
            warnings.append(line[2:].strip())
        elif line.startswith("RESUMEN "):
            try:
                summary = json.loads(line[8:])
            except ValueError:
                pass
    if result.returncode not in (0, 1):
        raise RuntimeError("check fallo: " + result.stderr[-300:])
    return errors, warnings, summary

_PUBLIC = [(re.compile(r"assets/media/credits\.json \(o CREDITS\.md\)|credits\.json|CREDITS\.md"), "los creditos de las imagenes"),
           (re.compile(r"lyrics\.json"), "la voz"), (re.compile(r"scene\.places"), "lugares"),
           (re.compile(r"scene\.regions"), "regiones"), (re.compile(r"song-outro\.mp3|song\.qc\.json|song\.mp3"), "el audio"),
           (re.compile(r"assets/"), ""), (re.compile(r"tools/\S+|voz\.py|medios\.py|nuevo\.py"), "")]

def _public(message: str) -> str:
    for pattern, repl in _PUBLIC:
        message = pattern.sub(repl, message)
    return re.sub(r"\s+", " ", message).strip()[:300]


async def deliver_script(producer, rec, segments, publication) -> dict:
    c = contract()
    fixed, lim = c["fijo"], c["limites"]["guion"]
    root = root_of(producer, rec)
    errors: list[dict] = []
    rows, seen = [], set()
    for i, seg in enumerate(segments):
        sid, text = str(seg.get("id", "")), clean(str(seg.get("text", "")), f"segmentos[{i}].text", max_len=2500)
        if not _ID.fullmatch(sid) or sid in seen:
            errors.append({"campo": f"segmentos[{i}].id", "problema": "invalid or duplicate ID"})
        seen.add(sid)
        words = len(text.split())
        if words > lim["palabras_por_segmento_max"]:
            errors.append({"campo": f"segmentos[{i}].text",
                           "problema": f"{words} words; maximum {lim['palabras_por_segmento_max']} per segment (split the story)"})
        rows.append({"id": sid, "tone": fixed["tono"], "intensity": fixed["intensidad"], "text": text})
    total = sum(len(r["text"].split()) for r in rows)
    low, high = lim["segmentos"]
    if not low <= len(rows) <= high:
        errors.append({"campo": "segmentos", "problema": f"{len(rows)} segments; submit between {low} and {high}"})
    low, high = lim["palabras"]
    if not low <= total <= high:
        errors.append({"campo": "segmentos", "problema": f"{total} words total; use between {low} and {high}"})
    if errors:
        raise StageError(errors)
    backup = {"assets/script.json": (root / "assets/script.json").read_bytes()}
    try:
        script_path = root / "assets/script.json"
        script = json.loads(script_path.read_text())
        script.update(segments=rows, voice=fixed["voz"], language="es")
        script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        problems = [_public(m) for m in _run_check(root, late=True)[0]]
    except StageError:
        _restore(root, backup)
        raise
    if problems:
        _restore(root, backup)
        raise StageError([{"campo": "guion", "problema": p} for p in problems])
    return await flow.start_audio(producer, rec)


def _restore(root: Path, backup: dict) -> None:
    for name, data in backup.items():
        if data is None:
            (root / name).unlink(missing_ok=True)
        else:
            (root / name).write_bytes(data)


async def audio(producer, production_id: str) -> None:
    from src.core.explainer.native_production import command
    from src.core.explainer.producer import _script_hash, _write_phase, host_timeout_seconds
    c = contract()
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    digest, timeout, tools = _script_hash(root), host_timeout_seconds(rec.get("target_minutes")), _kit_dir() / "tools"
    await command([sys.executable, tools / "narrate.py", root / "assets/script.json", root / "assets/song",
                   "--design", root / "work/voice.json"], log, timeout)
    qc = json.loads((root / "assets/song.qc.json").read_text())
    vox = c["limites"]["voz"]
    wpm, wer = float(qc.get("wpm") or 0), float(qc.get("wer_aprox", 1))
    if qc.get("voice") != c["fijo"]["voz"] or wer > vox["wer_max"] or not vox["palabras_por_minuto"][0] <= wpm <= vox["palabras_por_minuto"][1]:
        await _back_to_script(producer, production_id,
                              f"The voice is outside tolerance ({wpm:.0f} words per minute, error {wer:.2f}). "
                              "Adjust the script with shorter phrases and clear names, then resubmit it.")
        return
    _write_phase(root, "voice_ready", digest)
    duration = cc._audio_duration(root)
    low, high = vox["duracion_s"]
    if not low <= duration <= high:
        words = len(" ".join(s["text"] for s in json.loads((root / "assets/script.json").read_text())["segments"]).split())
        await _back_to_script(producer, production_id,
                              f"The narration lasted {duration:.0f} seconds with {words} words; it must last {low}–{high} seconds. "
                              "Rewrite the script to the appropriate length.")
        return
    await command([sys.executable, tools / "transcribe.py", root / "assets/song.mp3", root / "assets/script.json",
                   root / "assets/lyrics.json"], log, timeout)
    if not (root / "assets/lyrics.json").exists():
        raise ValueError("transcript missing")
    await command(["ffmpeg", "-y", "-loglevel", "error", "-i", root / "assets/song.mp3", "-af",
                   f"apad=pad_dur={c['fijo']['silencio_cierre_s']}", "-c:a", "libmp3lame", "-b:a", "192k",
                   root / "assets/song-outro.mp3"], log, 120)
    config_path = root / "assets/config.json"
    config = json.loads(config_path.read_text())
    config["configs"][0]["audio"] = {"src": "assets/song-outro.mp3"}
    cc._json(config_path, config)
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")


async def _back_to_script(producer, production_id: str, message: str) -> None:
    await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none", phase="guion",
                           agente_msg=message)

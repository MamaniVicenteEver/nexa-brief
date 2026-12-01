"""Satellite maps script responsibilities."""

from __future__ import annotations

import json
import math
from pathlib import Path
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of

from .config import _ID, _read
from .instructions import _narrative, _script_targets


async def deliver_script(producer, rec, segments, publication=None) -> dict:
    from src.core.explainer.producer import _validate_script
    root = root_of(producer, rec)
    path = root / "assets/script.json"
    original = path.read_bytes()
    script = json.loads(original)
    if not isinstance(segments, list) or not 3 <= len(segments) <= 150:
        raise StageError([{"campo": "segmentos", "problema": "submit between 3 and 150 segments"}])
    story = _narrative(rec)
    acts = {act.id: act for act in story.spoken_acts} if story else {}
    rows, seen = [], set()
    for i, item in enumerate(segments):
        if not isinstance(item, dict) or set(item) - {"id", "text", "act", "tone", "intensity", "on_screen_question"}:
            raise StageError([{"campo": f"segmentos[{i}]", "problema": "fields are not allowed; consult the script contract"}])
        ident = item.get("id", "")
        if not isinstance(ident, str) or not _ID.fullmatch(ident) or ident in seen:
            raise StageError([{"campo": f"segmentos[{i}].id", "problema": "invalid or duplicate ID"}])
        seen.add(ident)
        text = clean(item.get("text", ""), f"segmentos[{i}].text", max_len=2500)
        tone = clean(item.get("tone", "informativo"), f"segmentos[{i}].tone", max_len=120)
        row = {"id": ident, "text": text, "tone": tone}
        act_id = item.get("act")
        if story:
            if not isinstance(act_id, str) or act_id not in acts:
                raise StageError([{"campo": f"segmentos[{i}].act", "problema": "select an act from the specified narrative"}])
            allowed_tones = story.voice.allowed_tones.get(act_id, [])
            if allowed_tones and tone not in allowed_tones:
                raise StageError([{"campo": f"segmentos[{i}].tone", "problema": "tone is not available for that act"}])
            row["act"] = act_id
        elif act_id is not None:
            row["act"] = clean(act_id, f"segmentos[{i}].act", max_len=40)
        intensity = item.get("intensity")
        if intensity is not None:
            if isinstance(intensity, bool) or not isinstance(intensity, (int, float)) or not math.isfinite(intensity) or not 0 <= intensity <= 1:
                raise StageError([{"campo": f"segmentos[{i}].intensity", "problema": "must be a number between 0 and 1"}])
            row["intensity"] = intensity
        if item.get("on_screen_question") is not None:
            row["on_screen_question"] = clean(item["on_screen_question"], f"segmentos[{i}].on_screen_question", max_len=120)
        rows.append(row)
    targets = _script_targets(rec)
    word_count = sum(len(row["text"].split()) for row in rows)
    if len(rows) > targets["segments"][1] or word_count > targets["words"][1]:
        raise StageError([{"campo": "guion", "problema": "exceeds the maximum segments or words for the selected duration"}])
    script["segments"] = rows
    try:
        path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        errors = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
        if errors:
            from src.core.agente.designs import docs
            raise StageError([{"campo": "guion", "problema": str(error)[:250] if not docs.INTERNAL.search(str(error))
                              else "the script does not satisfy the narration contract"} for error in errors[:30]])
    except Exception:
        path.write_bytes(original)
        raise
    return await flow.start_audio(producer, rec)

async def audio(producer, production_id: str) -> None:
    from src.core.explainer.producer import _script_hash, _write_phase
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    digest = _script_hash(root)
    await producer._host_step(rec, root, log, "voice")
    if not (root / "assets/song.mp3").is_file() or _script_hash(root) != digest:
        raise ValueError("la voz no corresponde al guion")
    qc = _read(root, "work/narration.qc.json", {})
    error = qc.get("wer_aprox")
    if isinstance(error, bool) or not isinstance(error, (int, float)) or not math.isfinite(error):
        raise ValueError("could not verify voice quality")
    if error > 0.25:
        await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none",
                               phase="guion", agente_msg="The voice does not match the script closely enough; correct the phrases and resubmit it.")
        return
    _write_phase(root, "voice_ready", digest)
    await producer._host_step(rec, root, log, "transcribe")
    if not (root / "assets/lyrics.json").is_file() or _script_hash(root) != digest:
        raise ValueError("la transcripción no corresponde al guion")
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")

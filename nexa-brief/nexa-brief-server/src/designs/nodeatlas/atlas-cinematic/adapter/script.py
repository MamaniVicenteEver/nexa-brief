"""Atlas Cinemático's script contract and voice configuration."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import narrative

from .config import _public_validation_error, _read_json, _voice_choices, _voice_profile
from .research import _validated_research


_SEGMENT_ID = re.compile(r"^[a-z][a-z0-9_]{1,29}$")


def _narrative_contract(rec: dict) -> dict | None:
    if not rec.get("narrative_id"):
        return None
    story = narrative.get_service().get(rec["narrative_id"])
    from src.core.explainer.narrative.prompts import script_level_rules
    return {
        "id": story.id,
        "acts": [{"id": act.id, "intensity": act.intensity, "function": act.function,
                  "rules": act.rules, "tones": story.voice.allowed_tones.get(act.id, [])}
                 for act in story.spoken_acts],
        "script_rules": script_level_rules(story, rec.get("title_level")),
        "question": story.question.model_dump(include={"act", "screen_max_words", "tone", "delivery_note"}) if story.question else None,
    }


async def deliver_script(producer, rec, segments, publication) -> dict:
    from src.core.explainer.producer import _validate_script
    root = root_of(producer, rec)
    script_path, research_path = root / "assets" / "script.json", root / "research.json"
    backup = {path: path.read_bytes() for path in (script_path, research_path)}
    try:
        research, facts = _validated_research(root)
        fact_ids = {fact["id"] for fact in facts}
        voice_options, default_voice = _voice_choices()
        voice = rec.get("voice") or default_voice
        if voice not in {row["id"] for row in voice_options}:
            raise StageError([{"campo": "voice", "problema": "the saved voice is no longer available in the profile"}])
        story = narrative.get_service().get(rec["narrative_id"]) if rec.get("narrative_id") else None
        allowed_tones = {tone for choices in (story.voice.allowed_tones.values() if story else []) for tone in choices}
        rows, seen = [], set()
        if not isinstance(segments, list) or not 3 <= len(segments) <= 150:
            raise StageError([{"campo": "segmentos", "problema": "submit between 3 and 150 segments"}])
        for index, segment in enumerate(segments):
            if not isinstance(segment, dict):
                raise StageError([{"campo": f"segmentos[{index}]", "problema": "invalid segment"}])
            segment_id = segment.get("id", "")
            if not isinstance(segment_id, str) or not _SEGMENT_ID.fullmatch(segment_id) or segment_id in seen:
                raise StageError([{"campo": f"segmentos[{index}].id", "problema": "invalid or duplicate ID"}])
            seen.add(segment_id)
            text = clean(segment.get("text", ""), f"segmentos[{index}].text", max_len=2500)
            tone = clean(segment.get("tone", ""), f"segmentos[{index}].tone", max_len=80)
            if not tone:
                raise StageError([{"campo": f"segmentos[{index}].tone", "problema": "specify the narrative tone for each segment"}])
            intensity = segment.get("intensity")
            if isinstance(intensity, bool) or not isinstance(intensity, (int, float)) or not math.isfinite(intensity) or not 0 <= intensity <= 1:
                raise StageError([{"campo": f"segmentos[{index}].intensity", "problema": "must be a number between 0 and 1"}])
            refs = segment.get("fact_ids", [])
            if not isinstance(refs, list) or any(not isinstance(ref, str) or ref not in fact_ids for ref in refs):
                raise StageError([{"campo": f"segmentos[{index}].fact_ids", "problema": "use only fact-... IDs from the research"}])
            if tone and allowed_tones and tone not in allowed_tones:
                raise StageError([{"campo": f"segmentos[{index}].tone", "problema": "tone is outside the narrative contract"}])
            row = {"id": segment_id, "text": text, "tone": tone, "intensity": intensity,
                   "delivery_note": clean(segment.get("delivery_note", ""), f"segmentos[{index}].delivery_note", max_len=240),
                   "chapter": clean(segment.get("chapter", ""), f"segmentos[{index}].chapter", max_len=120),
                   "fact_ids": refs,
                   "visual_intent": clean(segment.get("visual_intent", ""), f"segmentos[{index}].visual_intent", max_len=300)}
            if segment.get("act") is not None:
                row["act"] = clean(segment["act"], f"segmentos[{index}].act", max_len=80)
            if segment.get("on_screen_question") is not None:
                row["on_screen_question"] = clean(segment["on_screen_question"], f"segmentos[{index}].on_screen_question", max_len=180)
            rows.append(row)
        script = json.loads(script_path.read_text(encoding="utf-8"))
        script.update(segments=rows, voice=voice, language="es")
        research_path.write_text(json.dumps(research, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        errors = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
        if errors:
            raise StageError([{"campo": "guion", "problema": _public_validation_error(error)} for error in errors])
    except Exception:
        for path, data in backup.items():
            path.write_bytes(data)
        raise
    return await flow.start_audio(producer, rec)


async def audio(producer, production_id: str) -> None:
    from src.core.explainer.native_production import command
    from src.core.explainer.producer import _script_hash, _write_phase, host_timeout_seconds
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    profile = _voice_profile()
    choices, default = _voice_choices()
    voice = rec.get("voice") or default
    if voice not in {row["id"] for row in choices}:
        raise ValueError("The saved voice is no longer available")
    profile["voice"]["voice"] = voice
    profile["voice"].pop("choices", None)
    voice_file = root / "work" / "voice.json"
    voice_file.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    digest, tools = _script_hash(root), _kit_dir() / "tools"
    await command([sys.executable, tools / "narrate.py", root / "assets/script.json", root / "assets/song",
                   "--design", voice_file, "--voice", voice,
                   "--model", (profile["voice"].get("models") or ["gemini-3.8-flash-tts"])[0]],
                  log, host_timeout_seconds(rec.get("target_minutes")))
    qc = _read_json(root / "assets" / "song.qc.json", {})
    if qc.get("voice") != voice or float(qc.get("wer_aprox", 1)) > 0.25:
        await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none",
                               phase="guion", agente_msg="The voice failed the script matching check; review names and phrases.")
        return
    _write_phase(root, "voice_ready", digest)
    await command([sys.executable, tools / "transcribe.py", root / "assets/song.mp3",
                   root / "assets/script.json", root / "assets/lyrics.json"],
                  log, host_timeout_seconds(rec.get("target_minutes")))
    if not (root / "assets" / "lyrics.json").is_file():
        raise ValueError("The transcript was not created")
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")


def _kit_dir() -> Path:
    from src.core.explainer.producer import KIT_DIR
    return KIT_DIR

"""Existing script validation and voice preparation for Atlas in Motion."""

from __future__ import annotations

import math
import re
from pathlib import Path
from src.core.agente import flow
from src.core.agente.designs import docs
from src.core.agente.flow import StageError
from src.core.agente.flow import clean
from src.core.agente.flow import root_of
from .config import _read_json, _write_json
from .research import _FACT_ID, _available_claim_ids


_ID = re.compile(r"^s\d{2}$")


_MAX_ERRORS = 30


def _story_contract(rec: dict) -> dict:
    if not rec.get("narrative_id"):
        return {}
    from src.core.explainer import narrative
    from src.core.explainer.narrative.prompts import script_level_rules
    story = narrative.get_service().get(rec["narrative_id"])
    if story is None:
        raise StageError([{"campo": "guion", "problema": "the selected narrative is no longer available"}])
    acts = [{
        "id": act.id,
        "funcion": act.function,
        "intensidad": act.intensity,
        "reglas": [rule for rule in act.rules if not docs.INTERNAL.search(rule)],
        "tonos": story.voice.allowed_tones.get(act.id, []),
    } for act in story.spoken_acts]
    question = None
    if story.question:
        question = {
            "acto": story.question.act,
            "max_palabras": story.question.screen_max_words,
            "tono": story.question.tone,
            "campo": "on_screen_question",
            "regla": "una pregunta breve terminada en ? en el último segmento del acto indicado",
        }
    return {
        "actos": acts,
        "actos_obligatorios": story.checks.required_acts,
        "orden_de_actos": story.checks.order,
        "intensidad_apertura": story.checks.opening_intensity,
        "pregunta_en_pantalla": question,
        "reglas_del_guion": [rule for rule in script_level_rules(story, rec.get("title_level")) if not docs.INTERNAL.search(rule)],
    }


def _tone_is_allowed(tone: str, act: dict) -> bool:
    """Empty tone lists mean the narrative does not constrain that act's tone."""
    allowed = act.get("tonos") or []
    return not allowed or tone in allowed


async def deliver_script(producer, rec: dict, segments: list[dict], publication=None) -> dict:
    if not isinstance(segments, list) or not segments:
        raise StageError([{"campo": "segmentos", "problema": "submit a list of segments"}])
    if len(segments) > 150:
        raise StageError([{"campo": "segmentos", "problema": "the script exceeds 150 segments"}])
    root = root_of(producer, rec)
    script_path = root / "assets/script.json"
    old = script_path.read_bytes()
    script = _read_json(script_path, {})
    story = _story_contract(rec)
    acts = {row["id"]: row for row in story.get("actos", [])}
    rows, seen = [], set()
    errors = []
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict):
            errors.append({"campo": f"segmentos[{index}]", "problema": "invalid segment"})
            continue
        ident = segment.get("id")
        if not isinstance(ident, str) or not _ID.fullmatch(ident) or ident in seen:
            errors.append({"campo": f"segmentos[{index}].id", "problema": "use unique IDs s01, s02… in order"})
            continue
        seen.add(ident)
        text = clean(segment.get("text", ""), f"segmentos[{index}].text", max_len=2500)
        tone = clean(segment.get("tone", ""), f"segmentos[{index}].tone", max_len=60)
        if not text:
            errors.append({"campo": f"segmentos[{index}].text", "problema": "spoken text cannot be empty"})
        if not tone:
            errors.append({"campo": f"segmentos[{index}].tone", "problema": "each segment needs a tone"})
        row = {"id": ident, "text": text, "tone": tone}
        if segment.get("on_screen_question") is not None:
            row["on_screen_question"] = clean(segment["on_screen_question"], f"segmentos[{index}].on_screen_question", max_len=120)
        if acts:
            act = segment.get("act")
            if act not in acts:
                errors.append({"campo": f"segmentos[{index}].act", "problema": "select an act from the narrative contract"})
            else:
                row["act"] = act
                if not _tone_is_allowed(tone, acts[act]):
                    errors.append({"campo": f"segmentos[{index}].tone", "problema": "the tone is not allowed for this act"})
            intensity = segment.get("intensity")
            if isinstance(intensity, bool) or not isinstance(intensity, (int, float)) or not math.isfinite(intensity) or not 0 <= intensity <= 1:
                errors.append({"campo": f"segmentos[{index}].intensity", "problema": "must be a number between 0 and 1"})
            else:
                row["intensity"] = intensity
        elif segment.get("act") is not None:
            row["act"] = clean(segment["act"], f"segmentos[{index}].act", max_len=80)
        if segment.get("intensity") is not None and "intensity" not in row:
            value = segment["intensity"]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                errors.append({"campo": f"segmentos[{index}].intensity", "problema": "must be a number between 0 and 1"})
            else:
                row["intensity"] = value
        if segment.get("delivery_note"):
            row["delivery_note"] = clean(segment["delivery_note"], f"segmentos[{index}].delivery_note", max_len=200)
        if segment.get("claim_ids") is not None:
            claims = segment["claim_ids"]
            if not isinstance(claims, list) or len(claims) > 20 or any(not isinstance(item, str) or not _FACT_ID.fullmatch(item) for item in claims):
                errors.append({"campo": f"segmentos[{index}].claim_ids", "problema": "use fact identifiers from the ledger"})
            elif len(claims) != len(set(claims)):
                errors.append({"campo": f"segmentos[{index}].claim_ids", "problema": "do not repeat fact identifiers"})
            else:
                available_claims = _available_claim_ids(root)
                unknown = sorted(set(claims) - available_claims)
                if unknown:
                    errors.append({"campo": f"segmentos[{index}].claim_ids", "problema": f"not found in the research ledger: {', '.join(unknown[:8])}"})
                else:
                    row["claim_ids"] = claims
        if segment.get("loop") in {"abre", "cierra", "ninguno"}:
            row["loop"] = segment["loop"]
        rows.append(row)
    expected_ids = [f"s{i:02d}" for i in range(1, len(rows) + 1)]
    if [row.get("id") for row in rows] != expected_ids:
        errors.append({"campo": "segmentos", "problema": "order the IDs consecutively starting at s01"})
    if errors:
        raise StageError(errors[:_MAX_ERRORS])
    script["segments"] = rows
    script.setdefault("escena", {})["estilo"] = rec.get("estilo")
    try:
        _write_json(script_path, script)
        from src.core.explainer.producer import _validate_script
        problems = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
        if problems:
            raise StageError([{"campo": "guion", "problema": _public_problem(problem)} for problem in problems[:_MAX_ERRORS]])
    except Exception:
        script_path.write_bytes(old)
        raise
    return await flow.start_audio(producer, rec)


async def audio(producer, production_id: str) -> None:
    from src.core.explainer.producer import _read_phase, _script_hash, _write_phase
    rec = producer.get(production_id)
    root, log_path = root_of(producer, rec), Path(rec["log_path"])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    digest = _script_hash(root)
    marker = _read_phase(root)
    has_verified_voice = (
        marker.get("phase") in {"voice_ready", "storyboard"}
        and marker.get("script_sha256") == digest
        and (root / "assets/song.mp3").is_file()
    )
    if not has_verified_voice:
        await producer._host_step(rec, root, log_path, "voice")
    if not (root / "assets/song.mp3").is_file() or _script_hash(root) != digest:
        raise ValueError("la voz no corresponde al guion")
    qc = _read_json(root / "work/narration.qc.json", {})
    wer = qc.get("wer_aprox")
    if isinstance(wer, bool) or not isinstance(wer, (int, float)) or not math.isfinite(wer) or wer > 0.25:
        await _return_to_script(producer, production_id, "The voice does not match the script closely enough; correct names or phrases and resubmit it.")
        return
    _write_phase(root, "voice_ready", digest)
    await producer._update(production_id, phase="transcribe")
    await producer._host_step(rec, root, log_path, "transcribe")
    if not (root / "assets/lyrics.json").is_file() or _script_hash(root) != digest:
        raise ValueError("la transcripción no corresponde al guion")
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")


async def _return_to_script(producer, production_id: str, message: str) -> None:
    await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none",
                           phase="guion", agente_msg=message)


def _public_problem(message: str) -> str:
    if docs.INTERNAL.search(message):
        return "the script does not satisfy the design's narrative or duration contract"
    return re.sub(r"\s+", " ", message).strip()[:260]

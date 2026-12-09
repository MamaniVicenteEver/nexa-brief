import json
from importlib import import_module
from types import SimpleNamespace

import pytest
from src.core.agente.designs import cara_a_cara
from src.core.agente.flow import StageError
from src.core.explainer import native_production
from src.core.explainer.producer import _script_hash, _write_phase


def test_act_optional_only_without_narrative(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "script.json").write_text(json.dumps({"segments": []}))
    segment = {"id": "s01", "text": "An explanatory segment for the narration.", "tone": "calm", "intensity": 0.5}
    script = cara_a_cara._apply_script(tmp_path, {"narrative_id": None}, [segment], {}, [])
    assert "act" not in script["segments"][0]
    with pytest.raises(StageError):
        cara_a_cara._apply_script(tmp_path, {"narrative_id": "narrative"}, [segment], {}, [])


def test_transcription_status_is_distinct_from_voice():
    from src.core.agente import flow
    record = {"agente_stage": "escenas", "agente_wait": "input", "agente_audio": "running"}
    assert flow.public_status(record)["etapa"] == "voz"
    record["phase"] = "transcribe"
    assert flow.public_status(record)["etapa"] == "transcripcion"


async def test_audio_retry_reuses_verified_voice(tmp_path, monkeypatch):
    module = import_module("src.designs.nodeactualidad.cara-a-cara.adapter.script")
    root = tmp_path / "video"
    (root / "assets").mkdir(parents=True)
    (root / "work").mkdir()
    (root / "assets/script.json").write_text('{"segments":[{"id":"a","text":"A voice checkpoint."}]}')
    (root / "assets/song.mp3").write_bytes(b"verified voice")
    (root / "work/voice-design.json").write_text(json.dumps({
        "voice": {"voice": "Charon", "models": ["gemini-3.8-flash-tts"],
                  "base": "Español latinoamericano, directo y natural.", "lead": 0.2, "tail": 0.5},
    }))
    _write_phase(root, "voice_ready", _script_hash(root))
    record = {"production_id": "production", "video_id": root.name, "log_path": str(tmp_path / "voice.log")}
    changes = []
    commands = []

    async def update(_, **fields):
        changes.append(fields)

    async def run(args, *_):
        commands.append(args[1].name)
        (root / "assets/lyrics.json").write_text("{}")

    producer = SimpleNamespace(get=lambda _: record, _root=lambda _: tmp_path, _update=update)
    monkeypatch.setattr(module, "_identity", lambda _: {"voz": {"nombre": "Charon"}})
    monkeypatch.setattr(module.cc, "_audio_duration", lambda _: 180)
    monkeypatch.setattr(native_production, "command", run)
    await module.audio(producer, "production")
    assert commands == ["transcribe.py"]
    assert changes == [{"phase": "transcribe"}, {"agente_audio": "ready", "phase": "medios"}]

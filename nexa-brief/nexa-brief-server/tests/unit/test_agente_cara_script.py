import json
import pytest
from src.core.agente.designs import cara_a_cara
from src.core.agente.flow import StageError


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

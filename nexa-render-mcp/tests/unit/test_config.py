import json

import pytest

from nexa_render_mcp.config import load_settings


def test_settings_use_english_names_and_read_legacy_limit_keys(tmp_path, monkeypatch):
    limit_file = tmp_path / "limits.json"
    limit_file.write_text(json.dumps({
        "videos_por_dia": 4,
        "trabajos_simultaneos": 2,
        "llamadas_por_minuto": 30,
    }), encoding="utf-8")
    monkeypatch.setenv("LIMITS_FILE", str(limit_file))

    settings = load_settings()

    assert settings.daily_video_limit == 4
    assert settings.concurrent_job_limit == 2
    assert settings.requests_per_minute == 30


def test_settings_read_english_limit_keys(tmp_path, monkeypatch):
    limit_file = tmp_path / "limits.json"
    limit_file.write_text(json.dumps({"daily_video_limit": 4, "concurrent_job_limit": 2,
                                      "requests_per_minute": 30}), encoding="utf-8")
    monkeypatch.setenv("LIMITS_FILE", str(limit_file))
    settings = load_settings()
    assert (settings.daily_video_limit, settings.concurrent_job_limit, settings.requests_per_minute) == (4, 2, 30)


def test_settings_reject_conflicting_aliases(tmp_path, monkeypatch):
    limit_file = tmp_path / "limits.json"
    limit_file.write_text(json.dumps({"daily_video_limit": 4, "videos_por_dia": 5}), encoding="utf-8")
    monkeypatch.setenv("LIMITS_FILE", str(limit_file))
    with pytest.raises(ValueError, match="Conflicting values"):
        load_settings()

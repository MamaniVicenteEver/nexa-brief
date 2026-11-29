from nexa_render_mcp.tools.v2 import _translate_job_response


def test_media_results_use_english_fields_and_keep_unknown_extensions():
    result = _translate_job_response({"guardadas": ["photo-1"], "clips_guardados": [],
        "total_imagenes": 1, "total_clips": 0, "rechazadas": [], "etapa": "escenas"}, "job_test")
    assert result["saved_images"] == ["photo-1"]
    assert result["saved_clips"] == [] and result["total_images"] == 1
    assert result["total_clips"] == 0 and result["rejected"] == []
    assert "backend_extensions" not in result
    nested = _translate_job_response({"resultado_medios": {"guardadas": ["photo-1"],
        "rechazadas": [], "custom": 3}}, "job_test")
    assert nested["media_result"]["saved_images"] == ["photo-1"]
    assert nested["media_result"]["backend_extensions"] == {"custom": 3}


def test_shot_progress_uses_english_fields_without_touching_content():
    result = _translate_job_response({"escenas": [{"n": 1, "segundo": 6.0,
        "titular": "La Luna cambia", "pose": "explain"}]}, "job_test",
        field_overrides={"escenas": "progress"})
    assert result["progress"] == [{"number": 1, "time_seconds": 6.0,
                                    "headline": "La Luna cambia", "pose": "explain"}]


def test_voice_progress_is_not_mistaken_for_a_voice_id():
    result = _translate_job_response({"etapa": "medios", "voz": "en proceso"}, "job_test")
    assert result["voice_status"] == "processing" and "voice_id" not in result


def test_duration_and_library_location_use_english_names():
    from nexa_render_mcp.tools.v2 import _duration_info
    assert _duration_info({"prueba_corta_min": [2, 2], "normal_min": [5, 30]}) == {
        "short_test_minutes": [2, 2], "standard_minutes": [5, 30]}
    assert _duration_info({"fija_s": [120, 200], "nota": "Design limit"}) == {
        "fixed_seconds": [120, 200], "note": "Design limit"}
    assert _translate_job_response({"ubicacion": "Biblioteca"}, "job_test")["location"] == "Library"

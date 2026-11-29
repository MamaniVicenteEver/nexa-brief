"""Tests for paths, engines, and traces that must not reach clients."""
import pytest

from nexa_render_mcp.security.leak_scan import leaks


@pytest.mark.parametrize(
    "text",
    [
        "ruta: /home/alfred/proyectos/video.mp4",
        "salida en /Users/operador/render.mp4",
        "carpeta productions/nodemotion/abc",
    ],
)
def test_detects_paths(text):
    assert leaks(text)


@pytest.mark.parametrize("engine", ["ffmpeg", "FFmpeg", "playwright", "whisper", "claude", "codex"])
def test_detects_engine_names(engine):
    assert leaks(f"motor usado: {engine}")


@pytest.mark.parametrize(
    "text",
    [
        "Traceback (most recent call last):",
        'File "/opt/app/worker.py", line 3',
        "error en kit.py",
        "copia desde assets/logo.png",
    ],
)
def test_detects_traces_and_internal_folders(text):
    assert leaks(text)


def test_clean_response_has_no_leaks():
    assert leaks('{"job_id": "job_0123456789", "estado": "processing"}') == []

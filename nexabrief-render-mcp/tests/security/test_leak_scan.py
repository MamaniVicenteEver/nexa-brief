"""Pruebas de security/leak_scan.py: detecta rutas, motores y trazas que no deben salir al cliente."""
import pytest

from nexabrief_render_mcp.security.leak_scan import leaks


@pytest.mark.parametrize(
    "texto",
    [
        "ruta: /home/alfred/proyectos/video.mp4",
        "salida en /Users/operador/render.mp4",
        "carpeta productions/nodemotion/abc",
    ],
)
def test_detecta_rutas(texto):
    assert leaks(texto)


@pytest.mark.parametrize("motor", ["ffmpeg", "FFmpeg", "playwright", "whisper", "claude", "codex"])
def test_detecta_nombres_de_motores(motor):
    assert leaks(f"motor usado: {motor}")


@pytest.mark.parametrize(
    "texto",
    [
        "Traceback (most recent call last):",
        'File "/opt/app/worker.py", line 3',
        "error en kit.py",
        "copia desde assets/logo.png",
    ],
)
def test_detecta_trazas_y_carpetas_internas(texto):
    assert leaks(texto)


def test_respuesta_limpia_no_tiene_fugas():
    assert leaks('{"job_id": "job_0123456789", "estado": "processing"}') == []

"""Pruebas de security/rate_limit.py: limite de llamadas por usuario en ventana de un minuto."""
from types import SimpleNamespace

import pytest

from nexabrief_render_mcp.security import rate_limit
from nexabrief_render_mcp.security.rate_limit import RateLimiter


@pytest.fixture
def reloj(monkeypatch):
    """Reemplaza time.monotonic dentro de rate_limit; el tiempo solo avanza cuando el test lo indica."""
    estado = {"t": 1000.0}
    monkeypatch.setattr(rate_limit, "time", SimpleNamespace(monotonic=lambda: estado["t"]))
    return estado


pytestmark = pytest.mark.usefixtures("reloj")


def test_permite_hasta_n_llamadas_y_bloquea_la_siguiente():
    limitador = RateLimiter(per_minute=3)

    assert [limitador.allow("ana") for _ in range(3)] == [True, True, True]
    assert limitador.allow("ana") is False


def test_usuarios_independientes():
    limitador = RateLimiter(per_minute=2)

    assert [limitador.allow("ana") for _ in range(2)] == [True, True]
    assert limitador.allow("ana") is False
    assert [limitador.allow("bob") for _ in range(2)] == [True, True]
    assert limitador.allow("bob") is False


def test_vuelve_a_permitir_tras_un_minuto(reloj):
    limitador = RateLimiter(per_minute=2)
    assert limitador.allow("ana") is True
    assert limitador.allow("ana") is True
    assert limitador.allow("ana") is False

    reloj["t"] += 30
    assert limitador.allow("ana") is False  # todavia dentro de la ventana

    reloj["t"] += 31  # 61 s desde los primeros intentos
    assert limitador.allow("ana") is True


def test_ventana_deslizante_libera_un_cupo_a_la_vez(reloj):
    limitador = RateLimiter(per_minute=2)
    assert limitador.allow("ana") is True  # t=1000
    reloj["t"] = 1030
    assert limitador.allow("ana") is True  # t=1030
    assert limitador.allow("ana") is False  # ventana llena

    reloj["t"] = 1061  # expira solo la llamada de t=1000
    assert limitador.allow("ana") is True
    assert limitador.allow("ana") is False  # 1030 y 1061 siguen dentro de la ventana

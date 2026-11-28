"""Pruebas de security/error_mask.py: al cliente solo llega un codigo fijo, sin detalle interno."""
import json
import logging
import re

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from nexabrief_render_mcp.security.error_mask import CODES, ApiError, masked


@masked
async def _falla_api(codigo, fields=None):
    raise ApiError(codigo, fields)


@masked
async def _falla_generica():
    raise RuntimeError("/home/x/secreto.py")


@masked
async def _responde(valor):
    return valor


def _cuerpo(exc_info) -> dict:
    return json.loads(str(exc_info.value))


async def test_api_error_se_convierte_en_tool_error_con_campos_publicos():
    with pytest.raises(ToolError) as exc_info:
        await _falla_api("ERR_NOT_FOUND")

    cuerpo = _cuerpo(exc_info)
    assert cuerpo["codigo"] == "ERR_NOT_FOUND"
    assert cuerpo["mensaje"] == CODES["ERR_NOT_FOUND"]
    assert re.fullmatch(r"c_[0-9a-f]{6}", cuerpo["correlation_id"])
    assert set(cuerpo) == {"codigo", "mensaje", "correlation_id"}


async def test_campos_de_api_error_aparecen_en_la_respuesta():
    campos = [{"campo": "diseno", "motivo": "formato invalido"}]

    with pytest.raises(ToolError) as exc_info:
        await _falla_api("ERR_INVALID_INPUT", fields=campos)

    assert _cuerpo(exc_info)["campos"] == campos


async def test_excepcion_cualquiera_se_enmascara_como_err_unavailable(caplog):
    with caplog.at_level(logging.ERROR, logger="nexabrief_render_mcp"):
        with pytest.raises(ToolError) as exc_info:
            await _falla_generica()

    texto = str(exc_info.value)
    cuerpo = json.loads(texto)
    assert cuerpo["codigo"] == "ERR_UNAVAILABLE"
    assert cuerpo["mensaje"] == CODES["ERR_UNAVAILABLE"]
    assert "secreto" not in texto
    assert "/home/x" not in texto
    # El detalle real queda en el log privado, ligado al mismo correlation_id.
    assert cuerpo["correlation_id"] in caplog.text
    assert "secreto" in caplog.text


async def test_codigo_desconocido_cae_en_err_unavailable():
    assert ApiError("ERR_INVENTADO").code == "ERR_UNAVAILABLE"

    with pytest.raises(ToolError) as exc_info:
        await _falla_api("ERR_INVENTADO")

    assert _cuerpo(exc_info)["codigo"] == "ERR_UNAVAILABLE"


async def test_funcion_exitosa_devuelve_su_resultado_intacto():
    assert await _responde({"job_id": "job_0123456789"}) == {"job_id": "job_0123456789"}

"""Tests for masking internal details from client-facing errors."""
import json
import logging
import re

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.security.error_mask import CODES, ApiError, masked


@masked
async def _raise_api_error(code, fields=None):
    raise ApiError(code, fields)


@masked
async def _raise_generic_error():
    raise RuntimeError("/home/x/secreto.py")


@masked
async def _return_value(value):
    return value


def _error_body(exc_info) -> dict:
    return json.loads(str(exc_info.value))


async def test_api_error_becomes_tool_error_with_public_fields():
    with pytest.raises(ToolError) as exc_info:
        await _raise_api_error("ERR_NOT_FOUND")

    body = _error_body(exc_info)
    assert body["codigo"] == "ERR_NOT_FOUND"
    assert body["mensaje"] == CODES["ERR_NOT_FOUND"]
    assert re.fullmatch(r"c_[0-9a-f]{6}", body["correlation_id"])
    assert set(body) == {"codigo", "mensaje", "correlation_id"}


async def test_api_error_fields_are_included_in_response():
    fields = [{"campo": "diseno", "motivo": "formato invalido"}]

    with pytest.raises(ToolError) as exc_info:
        await _raise_api_error("ERR_INVALID_INPUT", fields=fields)

    assert _error_body(exc_info)["campos"] == fields


async def test_any_exception_is_masked_as_err_unavailable(caplog):
    with caplog.at_level(logging.ERROR, logger="nexa_render_mcp"):
        with pytest.raises(ToolError) as exc_info:
            await _raise_generic_error()

    error_text = str(exc_info.value)
    body = json.loads(error_text)
    assert body["codigo"] == "ERR_UNAVAILABLE"
    assert body["mensaje"] == CODES["ERR_UNAVAILABLE"]
    assert "secreto" not in error_text
    assert "/home/x" not in error_text
    # The full detail stays in the private log, linked to the same correlation_id.
    assert body["correlation_id"] in caplog.text
    assert "secreto" in caplog.text


async def test_unknown_code_falls_back_to_err_unavailable():
    assert ApiError("ERR_INVENTADO").code == "ERR_UNAVAILABLE"

    with pytest.raises(ToolError) as exc_info:
        await _raise_api_error("ERR_INVENTADO")

    assert _error_body(exc_info)["codigo"] == "ERR_UNAVAILABLE"


async def test_successful_function_returns_its_value_unchanged():
    assert await _return_value({"job_id": "job_0123456789"}) == {"job_id": "job_0123456789"}

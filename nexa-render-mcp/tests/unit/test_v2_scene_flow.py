"""The English MCP scene boundary selects the contract of the owned job."""
import json
from types import SimpleNamespace

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.security.error_mask import ApiError
from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import v2


async def _call(mcp, name, arguments):
    result = await mcp.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.mark.asyncio
@pytest.mark.parametrize(("design", "public", "native"), [
    ("sandbox-a476d9552a6cf43f01c78eb8", {"places": {}, "segments": []}, {"lugares": {}, "segmentos": []}),
    ("atlas-en-movimiento", {"segments": [{"id": "s01", "plan": {"text": {"headline": "Title"}}}]},
     {"segmentos": [{"id": "s01", "plan": {"texto": {"titular": "Title"}}}]}),
    ("atlas-cinematico", {"segments": [{"id": "s01", "pieces": [{"component": "atlas.flag", "anchor": "@flag", "parameters": {"src": {"flag": "US"}}}]}]},
     {"segmentos": [{"id": "s01", "piezas": [{"componente": "atlas.flag", "ancla": "@flag", "parametros": {"src": {"bandera": "US"}}}]}]}),
    ("mapas-satelitales", {"segments": [{"id": "s01", "camera": [{"anchor": "@here", "fields": {"focus": ["A"]}}]}]},
     {"segmentos": [{"id": "s01", "camara": [{"ancla": "@here", "campos": {"focus": ["A"]}}]}]}),
    ("rough", {"shots": [{"type": "rough.photo", "anchor": "word", "parameters": {"src": "image-id"}}]},
     {"planos": [{"tipo": "rough.photo", "ancla": "word", "parametros": {"src": "image-id"}}]}),
    ("cara-a-cara", {"subjects": [{"id": "a", "title": "A", "media_id": "image-id"}], "shots": [], "supporting_media": []},
     {"sujetos": [{"id": "a", "titulo": "A", "medio": "image-id"}], "planos": [], "apoyos": []}),
])
async def test_each_design_uses_its_own_scene_contract(tmp_path, design, public, native):
    store = Store(tmp_path / "mcp.db")
    job = store.new_job("owner", "backend-id")
    delivered = []

    async def backend(method, path, body=None):
        if (method, path) == ("GET", "/jobs/backend-id/instrucciones"):
            return {"_design_key": design, "etapa": "escenas", "limites": {}}
        if (method, path) == ("POST", "/jobs/backend-id/escenas"):
            delivered.append(body)
            return {"estado": "processing"}
        raise AssertionError((method, path))

    ctx = SimpleNamespace(user=lambda _: "owner", store=store, backend=SimpleNamespace(json=backend))
    server = FastMCP("scene-boundary")
    v2.register(server, ctx)
    instructions = await _call(server, "v2_get_stage_instructions", {"job_id": job})
    assert instructions["stage"] == "scenes" and "_design_key" not in instructions
    await _call(server, "v2_submit_scenes", {"job_id": job, "scenes": public})
    assert delivered == [native]


@pytest.mark.asyncio
async def test_scene_field_collision_is_rejected_before_backend_write(tmp_path):
    store = Store(tmp_path / "mcp.db")
    job = store.new_job("owner", "backend-id")
    methods = []

    async def backend(method, path, body=None):
        methods.append(method)
        return {"_design_key": "atlas-en-movimiento", "etapa": "escenas"}

    ctx = SimpleNamespace(user=lambda _: "owner", store=store, backend=SimpleNamespace(json=backend))
    server = FastMCP("scene-boundary")
    v2.register(server, ctx)
    with pytest.raises(ToolError) as caught:
        await server.call_tool("v2_submit_scenes", {"job_id": job, "scenes": {"places": {}, "lugares": {}}})
    assert "ERR_INVALID_INPUT" in str(caught.value)
    assert methods == ["GET"]


@pytest.mark.asyncio
async def test_scene_validation_errors_use_design_paths_without_renaming_native_parameters(tmp_path):
    store = Store(tmp_path / "mcp.db")
    job = store.new_job("owner", "backend-id")

    async def backend(method, path, body=None):
        if method == "GET":
            return {"_design_key": "atlas-cinematico", "etapa": "escenas"}
        raise ApiError("ERR_INVALID_INPUT", [{"campo": "segmentos[0].piezas[0].parametros.titulo",
                                               "problema": "invalid native parameter"}])

    ctx = SimpleNamespace(user=lambda _: "owner", store=store, backend=SimpleNamespace(json=backend))
    server = FastMCP("scene-boundary")
    v2.register(server, ctx)
    with pytest.raises(ToolError) as caught:
        await server.call_tool("v2_submit_scenes", {"job_id": job, "scenes": {"segments": []}})
    message = str(caught.value)
    error = json.loads(message[message.index("{"):])
    assert error["fields"] == [{"field": "segments[0].pieces[0].parameters.titulo", "issue": "invalid native parameter"}]


@pytest.mark.asyncio
async def test_scene_result_errors_preserve_native_parameter_paths(tmp_path):
    store = Store(tmp_path / "mcp.db")
    job = store.new_job("owner", "backend-id")

    async def backend(method, path, body=None):
        if method == "GET":
            return {"_design_key": "atlas-cinematico", "etapa": "escenas"}
        return {"estado": "needs_input", "errores": [{"campo": "segmentos[0].piezas[0].parametros.titulo",
                                                        "problema": "invalid native parameter"}]}

    server = FastMCP("scene-boundary")
    v2.register(server, SimpleNamespace(user=lambda _: "owner", store=store, backend=SimpleNamespace(json=backend)))
    result = await _call(server, "v2_submit_scenes", {"job_id": job, "scenes": {"segments": []}})
    assert result["errors"] == [{"field": "segments[0].pieces[0].parameters.titulo", "issue": "invalid native parameter"}]

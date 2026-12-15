import json
from types import SimpleNamespace

import httpx
import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.gateway.backend_client import Backend, VISUAL_CATEGORY_PATH
from nexa_render_mcp.security.error_mask import ApiError
from nexa_render_mcp.security.leak_scan import leaks
from nexa_render_mcp.tools import visual_identity

SCHEMA = "nexa.visual-identity/1"


async def call(mcp, args):
    result = await mcp.call_tool("v2_get_visual_identity", args)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.fixture
def setup(monkeypatch):
    token = SimpleNamespace(scopes=["video:read", "image:read"])
    monkeypatch.setattr(visual_identity, "get_access_token", lambda: token)
    calls = []
    video = {"id": "rough", "tipo": "video"}
    image = {"id": "image-nodetech-rough", "tipo": "image_post"}
    atlas = {"id": "atlas-en-movimiento", "tipo": "video"}

    async def backend(method, path, params):
        calls.append((method, path, params))
        params = params or {}
        if path.endswith("/node_tech/rough") or path.endswith("/node_tech/image-nodetech-rough"):
            result = {"plantilla": {**(image if path.endswith(image["id"]) else video),
                                    "ficha_fuente": "templates/_tools/explainer-kit/designs/rough/DESIGN.md"},
                      "disenos": [{"id": "rough", "identidad": {"paleta": {"acento": "#c8ff2e"},
                                                                   "fuentes": ["designs/nodetech/design.json"]}}],
                      "componentes": [{"id": "rough.flow", "fuente": "/home/alfred/video.json"}],
                      "componentes_estado": "disponible"}
        else:
            groups = [{"id": "node_tech", "plantillas": [video, image]},
                      {"id": "node_atlas", "plantillas": [atlas]}]
            wanted = params.get("plantillas")
            if wanted:
                groups = [{**group, "plantillas": [{"plantilla": row} for row in group["plantillas"]
                                                     if row["id"] in wanted]} for group in groups]
            if path.endswith("/node_tech"):
                result = {"categoria": {"id": "node_tech"}, "plantillas": groups[0]["plantillas"]}
            else:
                result = {"categorias": groups}
        return {"schema": SCHEMA, **result}

    ctx = SimpleNamespace(user=lambda _: "fixture", backend=SimpleNamespace(json=backend))
    mcp = FastMCP("visual-identity-test")
    visual_identity.register(mcp, ctx)
    return mcp, token, calls


@pytest.mark.asyncio
async def test_single_category_and_combined_lists(setup):
    mcp, _, calls = setup
    assert len((await call(mcp, {}))["categorias"]) == 2
    assert (await call(mcp, {"category_id": "node_tech"}))["categoria"]["id"] == "node_tech"
    rows = await call(mcp, {"category_ids": ["node_tech", "node_atlas"],
                            "template_ids": ["rough", "atlas-en-movimiento"]})
    assert [group["plantillas"][0]["plantilla"]["id"] for group in rows["categorias"]] == ["rough", "atlas-en-movimiento"]
    assert calls == [("GET", VISUAL_CATEGORY_PATH + "/", None),
                     ("GET", VISUAL_CATEGORY_PATH + "/node_tech", {"detalle": True}),
                     ("GET", VISUAL_CATEGORY_PATH + "/", {"categorias": ["node_tech", "node_atlas"],
                                                            "plantillas": ["rough", "atlas-en-movimiento"]})]


@pytest.mark.asyncio
async def test_category_detail_is_automatic_and_can_be_disabled(setup):
    mcp, _, calls = setup
    await call(mcp, {"category_ids": ["node_tech", "node_atlas"]})
    await call(mcp, {"category_id": "node_tech", "detail": False})
    assert calls == [
        ("GET", VISUAL_CATEGORY_PATH + "/", {"detalle": True, "categorias": ["node_tech", "node_atlas"]}),
        ("GET", VISUAL_CATEGORY_PATH + "/node_tech", None),
    ]


@pytest.mark.asyncio
async def test_components_are_omitted_unless_requested_and_paths_are_private(setup):
    mcp, _, calls = setup
    args = {"category_id": "node_tech", "template_id": "rough"}
    default = await call(mcp, args)
    assert "componentes" not in default and "componentes_estado" not in default
    assert default["disenos"][0]["identidad"]["paleta"]["acento"] == "#c8ff2e"
    requested = await call(mcp, {**args, "include_components": True, "format": "16:9"})
    assert requested["componentes"] == [{"id": "rough.flow"}]
    assert not leaks(json.dumps(requested)) and "designs/nodetech" not in json.dumps(requested)
    path = VISUAL_CATEGORY_PATH + "/node_tech/rough"
    assert calls == [("GET", path, None), ("GET", path, {"componentes": True, "formato": "16:9"})]


@pytest.mark.asyncio
async def test_read_scopes_cannot_disclose_other_template_types(setup):
    mcp, token, calls = setup
    token.scopes = ["image:read"]
    result = await call(mcp, {"category_id": "node_tech"})
    assert [row["id"] for row in result["plantillas"]] == ["image-nodetech-rough"]
    with pytest.raises(ToolError, match="ERR_NOT_FOUND"):
        await call(mcp, {"template_ids": ["rough"]})
    token.scopes = ["video:create"]
    with pytest.raises(ToolError, match="ERR_FORBIDDEN"):
        await call(mcp, {})
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_gateway_talks_to_public_identity_path_without_forwarding_private_token():
    backend = Backend(SimpleNamespace(backend_url="http://backend.test"))
    await backend._client.aclose()

    def handle(request):
        assert request.url.path == "/api/v1/visual-identity/categories/"
        assert request.url.params.get_list("plantillas") == ["rough", "atlas-en-movimiento"]
        assert "X-Nexa-Agente" not in request.headers
        return httpx.Response(404, json={"detail": "private error text"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        backend._client = client
        with pytest.raises(ApiError, match="ERR_NOT_FOUND"):
            await backend.json("GET", VISUAL_CATEGORY_PATH + "/", params={"plantillas": ["rough", "atlas-en-movimiento"]})
        for method, path, params in [("POST", VISUAL_CATEGORY_PATH, None),
                                     ("GET", VISUAL_CATEGORY_PATH + "/../jobs", None),
                                     ("GET", VISUAL_CATEGORY_PATH, {"plantillas": ["../rogue"]}),
                                     ("GET", VISUAL_CATEGORY_PATH, {"url": "http://other"})]:
            with pytest.raises(ApiError):
                await backend.json(method, path, params=params)

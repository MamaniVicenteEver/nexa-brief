import json
from types import SimpleNamespace

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import image_posts
from nexa_render_mcp.gateway.backend_client import Backend
from nexa_render_mcp.security.error_mask import ApiError


async def call(mcp, arguments):
    result = await mcp.call_tool("v2_get_catalog", arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    token = SimpleNamespace(scopes=["video:read", "image:read"])
    monkeypatch.setattr(image_posts, "get_access_token", lambda: token)
    video = {"categorias": [{"id": "node_tech", "nombre": "NodeTech", "disenos": [{
        "id": "rough", "nombre": "Prototipo", "descripcion": "Video", "formato": "16:9",
        "requiere_personaje": False, "personajes": [], "estilos": [{"id": "v3", "nombre": "V3"}, {"id": "v2", "nombre": "V2"}],
        "estilo_predeterminado": "v2", "languages": {"status": "declared", "original": "es-419",
          "editions": [{"locale": "en-US", "status": "draft", "mode": "edition"}]},
    }]}]}
    image = {"categories": [{"id": "node_tech", "name": "NodeTech", "designs": [{
        "id": "image-nodetech-rough", "name": "Rough", "state": "development", "formats": ["4:5"],
        "post_types": ["image", "carousel"], "carousel_visual_styles": [{"id": "fotografico", "name": "Rough Editorial", "default": True}],
    }]}]}
    calls = []
    async def backend(method, path, params=None):
        calls.append((method, path, params))
        assert path == "/catalog-unified"
        selected = params["content_type"]
        return {**({"video": video} if selected in {"all", "video"} else {}),
                **({"image_post": image} if selected in {"all", "image_post"} else {})}
    ctx = SimpleNamespace(user=lambda scope: "owner", store=Store(tmp_path / "mcp.db"), backend=SimpleNamespace(json=backend))
    mcp = FastMCP("test")
    image_posts.register(mcp, ctx)
    return mcp, ctx, token, calls


@pytest.mark.asyncio
async def test_unified_catalog_preserves_aliases_languages_and_default(setup):
    mcp, ctx, token, calls = setup
    data = await call(mcp, {})
    assert data["unavailable_content_types"] == []
    video, image = data["content_types"]
    assert calls == [("GET", "/catalog-unified", {"content_type": "all"})]
    assert video["categories"][0]["category_id"] == ctx.store.alias_for("category", "node_tech", "cat")
    design = video["categories"][0]["designs"][0]
    assert design["design_id"] == ctx.store.alias_for("design", "node_tech/rough", "tpl")
    assert design["languages"]["editions"][0]["status"] == "draft"
    assert [s["id"] for s in design["styles"]] == ["v2", "v3"]
    img = image["categories"][0]
    assert img["category_id"] == ctx.store.alias_for("image_category", "node_tech", "icat")
    assert img["designs"][0]["design_id"] == ctx.store.alias_for("image_design", "node_tech/image-nodetech-rough", "ides")
    assert img["designs"][0]["carousel_styles"][0]["id"] == "fotografico"
    filtered = await call(mcp, {"content_type": "video", "category_id": video["categories"][0]["category_id"]})
    assert len(filtered["content_types"]) == 1 and filtered["content_types"][0]["type"] == "video"


@pytest.mark.asyncio
async def test_unified_catalog_respects_partial_permissions(setup):
    mcp, ctx, token, calls = setup
    token.scopes = ["image:read"]
    data = await call(mcp, {})
    assert [item["type"] for item in data["content_types"]] == ["image_post"]
    assert data["unavailable_content_types"] == [{"type": "video", "required_scope": "video:read"}]
    assert calls[0][2] == {"content_type": "image_post"}
    with pytest.raises(ToolError, match="ERR_FORBIDDEN"):
        await call(mcp, {"content_type": "video"})


@pytest.mark.asyncio
async def test_content_types_reports_missing_reads_and_creation_permissions(setup):
    mcp, _, token, _ = setup
    token.scopes = ["video:read", "video:create"]
    result = await mcp.call_tool("v2_list_content_types", {})
    data = result if isinstance(result, dict) else json.loads(result[0].text)
    assert data["content_types"][0]["can_create"] is True
    assert data["unavailable_content_types"] == [{"type": "image_post", "required_scope": "image:read"}]
    token.scopes = ["video:read", "image:read"]
    result = await mcp.call_tool("v2_list_content_types", {})
    data = result if isinstance(result, dict) else json.loads(result[0].text)
    assert len(data["content_types"]) == 2
    assert all(not item["can_create"] and item["create_tool"] is None for item in data["content_types"])


def test_gateway_allows_only_safe_catalog_filter():
    backend = Backend.__new__(Backend)
    backend._check("GET", "/catalog-unified", {"content_type": "video"})
    with pytest.raises(ApiError):
        backend._check("GET", "/catalog-unified", {"content_type": "video", "extra": "x"})
    with pytest.raises(ApiError):
        backend._check("POST", "/catalog-unified")
    with pytest.raises(ApiError):
        backend._check("GET", "/catalog-unified", {"content_type": []})


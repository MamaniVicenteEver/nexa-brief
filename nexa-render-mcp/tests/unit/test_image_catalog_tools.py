import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.security.error_mask import ApiError
from nexa_render_mcp.tools import image_posts


async def call(mcp, name, arguments):
    result = await mcp.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.mark.asyncio
async def test_image_catalog_uses_independent_opaque_aliases(tmp_path, monkeypatch):
    monkeypatch.setattr(image_posts, "get_access_token", lambda: SimpleNamespace(scopes=[
        "video:read", "video:create", "image:read", "image:create",
    ]))
    catalog = {"categories": [{
        "id": "node_tech", "name": "NodeTech", "designs": [{
            "id": "image-nodetech-rough", "name": "Rough", "formats": ["4:5"],
            "state": "development",
        }],
    }]}

    async def get_backend(method, path):
        if path == "/images/catalog":
            return catalog
        assert path == "/images/designs/image-nodetech-rough/stages/research"
        return {"stage": "research", "depends_on": [], "instructions": "Verifica las fuentes."}

    backend = SimpleNamespace(json=AsyncMock(side_effect=get_backend))
    ctx = SimpleNamespace(user=lambda scope: "owner", store=Store(tmp_path / "mcp.db"), backend=backend)
    mcp = FastMCP("test")
    image_posts.register(mcp, ctx)
    content = await call(mcp, "v2_list_content_types", {})
    assert [row["type"] for row in content["content_types"]] == ["video", "image_post"]
    categories = await call(mcp, "v2_list_image_categories", {})
    category_id = categories["categories"][0]["category_id"]
    assert category_id.startswith("icat_")
    result = await call(mcp, "v2_list_image_designs", {"category_id": category_id})
    assert result["designs"][0]["design_id"].startswith("ides_")
    assert result["designs"][0]["name"] == "Rough"
    assert "image-nodetech-rough" not in json.dumps(result)
    instructions = await call(mcp, "v2_get_image_design_instructions", {
        "design_id": result["designs"][0]["design_id"], "stage": "research",
    })
    assert instructions["instructions"] == "Verifica las fuentes."


@pytest.mark.asyncio
async def test_image_job_flow_and_ownership(tmp_path):
    state = {"stage": "research", "completed": []}
    stages = ["research", "copy", "media", "slides", "publication"]
    internal_id = "ijob_" + "a" * 32
    catalog = {"categories": [{"id": "node_tech", "name": "NodeTech", "designs": [{
        "id": "image-nodetech-rough", "name": "Rough", "formats": ["4:5"], "state": "development",
    }]}]}

    async def backend_json(method, path, body=None, **kwargs):
        if path == "/images/catalog":
            return catalog
        if path == "/images/capabilities":
            return {"idempotent_creation": 1}
        if path == "/images/jobs":
            assert kwargs["idempotency_key"]
            return {"job_id": internal_id, "state": "needs_input", "stage": "research"}
        if path.endswith("/instructions"):
            return {"job_id": internal_id, "stage": state["stage"], "instructions": "Completa la etapa.",
                    "schema": {}, "context": {}}
        if "/stages/" in path:
            current = path.rsplit("/", 1)[1]
            assert current == state["stage"]
            state["completed"].append(current)
            index = len(state["completed"])
            state["stage"] = stages[index] if index < len(stages) else None
            return {"state": "needs_input" if state["stage"] else "ready_to_render",
                    "stage": state["stage"], "completed_stages": state["completed"]}
        if path.endswith("/render"):
            return {"state": "rendering"}
        if path == f"/images/jobs/{internal_id}":
            return {"state": "ready_for_review", "assets": [
                {"asset_id": "asset_private", "width": 1080, "height": 1350, "sha256": "a" * 64}
            ]}
        raise AssertionError(path)

    backend = SimpleNamespace(
        json=AsyncMock(side_effect=backend_json),
        request=AsyncMock(return_value=httpx.Response(200, headers={"content-type": "image/jpeg"}, content=b"\xff\xd8test")),
    )
    owner = {"value": "owner"}
    ctx = SimpleNamespace(user=lambda scope: owner["value"], store=Store(tmp_path / "mcp.db"), backend=backend,
                          settings=SimpleNamespace(concurrent_job_limit=0, daily_image_limit=0))
    mcp = FastMCP("test")
    image_posts.register(mcp, ctx)
    category = (await call(mcp, "v2_list_image_categories", {}))["categories"][0]["category_id"]
    design = (await call(mcp, "v2_list_image_designs", {"category_id": category}))["designs"][0]["design_id"]
    created = await call(mcp, "v2_create_image_post", {"category_id": category, "design_id": design,
                                                        "topic": "Una noticia tecnológica"})
    job_id = created["job_id"]
    assert job_id.startswith("ipost_") and internal_id not in json.dumps(created)
    for stage in stages:
        instructions = await call(mcp, "v2_get_image_post_instructions", {"job_id": job_id})
        assert instructions["stage"] == stage
        await call(mcp, "v2_submit_image_post_stage", {"job_id": job_id, "stage": stage, "payload": {}})
    result = await call(mcp, "v2_render_image_post", {"job_id": job_id})
    assert result["state"] == "rendering"
    result = await call(mcp, "v2_get_image_post_status", {"job_id": job_id})
    asset_id = result["assets"][0]["asset_id"]
    assert asset_id.startswith("iasset_") and "asset_private" not in json.dumps(result)
    image = await mcp.call_tool("v2_get_image_post_asset", {"job_id": job_id, "asset_id": asset_id})
    assert image
    owner["value"] = "different-user"
    with pytest.raises(ToolError, match="ERR_NOT_FOUND"):
        await mcp.call_tool("v2_get_image_post_status", {"job_id": job_id})


@pytest.mark.asyncio
async def test_lost_image_creation_response_reuses_key(tmp_path):
    calls = []

    async def backend(method, path, body=None, **kwargs):
        if path == "/images/capabilities":
            return {"idempotent_creation": 1}
        calls.append(kwargs["idempotency_key"])
        if len(calls) == 1:
            raise ApiError("ERR_UNAVAILABLE")
        return {"job_id": "ijob_" + "b" * 32, "state": "needs_input"}

    store = Store(tmp_path / "mcp.db")
    ctx = SimpleNamespace(store=store, backend=SimpleNamespace(json=backend),
                          settings=SimpleNamespace(concurrent_job_limit=0, daily_image_limit=0))
    body = {"category_id": "node_tech", "design_id": "rough", "topic": "Una noticia", "format": "4:5"}
    with pytest.raises(ApiError):
        await image_posts._create(ctx, "owner", body)
    assert store.image_pending_count("owner") == 1
    job_id, _ = await image_posts._create(ctx, "owner", body)
    assert calls[0] == calls[1]
    assert store.image_pending_count("owner") == 0
    assert store.image_job(job_id, "owner")["internal_id"] == "ijob_" + "b" * 32


@pytest.mark.asyncio
async def test_carousel_capability_is_discovered_and_requested(tmp_path):
    catalog = {"categories": [{"id": "node_tech", "name": "NodeTech", "designs": [{
        "id": "image-nodetech-rough", "name": "Rough", "formats": ["4:5"],
        "state": "development", "post_types": ["image", "carousel"],
    }]}]}
    requests = []

    async def backend(method, path, body=None, **kwargs):
        if path == "/images/catalog":
            return catalog
        if path == "/images/capabilities":
            return {"idempotent_creation": 1}
        if path == "/images/jobs":
            requests.append(body)
            return {"job_id": "ijob_" + "c" * 32, "state": "needs_input",
                    "stage": "research", "post_type": "carousel"}
        raise AssertionError(path)

    ctx = SimpleNamespace(user=lambda scope: "owner", store=Store(tmp_path / "mcp.db"),
                          backend=SimpleNamespace(json=backend),
                          settings=SimpleNamespace(concurrent_job_limit=0, daily_image_limit=0))
    mcp = FastMCP("test")
    image_posts.register(mcp, ctx)
    category = (await call(mcp, "v2_list_image_categories", {}))["categories"][0]["category_id"]
    design = (await call(mcp, "v2_list_image_designs", {"category_id": category}))["designs"][0]
    assert "carousel" in design["post_types"]
    created = await call(mcp, "v2_create_image_post", {"category_id": category,
                         "design_id": design["design_id"], "topic": "Regresa el director",
                         "post_type": "carousel"})
    assert requests[0]["post_type"] == "carousel"
    assert created["post_type"] == "carousel"

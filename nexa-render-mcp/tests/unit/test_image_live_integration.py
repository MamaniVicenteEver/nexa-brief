import asyncio
import json
import os
from types import SimpleNamespace

import pytest
from mcp.server.fastmcp import FastMCP

from nexa_render_mcp.gateway.backend_client import Backend
from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import image_posts


async def call(mcp, name, arguments):
    result = await mcp.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.mark.asyncio
@pytest.mark.skipif(not os.environ.get("IMAGE_INTEGRATION_URL"), reason="requires isolated image backend")
async def test_real_mcp_to_backend_creates_reviewable_jpeg(tmp_path):
    token = tmp_path / "token"
    token.write_text("synthetic-integration-token")
    settings = SimpleNamespace(backend_url=os.environ["IMAGE_INTEGRATION_URL"], backend_token_file=token,
                               concurrent_job_limit=0, daily_image_limit=0)
    backend = Backend(settings)
    ctx = SimpleNamespace(user=lambda scope: "synthetic-owner", store=Store(tmp_path / "mcp.db"),
                          backend=backend, settings=settings)
    mcp = FastMCP("test")
    image_posts.register(mcp, ctx)
    try:
        categories = await call(mcp, "v2_list_image_categories", {})
        category = next(item for item in categories["categories"] if item["name"] == "NodeTech")
        designs = await call(mcp, "v2_list_image_designs", {"category_id": category["category_id"]})
        design = next(item for item in designs["designs"] if item["name"] == "Rough")
        job = await call(mcp, "v2_create_image_post", {"category_id": category["category_id"],
                         "design_id": design["design_id"], "topic": "Una noticia de tecnología"})
        job_id = job["job_id"]
        outputs = {
            "research": {"facts": [{"id": "fact_1", "text": "El fabricante anunció 42 modelos nuevos.",
                                     "source_name": "Fuente de prueba", "url": "https://example.org/news",
                                     "locator": "Párrafo 1"}]},
            "copy": {"headline": "Anuncian 42 modelos nuevos", "body": "El fabricante presentó su nueva gama.",
                     "stat": "42", "fact_ids": ["fact_1"]},
            "media": {"assets": []},
            "slides": {"layout": "hero"},
            "publication": {"title": "Presentan 42 modelos", "facebook_caption": "Presentan 42 modelos nuevos.",
                            "instagram_caption": "Presentan 42 modelos nuevos.",
                            "alt_text": "Un dato sobre 42 modelos.", "hashtags": ["#tecnologia"],
                            "fact_ids": ["fact_1"]},
        }
        for stage, payload in outputs.items():
            instruction = await call(mcp, "v2_get_image_post_instructions", {"job_id": job_id})
            assert instruction["stage"] == stage
            assert instruction["schema"]["type"] == "object"
            await call(mcp, "v2_submit_image_post_stage", {"job_id": job_id, "stage": stage, "payload": payload})
        await call(mcp, "v2_render_image_post", {"job_id": job_id})
        for _ in range(100):
            result = await call(mcp, "v2_get_image_post_status", {"job_id": job_id})
            if result["state"] != "rendering":
                break
            await asyncio.sleep(0.1)
        assert result["state"] == "ready_for_review", result
        image = await mcp.call_tool("v2_get_image_post_asset", {
            "job_id": job_id, "asset_id": result["assets"][0]["asset_id"],
        })
        assert image and image[0].mimeType == "image/jpeg"
    finally:
        await backend._client.aclose()

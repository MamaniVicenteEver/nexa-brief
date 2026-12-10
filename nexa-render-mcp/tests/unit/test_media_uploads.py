"""Upload slots for generated images and their forwarding to the media stage."""
import base64
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.store.uploads import UploadError, Uploads, sniff
from nexa_render_mcp.tools import v2

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64


async def call(mcp, name, arguments):
    result = await mcp.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


def test_slot_accepts_one_image_for_its_owner_and_job(tmp_path):
    uploads = Uploads(tmp_path)
    slot = uploads.create("owner", "job_0123456789", 1)[0]
    assert slot["upload_id"].startswith("up_")
    with pytest.raises(UploadError, match="not uploaded"):
        uploads.take("owner", "job_0123456789", slot["upload_id"])
    assert uploads.receive(slot["upload_id"], PNG) == {"upload_id": slot["upload_id"], "bytes": len(PNG), "type": "image/png"}
    with pytest.raises(UploadError, match="already"):
        uploads.receive(slot["upload_id"], PNG)
    assert uploads.take("owner", "job_0123456789", slot["upload_id"]) == PNG
    with pytest.raises(UploadError, match="unknown"):
        uploads.take("other", "job_0123456789", slot["upload_id"])
    with pytest.raises(UploadError, match="unknown"):
        uploads.take("owner", "job_aaaaaaaaaa", slot["upload_id"])


def test_slot_rejects_other_files_bad_ids_and_size(tmp_path):
    uploads = Uploads(tmp_path, max_bytes=100)
    slot = uploads.create("owner", "job_0123456789", 1)[0]
    with pytest.raises(UploadError, match="PNG, JPEG or WebP"):
        uploads.receive(slot["upload_id"], b"<svg></svg>")
    with pytest.raises(UploadError, match="MB"):
        uploads.receive(slot["upload_id"], PNG + b"\0" * 200)
    with pytest.raises(UploadError, match="unknown"):
        uploads.receive("../mcp.db", PNG)
    assert sniff(b"RIFF\0\0\0\0WEBPVP8 ") == "image/webp"
    assert sniff(b"\xff\xd8\xff\xe0") == "image/jpeg"


def test_expired_slots_are_refused_and_purged(tmp_path):
    uploads = Uploads(tmp_path, ttl=-1)
    slot = uploads.create("owner", "job_0123456789", 1)[0]
    with pytest.raises(UploadError, match="expired"):
        uploads.receive(slot["upload_id"], PNG)
    uploads.create("owner", "job_0123456789", 1)
    assert not (tmp_path / f"{slot['upload_id']}.json").exists()


def test_open_slots_are_limited_per_owner(tmp_path):
    uploads = Uploads(tmp_path, max_pending=3)
    uploads.create("owner", "job_0123456789", 3)
    with pytest.raises(UploadError, match="too many"):
        uploads.create("owner", "job_0123456789", 1)
    assert len(uploads.create("someone", "job_0123456789", 3)) == 3


@pytest.mark.asyncio
async def test_uploaded_image_reaches_the_media_stage_as_base64(tmp_path):
    sent = {}

    async def backend(method, path, body=None, *, idempotency_key=None):
        sent[path] = body
        return {"estado": "processing", "etapa": "medios"}

    store = Store(tmp_path / "mcp.db")
    job_id = store.new_job("owner", "internal-123")
    ctx = SimpleNamespace(user=lambda _: "owner", store=store, backend=SimpleNamespace(json=AsyncMock(side_effect=backend)),
                          settings=SimpleNamespace(public_url="https://mcp.example.test"),
                          uploads=Uploads(tmp_path / "uploads"))
    mcp = FastMCP("test")
    v2.register(mcp, ctx)

    slots = await call(mcp, "v2_request_media_upload", {"job_id": job_id, "count": 1})
    upload = slots["uploads"][0]
    assert upload["url"] == f"https://mcp.example.test/uploads/{upload['upload_id']}" and upload["method"] == "PUT"
    ctx.uploads.receive(upload["upload_id"], PNG)

    await call(mcp, "v2_submit_media", {"job_id": job_id, "images": [
        {"id": "cut-pilot", "upload_id": upload["upload_id"], "generated": True,
         "subject": "Reconstruction of a pilot", "license": "Generated reconstruction", "credit": "Generated"},
        {"id": "arc-photo", "url": "https://example.com/a.jpg", "subject": "Archive photo",
         "license": "Public domain", "credit": "Archive"},
    ], "clips": [{"id": "vid-march", "url": "https://upload.wikimedia.org/a.webm", "start_seconds": 10,
                  "end_seconds": 13, "subject": "Troops marching", "license": "Public domain", "credit": "Archive"}]})
    images = sent["/jobs/internal-123/medios"]["imagenes"]
    assert base64.b64decode(images[0]["datos_base64"]) == PNG
    assert images[0]["generada"] is True and images[0]["url"] is None
    assert "datos_base64" not in images[1] and "generada" not in images[1]
    clip = sent["/jobs/internal-123/medios"]["clips"][0]
    assert clip["desde_s"] == 10 and clip["hasta_s"] == 13


@pytest.mark.asyncio
async def test_image_needs_exactly_one_source(tmp_path):
    store = Store(tmp_path / "mcp.db")
    job_id = store.new_job("owner", "internal-123")
    ctx = SimpleNamespace(user=lambda _: "owner", store=store, backend=SimpleNamespace(json=AsyncMock()),
                          settings=SimpleNamespace(public_url="https://mcp.example.test"),
                          uploads=Uploads(tmp_path / "uploads"))
    mcp = FastMCP("test")
    v2.register(mcp, ctx)
    with pytest.raises(ToolError):
        await call(mcp, "v2_submit_media", {"job_id": job_id, "images": [
            {"id": "arc-photo", "subject": "Archive photo", "license": "Public domain", "credit": "Archive"}]})
    ctx.backend.json.assert_not_called()

"""Schedule gateway boundary tests use only fake tokens and mock HTTP transport."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.gateway.schedule_client import ScheduleBackend
from nexa_render_mcp.security.error_mask import ApiError
from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import schedule


class Registry:
    def __init__(self):
        self.tools = {}

    def tool(self, name, annotations):
        def add(fn):
            self.tools[name] = fn
            return fn

        return add


def setup(tmp_path, monkeypatch, scopes):
    token = SimpleNamespace(subject="alice", client_id="client", scopes=scopes)
    monkeypatch.setattr(schedule, "get_access_token", lambda: token)

    def user(scope):
        if scope not in token.scopes:
            raise ApiError("ERR_FORBIDDEN")
        return token.subject

    store = Store(tmp_path / "jobs.db")
    backend = SimpleNamespace(
        json=AsyncMock(
            return_value={
                "episode_id": "e123",
                "video_id": "private-video",
                "scheduled_job_id": "private-rec",
                "record_job_id": "private-transient",
                "editorial_production_id": "private-editor",
                "actor": "alice",
                "request_hash": "secret-hash",
                "batch_id": "private-preparation-batch",
                "category_path": "node_atlas",
            }
        )
    )
    mcp = Registry()
    schedule.register(mcp, SimpleNamespace(user=user, store=store), backend)
    return mcp.tools, backend, store


@pytest.mark.asyncio
async def test_scope_and_opaque_ids(tmp_path, monkeypatch):
    tools, backend, store = setup(tmp_path, monkeypatch, ["schedule:read"])
    result = await tools["schedule_get_episode"]("e123")
    assert result["category_path"] == "node_atlas"
    assert not (
        {
            "video_id",
            "record_job_id",
            "editorial_production_id",
            "actor",
            "request_hash",
            "batch_id",
        }
        & result.keys()
    )
    assert result["scheduled_job_id"].startswith("rec_")
    assert (
        store.real_for("schedule_packaged_job", result["scheduled_job_id"])
        == "private-rec"
    )
    with pytest.raises(ToolError):
        await tools["schedule_create_recording"]({"request_id": "req1"})
    assert backend.json.await_count == 1
    await tools["schedule_list_episodes"](
        from_at="2026-12-07T00:00:00-04:00",
        until_at="2026-12-08T00:00:00-04:00",
        undated=True,
    )
    assert backend.json.await_args.kwargs["params"]["from"].startswith("2026-12-07")
    assert backend.json.await_args.kwargs["params"]["to"].startswith("2026-12-08")


@pytest.mark.asyncio
async def test_publication_needs_explicit_scope_and_stable_id(tmp_path, monkeypatch):
    tools, backend, store = setup(tmp_path, monkeypatch, ["schedule:write"])
    alias = store.alias_for("schedule_packaged_job", "private-rec", "rec")
    with pytest.raises(ToolError):
        await tools["schedule_create_publication"](
            {"request_id": "req1", "job_id": alias}
        )
    assert not backend.json.called
    tools, backend, store = setup(
        tmp_path, monkeypatch, ["schedule:write", "schedule:publish"]
    )
    alias = store.alias_for("schedule_packaged_job", "private-rec", "rec")
    request = {"request_id": "req1", "job_id": alias}
    await tools["schedule_create_publication"](request)
    await tools["schedule_create_publication"](request)
    assert backend.json.await_args.kwargs["body"] == {
        "request_id": "req1",
        "job_id": "private-rec",
    }
    assert request["job_id"] == alias
    with pytest.raises(ToolError):
        await tools["schedule_create_recording"]({"candidate_ids": []})
    with pytest.raises(ToolError):
        await tools["schedule_create_episode"](
            {"request_id": "req2", "video_id": "internal-id"}
        )


@pytest.mark.asyncio
async def test_discover_existing_render_and_preview_without_leaking_job(
    tmp_path, monkeypatch
):
    tools, backend, _ = setup(tmp_path, monkeypatch, ["schedule:read"])
    backend.json.return_value = {
        "candidates": [
            {
                "job_id": "private-packaged-id",
                "video_id": "private-video",
                "title": "Ready",
            }
        ],
        "total": 1,
    }
    page = await tools["schedule_list_publication_candidates"](category="node_atlas")
    candidate = page["candidates"][0]
    assert candidate["job_id"].startswith("rec_") and "video_id" not in candidate
    await tools["schedule_preview_publication"](
        {
            "job_id": candidate["job_id"],
            "publish_at": "2026-12-08T07:30:00-04:00",
            "targets": [],
        }
    )
    assert backend.json.await_args.kwargs["body"]["job_id"] == "private-packaged-id"
    assert backend.json.await_args.args[:2] == ("POST", "/publications/preview")


@pytest.mark.asyncio
async def test_private_client_allowlist_and_auth(tmp_path):
    secret = tmp_path / "fake-secret"
    secret.write_text("not-a-real-credential")
    calls = []

    async def handle(request):
        calls.append(request)
        return httpx.Response(200, json={"ok": True})

    backend = ScheduleBackend(
        SimpleNamespace(
            backend_url="https://example.invalid", schedule_token_file=secret
        )
    )
    await backend._client.aclose()
    backend._client = httpx.AsyncClient(
        base_url="https://example.invalid/api/v1/schedule",
        transport=httpx.MockTransport(handle),
    )
    result = await backend.json(
        "GET", "/agenda", actor="alice", scopes={"schedule:read", "video:create"}
    )
    assert result == {"ok": True}
    assert calls[0].url.path == "/api/v1/schedule/agenda"
    assert calls[0].headers["X-Nexa-Schedule-Actor"] == "alice"
    assert calls[0].headers["X-Nexa-Schedule-Scopes"] == "schedule:read"
    for path in (
        "/../../agente/jobs",
        "/episodes/abc%2Fdef",
        "https://other.invalid/agenda",
    ):
        with pytest.raises(ApiError):
            await backend.json("GET", path, actor="alice", scopes={"schedule:read"})
    with pytest.raises(ApiError):
        await backend.json(
            "GET", "/agenda", actor="alice\nforged", scopes={"schedule:read"}
        )
    assert len(calls) == 1
    await backend._client.aclose()


def test_render_batch_id_is_preserved(tmp_path):
    store = Store(tmp_path / "batch.db")
    assert (
        schedule._public({"batch_id": "batch_123", "items": []}, store)["batch_id"]
        == "batch_123"
    )
    assert (
        schedule._public({"error": "Failed at /home/user/private.mp4"}, store)["error"]
        == "Details unavailable; check the episode in Nexa."
    )


def test_tool_registration_contains_contract(tmp_path, monkeypatch):
    tools, _, _ = setup(tmp_path, monkeypatch, [])
    assert set(tools) == {
        "schedule_list_image_posts",
        "schedule_list_image_post_accounts",
        "schedule_image_post",
        "schedule_cancel_image_delivery",
        "schedule_list_episodes",
        "schedule_category_counts",
        "schedule_get_episode",
        "schedule_get_capabilities",
        "schedule_preview_request",
        "schedule_create_episode",
        "schedule_preview_episode_update",
        "schedule_update_episode",
        "schedule_episode_action",
        "schedule_list_render_candidates",
        "schedule_preview_recording",
        "schedule_create_recording",
        "schedule_get_recording",
        "schedule_list_publication_candidates",
        "schedule_preview_publication",
        "schedule_create_publication",
        "schedule_get_language_recordings",
        "schedule_preview_languages",
        "schedule_prepare_languages",
        "schedule_publish_languages",
        "schedule_preview_video_parts",
        "schedule_prepare_video_parts",
        "schedule_get_video_parts",
        "schedule_preview_video_parts_calendar",
        "schedule_publish_video_parts",
        "schedule_move_video_part",
        "schedule_retry_video_part",
        "schedule_list_series",
        "schedule_get_series",
        "schedule_create_series",
        "schedule_preview_series",
        "schedule_preview_series_update",
        "schedule_update_series",
        "schedule_series_action",
    }


@pytest.mark.asyncio
async def test_image_schedule_shares_agenda_and_requires_publication_scope(tmp_path, monkeypatch):
    tools, backend, store = setup(tmp_path, monkeypatch, ["schedule:read", "schedule:write"])
    backend.json.return_value = {"items": [{
        "id": "ijob_internal", "post_id": "img_internal", "publication_id": "pub_internal",
        "cover_asset_id": "asset_private", "state": "ready", "deliveries": [],
    }, {
        "id": "ijob_preparing", "post_id": None, "publication_id": None,
        "cover_asset_id": None, "state": "preparing", "deliveries": [],
    }]}
    posts = await tools["schedule_list_image_posts"]()
    item, preparing = posts["items"]
    assert "post_id" not in item and "cover_asset_id" not in item
    assert item["publication_id"].startswith("spub_")
    assert preparing["state"] == "preparing" and preparing["publication_id"] is None
    assert store.real_for("schedule_image_item", preparing["id"]) == "ijob_preparing"
    request_id = "9a262917-5f82-4dac-a89a-47fc41dadccc"
    targets = [{"platform": "instagram", "account_alias": "news", "scheduled_at": "2030-12-08T07:00:00-04:00"}]
    with pytest.raises(ToolError):
        await tools["schedule_image_post"](item["publication_id"], 1, request_id, targets)
    assert backend.json.await_count == 1

    tools, backend, store = setup(tmp_path, monkeypatch, ["schedule:image:read", "schedule:image:publish"])
    with pytest.raises(ToolError):
        await tools["schedule_list_episodes"]()
    assert not backend.json.called
    backend.json.return_value = {"deliveries": [{"delivery_id": "del_internal", "status": "queued"}]}
    result = await tools["schedule_image_post"](item["publication_id"], 1, request_id, targets)
    assert backend.json.await_args.args == ("POST", "/image-posts/pub_internal/deliveries")
    assert backend.json.await_args.kwargs["body"]["request_id"] == request_id
    assert result["deliveries"][0]["delivery_id"].startswith("sdel_")
    backend.json.return_value = {"delivery_id": "del_internal", "status": "cancelled"}
    cancelled = await tools["schedule_cancel_image_delivery"](result["deliveries"][0]["delivery_id"])
    assert cancelled["status"] == "cancelled"
    assert backend.json.await_args.args[1] == "/image-posts/deliveries/del_internal/cancel"

@pytest.mark.asyncio
async def test_language_schedule_resolves_recording_ids_and_needs_publish_scope(tmp_path, monkeypatch):
    tools, backend, store = setup(tmp_path, monkeypatch, ["schedule:read", "schedule:write"])
    source = store.alias_for("schedule_packaged_job", "original-recording", "rec")
    edition = store.alias_for("schedule_packaged_job", "english-recording", "rec")
    request = {"job_id": source, "deliveries": [{"job_id": edition, "platform": "youtube",
                                               "target_id": "english-channel"}]}
    await tools["schedule_preview_languages"](request)
    assert backend.json.await_args.kwargs["body"]["job_id"] == "original-recording"
    assert backend.json.await_args.kwargs["body"]["deliveries"][0]["job_id"] == "english-recording"
    with pytest.raises(ToolError):
        await tools["schedule_publish_languages"](request)
    assert backend.json.await_count == 1

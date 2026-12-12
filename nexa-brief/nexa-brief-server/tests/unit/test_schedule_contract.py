from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.data import collection
from src.core.schedule import queue_repository
from src.schedule.api import build_workflow_router
from src.schedule.application import publications, recordings, series, workflows


@pytest.fixture
async def schedule_api(monkeypatch):
    videos = [
        SimpleNamespace(video_id="one", title="One", category_path="node_atlas", design="atlas-en-movimiento",
            topic="", demo=False, ready=True, publish_ready=True, rendered=[], locale="es-419", revision=None, has_poster=False),
        SimpleNamespace(video_id="two", title="Two", category_path="node_history", design="mapas-satelitales",
            topic="", demo=False, ready=True, publish_ready=True, rendered=[], locale="es-419", revision=None, has_poster=False),
    ]
    by_id = {video.video_id: video for video in videos}
    monkeypatch.setattr(recordings, "list_videos", lambda: videos)
    for module in (recordings, workflows, publications):
        monkeypatch.setattr(module, "get_video", by_id.get)
    recorder = SimpleNamespace(list_jobs=lambda active=True: [])
    publisher = SimpleNamespace(list_accounts=lambda: [{"platform": "youtube", "alias": "test", "status": "ok"}])
    app = FastAPI()
    app.include_router(build_workflow_router(lambda: None, lambda: recorder, lambda: publisher), prefix="/api/v1/schedule")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1/schedule/") as api:
        yield api


def future(hours=1):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def test_direct_mcp_episode_shows_recording_complete_when_rendered(monkeypatch):
    from src.schedule.application import agenda

    monkeypatch.setattr(agenda, "get_video", lambda _: SimpleNamespace(ready=True, rendered=["9x16"]))
    episode = agenda._direct_episode({"production_id": "p1", "video_id": "v1", "state": "ready"})
    assert episode.status == "rendered"
    assert episode.stages["recording"].state == "done"


@pytest.mark.asyncio
async def test_preview_batch_is_read_only_and_replay_preserves_each_workflow(schedule_api):
    api = schedule_api
    result = (await api.get("render-candidates")).json()
    assert result["total"] == 2
    assert {item["category"] for item in result["candidates"]} == {"node_atlas", "node_history"}
    ids = [item["candidate_id"] for item in result["candidates"]]
    body = {"request_id": "record-once", "candidate_ids": ids, "record_at": future(), "formats": ["16x9"]}
    preview = await api.post("render-batches/preview", json=body)
    assert preview.status_code == 200 and preview.json()["eligible_count"] == 2
    assert workflows._rows().list() == []
    response = await api.post("render-batches", json=body)
    assert response.status_code == 202, response.text
    batch = response.json()
    assert (await api.post("render-batches", json=body)).json() == batch
    first, second = batch["items"]
    await api.patch(f"workflows/{first['workflow_id']}", json={"record_at": future(2)})
    refreshed = (await api.get(f"render-batches/{batch['batch_id']}")).json()
    assert refreshed["items"][0]["record_at"] != first["record_at"]
    assert refreshed["items"][1] == second
    episode = (await api.get(f"episodes/{first['workflow_id']}")).json()
    assert episode["episode_id"] == first["workflow_id"]
    assert (await api.get("agenda", params={"category": "node_atlas"})).json()["total"] == 1


@pytest.mark.asyncio
async def test_direct_mcp_admission_is_visible_once_without_a_date(schedule_api):
    await collection("schedule_workflows").insert({"workflow_id": "existing", "state": "scheduled"})
    await collection("explainer_productions").insert({"production_id": "mcp-one", "mcp_creation_complete": True,
        "topic": "A new MCP project", "category_path": "node_atlas", "state": "creating", "video_id": None})
    result = await schedule_api.get("agenda", params={"undated": "true", "query": "MCP project"})
    assert result.status_code == 200
    episode, = result.json()["episodes"]
    assert episode["origin"] == "mcp" and episode["status"] == "preparing"
    assert (await schedule_api.get(f"episodes/{episode['episode_id']}")).json() == episode


@pytest.mark.asyncio
async def test_video_ready_filters_include_mcp_and_workflows_across_all_dates(schedule_api, monkeypatch):
    from src.schedule.application import agenda

    monkeypatch.setattr(agenda, "get_video", lambda _: SimpleNamespace(ready=True, rendered=False))
    monkeypatch.setattr(recordings, "list_videos", lambda: [])
    await collection("explainer_productions").insert({
        "production_id": "mcp-ready", "mcp_creation_complete": True, "topic": "MCP ready",
        "category_path": "node_atlas", "state": "ready", "video_id": "mcp-only-video",
    })
    for workflow_id, state, category in (
        ("ready-record", "ready", "node_atlas"),
        ("ready-rendered", "rendered", "node_atlas"),
        ("missing-channels", "pending_channels", "node_atlas"),
        ("filtered-category", "ready", "node_history"),
    ):
        await collection("schedule_workflows").insert({
            "workflow_id": workflow_id, "state": state, "category_path": category,
        })

    daily = (await schedule_api.get("agenda", params={
        "category": "node_atlas", "from": future(), "limit": 1,
    })).json()
    assert daily["episodes"] == []
    assert daily["status_counts"]["ready_record"] == 2
    assert daily["status_counts"]["ready_publish"] == 0  # Neither synthetic workflow has a publishable library job.

    record = (await schedule_api.get("agenda", params={"category": "node_atlas", "status": "ready_record"})).json()
    assert {row["origin"] for row in record["episodes"]} == {"mcp", "legacy"}
    assert record["total"] == 2
    publish = (await schedule_api.get("agenda", params={"category": "node_atlas", "status": "ready_publish"})).json()
    assert {row["episode_id"] for row in publish["episodes"]} == {"ready-rendered", "missing-channels"}


@pytest.mark.asyncio
async def test_expired_delivery_cannot_claim_shared_queue():
    item = await queue_repository.create(job_id="render", platform="youtube", account_alias="test",
        expires_at=future(-1), scheduled_at=future(-2), delivery_id="workflow:expired")
    assert await queue_repository.mark_publishing(item.entry_id) is None
    assert queue_repository.get(item.entry_id).status.value == "cancelled"


@pytest.mark.asyncio
async def test_packaged_file_is_revalidated_before_due_and_privacy_is_saved(schedule_api, monkeypatch, tmp_path):
    video_file = tmp_path / "render.mp4"
    video_file.write_bytes(b"safe fixture metadata only")
    await collection("jobs").insert({"job_id": "packaged", "stage": "packaged", "title": "Existing render",
        "category": "node_atlas", "format_paths": {"16x9": str(video_file)}})
    monkeypatch.setattr(publications.job_tracker, "get_summary", lambda job_id: {
        "platform_copies": {"youtube": {"title": "Packaged", "description": "Verified text", "tags": []}}})
    candidates = (await schedule_api.get("publication-candidates")).json()
    assert candidates["candidates"][0]["job_id"] == "packaged"
    assert str(video_file) not in str(candidates)
    body = {"request_id": "publication-once", "job_id": "packaged", "publish_at": future(), "grace_minutes": 15,
            "targets": [{"platform": "youtube", "account_alias": "test", "format": "16x9", "privacy": "unlisted"}]}
    response = await schedule_api.post("publications/preview", json=body)
    assert response.json()["eligible"] is True
    result = await schedule_api.post("publications", json=body)
    assert result.status_code == 202, result.text
    response = result.json()
    assert response["workflow"]["targets"][0]["privacy"] == "unlisted"
    assert response["workflow"]["grace_minutes"] == 15
    assert collection("queue_entries").list() == []
    video_file.unlink()
    await workflows.process_workflows(None, None, now=datetime.fromisoformat(body["publish_at"]),
        publisher_getter=lambda: SimpleNamespace(list_accounts=lambda: [{"platform": "youtube", "alias": "test", "status": "ok"}]))
    assert collection("queue_entries").list() == []
    assert workflows._rows().get(response["episode_id"])["state"] == "attention"


@pytest.mark.asyncio
async def test_shorts_preview_accepts_an_explainer_youtube_copy(schedule_api, monkeypatch, tmp_path):
    video = tmp_path / "short.mp4"
    video.write_bytes(b"test video metadata")
    await collection("jobs").insert({"job_id": "short-copy", "stage": "packaged", "title": "Vertical",
                                     "format_paths": {"9x16": str(video)}})
    monkeypatch.setattr(publications.job_tracker, "get_summary", lambda _: {
        "platform_copies": {"youtube": {"title": "Título", "description": "Fuentes", "tags": []}},
    })
    response = await schedule_api.post("publications/preview", json={
        "job_id": "short-copy", "publish_at": future(),
        "targets": [{"platform": "youtube", "account_alias": "test", "format": "9x16"}],
    })
    assert response.status_code == 200
    assert response.json()["eligible"] is True
    assert collection("queue_entries").list() == []


async def test_explicit_delivery_uses_the_chosen_account_once_and_skips_legacy_dispatch(schedule_api, monkeypatch, tmp_path):
    video = tmp_path / "fake-export.mp4"
    thumb = tmp_path / "fake-thumbnail.jpg"
    video.write_bytes(b"fixture preview")
    thumb.write_bytes(b"fixture thumbnail")
    await collection("jobs").insert({"job_id": "isolated-render", "stage": "packaged", "title": "Isolated delivery",
        "format_paths": {"16x9": str(video)}, "thumbnail_paths_by_output": {"youtube": str(thumb)}})
    monkeypatch.setattr(publications.job_tracker, "get_summary", lambda job_id: {
        "platform_copies": {"youtube": {"title": "Explicit delivery", "description": "Test", "tags": []}}})
    when = datetime.now(timezone.utc) + timedelta(minutes=5)
    body = {"request_id": "safe-delivery", "job_id": "isolated-render", "publish_at": when.isoformat(), "grace_minutes": 15,
            "targets": [{"platform": "youtube", "account_alias": "test", "format": "16x9", "privacy": "unlisted"}]}
    response = await schedule_api.post("publications", json=body)
    assert response.status_code == 202, response.text
    episode_id = response.json()["episode_id"]
    calls = []

    async def publish_video(**payload):
        calls.append(payload)
        return SimpleNamespace(post_id="fixture-post", url="https://example.invalid/fixture-post", raw_response={})

    publisher = SimpleNamespace(list_accounts=lambda: [{"platform": "youtube", "alias": "test", "status": "ok"}],
                                publish_video=publish_video)
    await workflows.process_workflows(None, None, when, lambda: publisher, legacy=True)
    assert collection("queue_entries").list() == []
    await workflows.process_workflows(None, None, when, lambda: publisher, legacy=False)
    assert queue_repository.find_due((when + timedelta(minutes=1)).isoformat()) == []
    await workflows._publish_tasks[next(iter(workflows._publish_tasks))]
    await workflows.process_workflows(None, None, when, lambda: publisher, legacy=False)
    assert [(call["account_selector"], call["privacy"], call["video_path"]) for call in calls] == [
        ("youtube:test", "unlisted", video),
    ]
    assert workflows._rows().get(episode_id)["publish_state"] == "published"


@pytest.mark.asyncio
async def test_series_materializes_local_days_once_and_pause_reuses_version(monkeypatch):
    now = datetime(2026, 12, 7, 5, tzinfo=timezone.utc)
    rule = series.SeriesRule(request_id="test-rule", name="Monday", weekdays=[0], start_date=now.date(),
        preparation={"category_path": "node_atlas", "design": "atlas-en-movimiento", "topic": "Recurring topic"},
        prepare_time="23:55", record_time="00:05")
    async def skip_execution(row, producer):
        return row
    monkeypatch.setattr(workflows, "_ensure_preparation", skip_execution)
    stored = await series.create_series(rule, origin="web", actor="editor")
    await series.materialize_series(None, now)
    await series.materialize_series(None, now)
    episode, = collection("schedule_episodes").list()
    assert collection("schedule_workflows").list() == []
    assert episode["series_date"] == "2026-12-07"
    assert episode["record_at"] == "2026-12-08T04:05:00+00:00"
    paused = await series.apply_series_action(stored.series_id, series.SeriesAction(action="pause", expected_version=1))
    assert paused.status == "paused" and paused.version == 2
    await series.materialize_series(None, now + timedelta(days=7))
    assert len(collection("schedule_episodes").list()) == 1


@pytest.mark.asyncio
async def test_agenda_includes_ready_catalog_videos_once_and_keeps_cancelled_history(schedule_api):
    await collection("schedule_workflows").insert({
        "workflow_id": "old-cancelled", "video_id": "one", "state": "cancelled",
        "topic": "Old cancelled", "category_path": "node_atlas",
    })
    first = (await schedule_api.get("agenda", params={"category": "node_atlas"})).json()
    assert first["total"] == 2
    ready, = [episode for episode in first["episodes"] if episode["status"] == "ready"]
    assert ready["video_id"] == "one"
    assert first["status_counts"]["ready_record"] == 1
    assert (await schedule_api.get(f"episodes/{ready['episode_id']}")).json() == ready

    await collection("schedule_episodes").insert({
        "workflow_id": "active-recording", "video_id": "one", "state": "ready",
        "topic": "Current episode", "category_path": "node_atlas",
    })
    second = (await schedule_api.get("agenda", params={"category": "node_atlas"})).json()
    assert second["total"] == 2
    assert second["status_counts"]["ready_record"] == 1
    assert [row["episode_id"] for row in second["episodes"] if row["status"] == "ready"] == ["active-recording"]


@pytest.mark.asyncio
async def test_category_counts_and_recording_filter_use_same_inventory(schedule_api):
    counts = await schedule_api.get("category-counts")
    assert counts.status_code == 200
    rows = {row["category"]: row for row in counts.json()["categories"]}
    atlas = await schedule_api.get("render-candidates", params={"category": "node_atlas", "ready_only": True})
    assert rows["node_atlas"]["ready_record"] == atlas.json()["total"] == 1
    assert rows["node_atlas"]["ready_publish"] == 0


@pytest.mark.asyncio
async def test_timeline_uses_only_dated_episodes_and_accepts_utc_z(schedule_api, monkeypatch):
    from src.core.explainer.batches import scheduled_time

    await collection("schedule_workflows").insert({
        "workflow_id": "dated", "state": "scheduled", "category_path": "node_atlas",
        "record_at": "2026-12-12T15:00:00Z",
    })
    await collection("schedule_workflows").insert({
        "workflow_id": "next-day", "state": "scheduled", "category_path": "node_atlas",
        "record_at": "2026-12-13T04:00:00Z",
    })
    def unexpected_catalog_scan():
        pytest.fail("The timeline must not read the recording inventory")

    monkeypatch.setattr(recordings, "list_videos", unexpected_catalog_scan)
    result = await schedule_api.get("timeline", params={
        "from": "2026-12-12T00:00:00-04:00", "to": "2026-12-13T00:00:00-04:00",
    })
    assert result.status_code == 200, result.text
    assert result.json()["total"] == 1
    assert result.json()["episodes"][0]["episode_id"] == "dated"
    assert scheduled_time("2026-12-12T15:00:00Z") == datetime(2026, 12, 12, 15, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_motion_subcategories_show_review_and_recorded_without_counting_them_as_ready(schedule_api, monkeypatch):
    from src.schedule.adapters import nodemotion
    from src.schedule.application import inventory

    monkeypatch.setattr(nodemotion, "list_drafts", lambda: [
        nodemotion.MotionDraft("letter", "Neon", "node_motion/letras", "lyrics-neon", "ready",
                              "r1", ("9x16",), None),
        nodemotion.MotionDraft("promo", "Commercial", "node_motion/promos", "promo-urban", "needs_review",
                              "r2", ("9x16",), None, "Falta aprobación."),
        nodemotion.MotionDraft("archival", "Recorded", "node_motion/letras", "lyrics-neon", "rendered",
                              "r3", ("9x16",), "job"),
    ])
    inventory.invalidate_recordings()
    counts = (await schedule_api.get("category-counts")).json()["categories"]
    motion = next(item for item in counts if item["category"] == "node_motion")
    assert motion["ready_record"] == 1
    children = {row["category"]: (row["ready_record"], row["ready_publish"]) for row in motion["children"]}
    assert children == {"node_motion/letras": (1, 0), "node_motion/promos": (0, 0)}

    episode, = (await schedule_api.get("agenda", params={"category": "node_motion/promos"})).json()["episodes"]
    assert episode["status"] == "awaiting_review"
    assert episode["stages"]["preparation"]["error"] == "Falta aprobación."
    assert (await schedule_api.get(f"episodes/{episode['episode_id']}")).json() == episode
    rows = (await schedule_api.get("agenda", params={"category": "node_motion/letras"})).json()["episodes"]
    assert {row["status"] for row in rows} == {"ready", "recorded"}
    ready = await schedule_api.get("render-candidates", params={
        "category": "node_motion/promos", "include_blocked": "true", "ready_only": "true",
    })
    assert ready.json()["total"] == 0


@pytest.mark.asyncio
async def test_motion_originals_are_visible_and_ready_demo_can_be_reserved(schedule_api, monkeypatch):
    from src.config.niche_config import find_niche_by_template_id
    from src.schedule.adapters import nodemotion
    from src.schedule.application import inventory

    neon = find_niche_by_template_id("lyrics-neon")
    promo = find_niche_by_template_id("promo-urban")
    monkeypatch.setattr(nodemotion, "list_all_niches", lambda: [neon, promo])
    monkeypatch.setattr(nodemotion, "_readiness", lambda row, job, session: ("ready", None))
    for draft_id, state, stamp in (
        ("older-original", "rendered", "2026-01-01T00:00:00Z"),
        ("current-original", "prepared", "2026-02-01T00:00:00Z"),
    ):
        await collection("drafts").insert({
            "draft_id": draft_id, "template_id": "lyrics-neon", "niche_id": neon.id,
            "original": True, "status": state, "created_at": stamp,
        })

    inventory.invalidate_recordings()
    counts = (await schedule_api.get("category-counts")).json()["categories"]
    motion = next(item for item in counts if item["category"] == "node_motion")
    assert (motion["ready_record"], motion["ready_publish"], motion["pending_preparation"]) == (1, 0, 1)
    agenda = (await schedule_api.get("agenda", params={"category": "node_motion", "demo": "true"})).json()
    assert {row["status"] for row in agenda["episodes"]} == {"ready", "awaiting_review"}
    assert all(row["demo"] for row in agenda["episodes"])
    assert (await schedule_api.get("agenda", params={
        "category": "node_motion", "status": "pending_preparation",
    })).json()["total"] == 1
    ready = (await schedule_api.get("render-candidates", params={"category": "node_motion", "ready_only": "true"})).json()
    row, = ready["candidates"]
    assert row["demo"] and row["video_id"] == "current-original"
    batch = await schedule_api.post("render-batches", json={
        "request_id": "demo-test", "candidate_ids": [row["candidate_id"]], "record_at": future(), "formats": ["9x16"],
    })
    assert batch.status_code == 202, batch.text
    item, = batch.json()["items"]
    assert item["status"] == "scheduled"
    assert workflows._rows().get(item["workflow_id"])["motion_demo"]

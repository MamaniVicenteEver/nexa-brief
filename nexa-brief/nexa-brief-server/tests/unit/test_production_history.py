"""Clearing an attempt removes its diagnostics without deleting its production."""

from pathlib import Path

import pytest

from src.config.settings import settings
from src.core.data import collection, set_data_store
from src.core.explainer.producer import ExplainerProducer
from src.core.explainer.production_history import clear_history
from src.core.prepared_video_deletion import DeletionError
from src.core.task_ownership import TaskLease

PRODUCTION = "test-attempt"
VIDEO = "test-video"
UPDATED = "2026-12-12T11:00:00+00:00"
ENDPOINT = f"/api/v1/explainer/productions/{PRODUCTION}/history"


def write(path: Path, data="log"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)
    return path


@pytest.fixture
def history_profile(tmp_path, monkeypatch):
    root = tmp_path / "profile"
    root.mkdir()
    monkeypatch.setattr(settings, "storage_profile_dir", root)
    monkeypatch.setattr(settings, "storage_layout_version", 3)
    monkeypatch.setattr(settings, "data_dir", root / "data")
    set_data_store(None)
    yield root
    set_data_store(None)


async def seed(root, **extras):
    path = root / "logs" / "videos" / VIDEO / f"{PRODUCTION}.log"
    write(path, "old diagnostic")
    sidecar = write(path.with_name(f"{PRODUCTION}.{('a' * 32)}.agent.log"))
    unrelated = write(path.with_name("editorial.log"))
    video = write(root / "productions" / "nodehistory" / VIDEO / "manifest.json", '{"demo": true}')
    await collection("explainer_productions").insert({
        "production_id": PRODUCTION, "video_id": VIDEO, "category_path": "node_history",
        "folder": "nodehistory", "design": "rough", "topic": "One attempt",
        "state": "failed", "video_status": "listo", "agent": "codex",
        "created_at": UPDATED, "updated_at": UPDATED, "log_id": "production-log",
        "log_path": str(path), "agent_log_path": str(sidecar), "error": "long issue",
        "agent_report": "agent output", "attempt_history": [{"error": "previous"}],
        **extras,
    })
    await collection("execution_logs").insert({
        "log_id": "production-log", "key": path.relative_to(root).as_posix(), "kind": "production",
        "production_id": PRODUCTION, "video_id": VIDEO,
    })
    await collection("execution_logs").insert({
        "log_id": "usage", "key": unrelated.relative_to(root).as_posix(), "kind": "usage_trace",
        "production_id": PRODUCTION, "video_id": VIDEO,
    })
    await collection("content_videos").insert({"video_id": VIDEO, "production_id": PRODUCTION})
    await collection("schedule_workflows").insert({"workflow_id": "workflow", "production_id": PRODUCTION})
    return path, sidecar, unrelated, video


async def test_delete_history_through_api_keeps_video_demo_and_other_records(history_profile, api_client):
    path, sidecar, unrelated, video = await seed(history_profile)
    neighbor = write(path.with_name("another-attempt.log"))
    result = await api_client.request("DELETE", ENDPOINT, json={"updated_at": UPDATED})
    assert result.status_code == 204, result.text
    assert not path.exists() and not sidecar.exists()
    assert unrelated.is_file() and neighbor.is_file()
    assert video.read_text() == '{"demo": true}'
    assert collection("content_videos").get(VIDEO)["production_id"] == PRODUCTION
    assert collection("schedule_workflows").get("workflow")["production_id"] == PRODUCTION
    assert collection("execution_logs").get("usage")
    assert collection("execution_logs").get("production-log") is None
    record = collection("explainer_productions").get(PRODUCTION)
    assert record["history_cleared_at"]
    assert record["error"] is None and record["agent_report"] is None and not record["attempt_history"]
    assert record["state"] == "failed" and record["video_status"] == "listo"
    assert (await api_client.request("DELETE", ENDPOINT, json={"updated_at": UPDATED})).status_code == 204


async def test_active_or_changed_attempt_cannot_be_cleared(history_profile, api_client):
    path, *_ = await seed(history_profile, state="recording")
    response = await api_client.request("DELETE", ENDPOINT, json={"updated_at": UPDATED})
    assert response.status_code == 409 and path.is_file()
    await collection("explainer_productions").update(PRODUCTION, {"state": "failed", "updated_at": "new"})
    response = await api_client.request("DELETE", ENDPOINT, json={"updated_at": UPDATED})
    assert response.status_code == 409 and path.is_file()
    lease = TaskLease("explainer", PRODUCTION)
    assert lease.acquire()
    try:
        response = await api_client.request("DELETE", ENDPOINT, json={"updated_at": "new"})
        assert response.status_code == 409 and path.is_file()
    finally:
        lease.release()


async def test_wrong_or_shared_log_cannot_be_cleared(history_profile):
    path, sidecar, _, video = await seed(history_profile)
    await collection("execution_logs").update("production-log", {"key": video.relative_to(history_profile).as_posix()})
    with pytest.raises(DeletionError, match="índice"):
        await clear_history(PRODUCTION, UPDATED)
    assert video.is_file() and path.is_file() and sidecar.is_file()
    await collection("execution_logs").update("production-log", {"key": path.relative_to(history_profile).as_posix()})
    await collection("execution_logs").insert({
        "log_id": "another", "key": path.relative_to(history_profile).as_posix(), "kind": "usage_trace",
    })
    with pytest.raises(DeletionError, match="Otro registro"):
        await clear_history(PRODUCTION, UPDATED)
    assert path.is_file()


async def test_resume_registers_a_new_log_after_cleanup(history_profile, monkeypatch):
    path, _, _, _ = await seed(history_profile)
    await clear_history(PRODUCTION, UPDATED)
    producer = ExplainerProducer()

    async def run(ident, resume):
        row = producer.get(ident)
        assert resume is True
        assert not row["history_cleared_at"]
        assert collection("execution_logs").get(row["log_id"])["kind"] == "production"
        write(Path(row["log_path"]), "new diagnostic")
        await producer._update(ident, state="ready")

    monkeypatch.setattr(producer, "_run_locked", run)
    await producer.resume(PRODUCTION)
    finished = await producer.wait(PRODUCTION)
    assert finished["state"] == "ready"
    assert finished["log_id"] != "production-log"
    assert path.read_text() == "new diagnostic"

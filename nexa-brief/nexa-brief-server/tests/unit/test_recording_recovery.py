from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest

from src.adapters.private_media.client import PrivateMediaClient
from src.core.schedule import controlled_recording, operational_status, recovery


def moment(value):
    return datetime.fromisoformat("2026-12-15T" + value + "-04:00")


def test_overnight_backlog_fits_only_in_the_gap_before_the_reserved_recording():
    row = {
        "workflow_id": "delayed", "record_at": "2026-12-15T03:00:00-04:00", "overnight": True,
        "record_state": "scheduled", "recovery_until": "07:00",
    }
    reservation = {
        "workflow_id": "reserved", "record_at": "2026-12-15T06:00:00-04:00", "record_state": "scheduled",
    }
    admitted = []
    for hour in ("05:00", "05:16", "05:32", "05:48"):
        admitted.append(recovery.select_slot(row, [reservation], moment(hour), 16 * 60))
    assert [slot.deadline for slot in admitted] == [moment("05:55")] * 3 + [None]
    assert admitted[-1].next_check == moment("06:00")
    assert recovery.select_slot(row, [reservation], moment("06:00"), 900).reason == "reservation_due"
    assert recovery.select_slot(row, [{**reservation, "record_state": "done"}], moment("06:20"), 900).deadline == moment("07:00")
    strict = {**row, "recovery_until": None}
    assert recovery.select_slot(strict, [], moment("05:00"), 900).reason == "outside_window"


def test_overnight_job_that_no_longer_fits_rechecks_at_start_of_recovery():
    row = {"workflow_id": "late", "record_at": "2026-12-15T04:55:00-04:00", "overnight": True}
    before_cutoff = recovery.select_slot(row, [], moment("04:55"), 900)
    assert before_cutoff.deadline is None
    assert before_cutoff.next_check == moment("05:00")
    assert recovery.select_slot(row, [], moment("05:00"), 900).deadline == moment("06:00")


@dataclass
class Recorder:
    assignment = None
    local_job = None

    def list_jobs(self, active):
        return []

    def get_job(self, job_id):
        return self.local_job

    def submit(self, _video, **_options):
        self.assignment = recovery.attempt.get()
        return SimpleNamespace(job_id="local-job")


@pytest.mark.asyncio
async def test_resume_after_restart_keeps_same_attempt_and_records_server_recovery(monkeypatch):
    row = {
        "workflow_id": "episode", "record_at": "2026-12-15T04:20:00-04:00", "overnight": True,
        "record_state": "scheduled", "formats": ["9x16"], "timezone": "America/La_Paz",
    }
    async def update(_key, **changes):
        row.update(changes)
        return dict(row)

    async def online():
        return {"state": "online", "active_jobs": 0}

    monkeypatch.setattr(controlled_recording, "settings", SimpleNamespace(effective_recording_target=lambda: "vps"))
    monkeypatch.setattr(controlled_recording, "worker_health", online)
    video = SimpleNamespace(duration_seconds=60)
    recorder = Recorder()
    await controlled_recording.process(row, video, recorder, [], moment("04:20"), update, lambda *_: None)
    original = recorder.assignment
    assert original.id == row["record_attempt_id"]
    assert original.deadline == moment("05:00")

    # The stopped process loses the in-memory job but the persisted attempt is retained.
    after_restart = Recorder()
    await controlled_recording.process(row, video, after_restart, [], moment("05:01"), update, lambda *_: None)
    assert after_restart.assignment == recovery.Attempt(original.id, original.deadline, resume_only=True)
    assert row["record_attempt_count"] == 1

    after_restart.local_job = SimpleNamespace(state=SimpleNamespace(value="failed"), private_attempt_unavailable=True)
    await controlled_recording.process(row, video, after_restart, [], moment("05:02"), update, lambda *_: None)
    assert row["record_state"] == "scheduled"
    assert row["record_attempt_id"] is None
    assert row["record_wait_code"] == "attempt_expired"
    assert row["record_attempt_count"] == 1


@pytest.mark.asyncio
async def test_checking_an_existing_attempt_downloads_and_never_creates_a_second(tmp_path):
    requests = []
    attempt = "a" * 32

    def respond(request):
        requests.append((request.method, request.url.path))
        suffix = request.url.path.removeprefix(f"/v1/jobs/{attempt}")
        if not suffix:
            return httpx.Response(200, json={"state": "succeeded"})
        if suffix == "/events":
            return httpx.Response(200, text='data: {"state":"succeeded","phase":"complete"}\n\n')
        if suffix == "/result":
            return httpx.Response(200, content=b"controlled-result")
        assert suffix == "/ack"
        return httpx.Response(204)

    client = PrivateMediaClient(url="http://127.0.0.1", token="mock", transport=httpx.MockTransport(respond))
    dest = tmp_path / "render.mp4"
    await client.render(None, dest, quality="delivery", resolution="portrait", timeout=10,
                        attempt_id=attempt, deadline_epoch=1, resume_only=True)
    assert dest.read_bytes() == b"controlled-result"
    assert requests == [
        ("GET", f"/v1/jobs/{attempt}"), ("GET", f"/v1/jobs/{attempt}/events"),
        ("GET", f"/v1/jobs/{attempt}/result"), ("POST", f"/v1/jobs/{attempt}/ack"),
    ]


def test_report_retains_a_resolved_incident_and_marks_unknown_publication():
    row = {
        "workflow_id": "episode", "topic": "NodeNews", "category_path": "node_actualidad",
        "record_at": "2026-12-15T08:20:00Z", "record_finished_at": "2026-12-15T04:40:00-04:00",
        "record_state": "done", "queue_entry_ids": ["delivery"], "scheduled_job_id": "file",
        "record_last_incident": {"code": "transport_interrupted", "at": "2026-12-15T08:24:00+00:00"},
    }
    entries = [{"entry_id": "delivery", "job_id": "file", "status": "outcome_unknown",
                "scheduled_at": "2026-12-15T05:20:00-04:00", "platform": "tiktok"}]
    report = operational_status.report([row], entries, [{"job_id": "file"}], now=moment("06:00"),
                                       category="node_actualidad")
    assert report["recordings"]["counts"] == {"ready": 1}
    assert report["publications"]["counts"] == {"outcome_unknown": 1}
    assert report["incidents"]["total"] == 2
    incident = next(item for item in report["incidents"]["items"] if item["code"] == "transport_interrupted")
    assert incident["resolved_at"] == row["record_finished_at"]

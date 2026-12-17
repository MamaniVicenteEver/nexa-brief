"""Dispatch and recover one server-owned VPS recording without creating a second order."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from time import monotonic
from uuid import uuid4

import httpx

from src.adapters.private_media.client import PrivateMediaClient, PrivateMediaError
from src.config.settings import settings
from src.core.schedule import night_recording, recovery

_health: tuple[float, dict] = (0.0, {})


async def worker_health():
    global _health
    if monotonic() < _health[0]:
        return _health[1]
    result = {"state": "unavailable", "active_jobs": None}
    try:
        async with PrivateMediaClient()._http() as client:
            response = await client.get("/v1/worker", timeout=5)
        if response.is_success:
            payload = response.json()
            if payload.get("state") == "online" and payload.get("recovery_protocol") == 1:
                result = {
                    "state": "online",
                    "active_jobs": payload.get("active_jobs"),
                    "pending_jobs": payload.get("pending_jobs"),
                }
            elif payload.get("state") == "online":
                result["state"] = "protocol_unavailable"
    except (httpx.HTTPError, ValueError, PrivateMediaError):
        pass
    result["checked_at"] = datetime.now(timezone.utc).isoformat()
    _health = monotonic() + 15, result
    return result


def observed_health(now=None):
    value = _health[1]
    stamp = recovery.timestamp(value.get("checked_at"))
    if stamp is None:
        return {"state": "unknown", "checked_at": None}
    if (now or datetime.now(timezone.utc)) - stamp > timedelta(minutes=3):
        return {**value, "state": "stale", "last_state": value["state"]}
    return value


async def _wait(row, update, now, reason, *, until=None, clear=False, failures=None):
    changes = {
        "state": "scheduled", "record_state": "scheduled", "record_job_id": None,
        "record_wait_code": reason,
        "record_retry_at": until.isoformat() if until else None,
        "record_last_incident": {
            "code": reason, "at": now.isoformat(),
        },
    }
    if (row.get("record_last_incident") or {}).get("code") == reason:
        changes["record_last_incident"] = row["record_last_incident"]
    if failures is not None:
        changes["record_transport_failures"] = failures
    if clear:
        changes.update(record_attempt_id=None, record_deadline=None)
    return await update(row["workflow_id"], **changes)


async def _launch(row, video, recorder, assignment, now, update):
    key = row["workflow_id"]
    row = await update(
        key, state="recording", record_state="dispatching", record_job_id=None,
        record_attempt_id=assignment.id, record_deadline=assignment.deadline.isoformat(),
        record_attempt_count=(row.get("record_attempt_count") or 0) + (not assignment.resume_only),
        record_started_at=(row.get("record_started_at") if assignment.resume_only else None) or now.isoformat(),
        record_wait_code=None, record_retry_at=None, error=None,
    )
    token = recovery.attempt.set(assignment)
    deadline_token = night_recording.deadline.set(None if assignment.resume_only else assignment.deadline)
    try:
        cover = {"thumbnail_snapshot": row["thumbnail_snapshot"]} if row.get("thumbnail_snapshot") else {}
        job = recorder.submit(video, duration="full", publish=False, formats=row["formats"], publication_hold=True,
                              **cover)
    finally:
        recovery.attempt.reset(token)
        night_recording.deadline.reset(deadline_token)
    return await update(key, record_state="recording", record_job_id=job.job_id)


async def process(row, video, recorder, reservations, now, update, existing_result):
    """Only callers that admitted an overnight compatible revision may dispatch here."""
    key = row["workflow_id"]
    if row["record_state"] not in recovery.OPEN:
        return row
    if settings.effective_recording_target() != "vps":
        return await _wait(row, update, now, "vps_unavailable", until=recovery.retry_after(now, 2))

    local_job = recorder.get_job(row.get("record_job_id")) if row.get("record_job_id") else None
    attempt_id = row.get("record_attempt_id")
    expires = recovery.timestamp(row.get("record_deadline"))
    if row["record_state"] in {"dispatching", "recording"}:
        if local_job and local_job.state.value == "done":
            return await update(key, state="rendered", record_state="done",
                                scheduled_job_id=local_job.scheduled_job_id, record_finished_at=now.isoformat(),
                                record_wait_code=None, error=None)
        if local_job and local_job.state.value != "failed":
            return row
        if local_job and getattr(local_job, "private_attempt_unavailable", False):
            # A missing state may race with acceptance. The original remote
            # worker's deadline caps how long it can hold its slot.
            safe_after = max(now, (expires or now) + timedelta(seconds=15))
            return await _wait(row, update, now, "attempt_expired", until=safe_after, clear=True)
        if local_job and not (local_job.error == night_recording.WINDOW_CLOSED
                              or local_job.retry_private_transport):
            return await update(key, state="attention", record_state="failed", error=local_job.error)
        if not attempt_id:
            saved = existing_result(row, video, None)
            if saved:
                return await update(key, state="rendered", record_state="done", scheduled_job_id=saved,
                                    record_finished_at=now.isoformat(), record_wait_code=None, error=None)
            # A legacy attempt predates the VPS deadline contract. It cannot
            # safely share a protected recovery gap after a restart.
            return await _wait(row, update, now, "reconciling", clear=True,
                               until=night_recording.next_window(now, row.get("timezone") or "America/La_Paz"))
        if local_job:
            failures = (row.get("record_transport_failures") or 0) + 1
            return await _wait(row, update, now, "transport_interrupted",
                               until=recovery.retry_after(now, failures), failures=failures)

    if attempt_id:
        saved = existing_result(row, video, attempt_id)
        if saved:
            return await update(key, state="rendered", record_state="done", scheduled_job_id=saved,
                                record_finished_at=now.isoformat(), record_wait_code=None, error=None)
        if expires is None:
            return await update(key, state="attention", record_state="interrupted",
                                record_wait_code="retry_limit", error="Falta el límite del intento anterior.")

    next_check = recovery.timestamp(row.get("record_retry_at"))
    if next_check and next_check > now:
        return row
    if any(j.state.value in {"queued", "rendering"} for j in recorder.list_jobs(active=True)):
        return row

    # A controlled attempt that exists is reconciled even after 05:00. This
    # can retrieve a finished MP4, but never starts a new remote render.
    if attempt_id:
        if (await worker_health())["state"] != "online":
            return await _wait(row, update, now, "vps_unavailable", until=recovery.retry_after(now, 2))
        return await _launch(row, video, recorder, recovery.Attempt(attempt_id, expires, True), now, update)

    if (row.get("record_attempt_count") or 0) >= recovery.MAX_ATTEMPTS:
        return await update(key, state="attention", record_state="failed", record_wait_code="retry_limit")
    slot = recovery.select_slot(row, reservations, now, recovery.estimate_seconds(video.duration_seconds))
    if slot.deadline is None:
        return await _wait(row, update, now, slot.reason, until=slot.next_check)
    health = await worker_health()
    if health["state"] != "online":
        failures = (row.get("record_transport_failures") or 0) + 1
        return await _wait(row, update, now, "vps_unavailable", until=recovery.retry_after(now, failures),
                           failures=failures)
    if health["active_jobs"] != 0 or health.get("pending_jobs", 0) != 0:
        return await _wait(row, update, now, "reserved_capacity", until=now + timedelta(seconds=15))
    return await _launch(row, video, recorder, recovery.Attempt(uuid4().hex, slot.deadline), now, update)

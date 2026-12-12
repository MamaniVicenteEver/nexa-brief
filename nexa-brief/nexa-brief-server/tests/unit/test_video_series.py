from datetime import datetime, timedelta, timezone

import pytest

from src.core.schedule import queue_repository
from src.core.schedule.series_calendar import calendar, cuts


@pytest.mark.parametrize("duration,count,clip", [(180000, 2, 90000), (600000, 4, 150000), (600000, 5, 120000)])
def test_balanced_clips_cover_complete_recording(duration, count, clip):
    intervals = cuts(duration, count=count, target_ms=90000, boundaries=None)
    assert intervals == [(i * clip, (i + 1) * clip) for i in range(count)]


def test_overrides_are_anchors_and_preserve_their_instant_when_the_interval_changes():
    for interval in (120, 180):
        rows = calendar(5, "America/La_Paz", "2026-12-12T10:00", interval, {4: "2026-12-13T18:30"})
        assert rows[3] == (datetime(2026, 12, 13, 22, 30, tzinfo=timezone.utc), True)
        assert rows[4] == (rows[3][0] + timedelta(minutes=interval), False)


def test_invalid_order_and_nonexistent_local_time_are_rejected():
    with pytest.raises(ValueError, match="parte 2"):
        calendar(3, "America/La_Paz", "2026-12-12T10:00", 120, {2: "2026-12-12T08:00"})
    with pytest.raises(ValueError, match="no existe"):
        calendar(2, "America/New_York", "2026-03-08T02:30", 120, {})


async def test_series_queue_is_idempotent_and_gates_parts_after_confirmation(monkeypatch):
    async def event(_entry):
        return None

    monkeypatch.setattr(queue_repository, "_publish_event", event)
    now = datetime.now(timezone.utc)
    draft = {"id": "1" * 40, "job_id": "sample", "platform": "youtube", "account_alias": "demo", "format": "9x16"}
    rows = [{"number": number, "at": (now - timedelta(hours=3-number)).isoformat(), "manual": number == 1}
            for number in (1, 2)]
    settings = {"privacy": "private", "interval_minutes": 120, "timezone": "America/La_Paz"}
    first, second = await queue_repository.enqueue_series(draft, rows, settings, "request")
    repeat = await queue_repository.enqueue_series(draft, rows, settings, "request")
    assert [row.entry_id for row in repeat] == [first.entry_id, second.entry_id]
    assert not queue_repository.has_any_entry_for_target("sample", "youtube", "demo")
    assert await queue_repository.mark_publishing(second.entry_id) is None
    assert await queue_repository.mark_publishing(first.entry_id)
    await queue_repository.mark_published(first.entry_id, "remote", "https://example.com")
    assert await queue_repository.mark_publishing(second.entry_id) is None
    later = now + timedelta(hours=3)
    assert second.entry_id in [row.entry_id for row in queue_repository.find_due(later.isoformat())]


async def test_web_prepares_real_clips_and_schedules_them_without_upload(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from src.config.settings import settings
    from src.core import job_tracker
    from src.core.schedule import video_series

    monkeypatch.setattr(settings, "output_dir", tmp_path / "renders")
    monkeypatch.setattr(settings, "renders_dir", tmp_path / "renders")
    source = settings.renders_dir / "original.mp4"
    source.parent.mkdir()
    render = await asyncio.create_subprocess_exec(
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=96x160:r=25",
        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "6",
        "-c:v", "libx264", "-threads", "1", "-c:a", "aac", str(source),
    )
    assert await render.wait() == 0
    monkeypatch.setattr(job_tracker, "get", lambda _: {"format_paths": {"9x16": str(source)}})
    monkeypatch.setattr(job_tracker, "get_summary", lambda _: {"youtube_title": "Example"})

    facade = SimpleNamespace(video_series_capabilities=AsyncMock(
        return_value={"max_duration_ms": None, "privacy": ["private"]}
    ))
    async def provide(_platform, _alias):
        return await facade.video_series_capabilities(_platform, _alias)

    # Directly exercise generation and the shared API date/queue contract.
    from fastapi import FastAPI, Request
    from httpx import ASGITransport, AsyncClient
    from src.presentation.api.routers.video_series import build_router
    from src.schedule.auth import require_schedule

    app = FastAPI()
    @app.middleware("http")
    async def schedule_access(request: Request, call_next):
        await require_schedule(request)
        return await call_next(request)

    app.include_router(build_router(lambda: SimpleNamespace(video_series_capabilities=provide)))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        payload = {"job_id": "sample", "format": "9x16", "platform": "youtube",
                   "account_alias": "demo", "count": 2}
        response = await client.post("/video-series", json=payload)
        assert response.status_code == 202, response.text
        identity = response.json()["id"]
        await asyncio.wait_for(video_series._tasks[identity], timeout=20)
        status = await client.get(f"/video-series/{identity}")
        assert status.json()["state"] == "ready", status.text
        clip = await client.get(f"/video-series/{identity}/parts/2/media", headers={"Range": "bytes=0-100"})
        assert clip.status_code == 206
        future = datetime.now(timezone.utc) + timedelta(days=2)
        schedule = {"first": future.isoformat(), "interval_minutes": 120,
                    "overrides": {"2": (future + timedelta(days=1)).isoformat()}, "privacy": "private"}
        created = await client.post(f"/video-series/{identity}/deliveries", json=schedule)
        assert created.status_code == 202, created.text
        assert created.json()[1]["series_manual_time"]
        later = (future + timedelta(days=2)).isoformat()
        changed = await client.patch(f"/video-series/{identity}/parts/2", json={"at": later})
        assert changed.status_code == 200, changed.text
        assert changed.json()[1]["scheduled_at"] == later

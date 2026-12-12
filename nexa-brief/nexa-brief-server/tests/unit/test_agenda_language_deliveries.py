from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from src.config.settings import settings
from src.core import publication_destinations
from src.core.data import collection
from src.core.schedule import queue_repository
from src.schedule.application import agenda, language_publications


@pytest.mark.parametrize("storage_version", [2, 3])
async def test_series_is_visible_on_the_day_its_part_was_moved(monkeypatch, storage_version):
    monkeypatch.setattr(settings, "storage_layout_version", storage_version)
    async def no_events(_entry):
        pass
    monkeypatch.setattr(queue_repository, "_publish_event", no_events)
    await collection("jobs").insert({"job_id": "render-en", "title": "Rough", "locale": "en-US",
                                     "video_id": "original", "category": "nodetech"})
    draft = {"id": "a" * 40, "job_id": "render-en", "account_alias": "en",
             "format": "9x16", "platform": "youtube"}
    rows = [{"at": f"2099-12-12T{hour}:00:00+00:00", "number": i, "manual": True}
            for i, hour in enumerate(("14", "16"), 1)]
    schedule = {"privacy": "private", "timezone": "America/La_Paz", "interval_minutes": 120}
    await queue_repository.enqueue_series(draft, rows, schedule, "request")
    moved = datetime(2099, 12, 13, 22, 30, tzinfo=timezone.utc)
    await queue_repository.adjust_series(queue_repository.series_entries(draft["id"]), 2, moved)
    page = agenda.list_agenda(from_at=datetime(2099, 12, 13, 4, tzinfo=timezone.utc),
                              until_at=datetime(2099, 12, 14, 4, tzinfo=timezone.utc))
    assert page.total == 1
    episode = page.episodes[0]
    assert episode.title == "Rough"
    assert [(e.part, e.locale) for e in episode.publication_events] == [(1, "en-US"), (2, "en-US")]
    assert episode.publication_events[1].scheduled_at == moved.isoformat()
    assert agenda.get_episode(episode.episode_id).publication_events[1].account_alias == "en"


@pytest.mark.parametrize("storage_version", [2, 3])
async def test_accounts_belong_to_one_language_and_dispatch_checks_identity(monkeypatch, storage_version):
    monkeypatch.setattr(settings, "storage_layout_version", storage_version)
    accounts = [
        {"platform": "youtube", "target_id": "yt-es", "alias": "spanish", "status": "ok"},
        {"platform": "tiktok", "target_id": "tt-pt", "alias": "portuguese", "status": "ok"},
    ]
    mappings = {"es-419": [{"platform": "youtube", "target_id": "yt-es"}],
                "pt-BR": [{"platform": "tiktok", "target_id": "tt-pt"}]}
    await publication_destinations.save("nodetech", mappings, accounts)
    with pytest.raises(ValueError, match="un solo idioma"):
        await publication_destinations.save("nodetech", {
            **mappings, "en-US": [{"platform": "youtube", "target_id": "yt-es"}],
        }, accounts)
    monkeypatch.setattr(language_publications, "validate_recording", lambda _job: "pt-BR")
    facade = SimpleNamespace(list_accounts=lambda: accounts)
    entry = SimpleNamespace(platform="tiktok", account_alias="portuguese", series_target_id="tt-pt")
    language_publications.validate_delivery({"category": "nodetech/rough"}, entry, facade)
    accounts[1]["target_id"] = "reconnected-other-account"
    with pytest.raises(ValueError, match="cambió"):
        language_publications.validate_delivery({"category": "nodetech"}, entry, facade)


async def test_multilingual_api_queues_a_full_video_and_shorts_with_independent_dates(tmp_path, monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock

    from fastapi import Depends, FastAPI
    from httpx import ASGITransport, AsyncClient

    from src.core import job_tracker
    from src.core.schedule import video_series
    from src.schedule.auth import require_schedule
    from src.schedule.language_api import build_router

    monkeypatch.setattr(settings, "storage_layout_version", 3)
    monkeypatch.setattr(settings, "renders_dir", tmp_path / "renders")
    settings.renders_dir.mkdir()
    recordings = {}
    for job_id, locale, fmt, size in (
        ("render-es", "es-419", "16x9", "160x90"),
        ("render-en", "en-US", "9x16", "90x160"),
        ("render-pt", "pt-BR", "9x16", "90x160"),
        ("render-zh", "zh-CN", "16x9", "160x90"),
    ):
        recording = settings.renders_dir / f"{job_id}.mp4"
        process = await asyncio.create_subprocess_exec(
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=s={size}:r=25",
            "-t", "6", "-c:v", "libx264", "-threads", "1", str(recording),
        )
        assert await process.wait() == 0
        job = {
            "job_id": job_id, "video_id": "one-episode", "title": "Rough", "stage": "packaged",
            "category": "nodetech/rough", "locale": locale, "revision": "reviewed",
            "format_paths": {fmt: str(recording)},
        }
        recordings[job_id] = job
        await collection("jobs").insert(job)

    monkeypatch.setattr(job_tracker, "get", recordings.get)
    monkeypatch.setattr(job_tracker, "get_summary", lambda job_id: {"locale": recordings[job_id]["locale"]})
    monkeypatch.setattr(language_publications, "get_video", lambda _video_id: object())
    monkeypatch.setattr(language_publications, "resolve_video", lambda *_: SimpleNamespace(
        publish_ready=True, edition_path=tmp_path / "approved"))
    monkeypatch.setattr(language_publications, "approved", lambda _path: True)
    monkeypatch.setattr(queue_repository, "_publish_event", AsyncMock())
    accounts = [
        {"platform": "youtube", "target_id": "yt-es", "alias": "spanish", "status": "ok"},
        {"platform": "youtube", "target_id": "yt-en", "alias": "english", "status": "ok"},
        {"platform": "tiktok", "target_id": "tt-en", "alias": "english-tt", "status": "ok"},
        {"platform": "tiktok", "target_id": "tt-pt", "alias": "portuguese", "status": "ok"},
        {"platform": "youtube", "target_id": "yt-zh", "alias": "mandarin", "status": "ok"},
    ]
    facade = SimpleNamespace(list_accounts=lambda: accounts, video_series_capabilities=AsyncMock(
        return_value={"max_duration_ms": 180000, "privacy": ["private"]},
    ))
    app = FastAPI()
    app.include_router(build_router(lambda: facade), dependencies=[Depends(require_schedule)])
    full = {"job_id": "render-es", "target_id": "yt-es", "platform": "youtube",
            "format": "16x9", "first": "2099-12-12T09:00", "privacy": "private"}
    parts = {"job_id": "render-en", "target_id": "yt-en", "platform": "youtube",
             "format": "9x16", "first": "2099-12-12T10:00", "privacy": "private",
             "split": True, "count": 2, "overrides": {"2": "2099-12-13T18:30"}}
    tiktok = {**parts, "target_id": "tt-en", "platform": "tiktok", "first": "2099-12-12T11:00"}
    portuguese = {**tiktok, "job_id": "render-pt", "target_id": "tt-pt", "first": "2099-12-12T12:00",
                  "overrides": {}}
    mandarin = {**full, "job_id": "render-zh", "target_id": "yt-zh", "first": "2099-12-12T13:00"}
    plan = {"job_id": "render-es", "deliveries": [full, parts, tiktok, portuguese, mandarin]}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        saved = await client.put("/language-destinations/nodetech", json={"assignments": {
            "es-419": [{"platform": "youtube", "target_id": "yt-es"}],
            "en-US": [{"platform": "youtube", "target_id": "yt-en"}, {"platform": "tiktok", "target_id": "tt-en"}],
            "pt-BR": [{"platform": "tiktok", "target_id": "tt-pt"}],
            "zh-CN": [{"platform": "youtube", "target_id": "yt-zh"}],
        }})
        assert saved.status_code == 200, saved.text
        preview = await client.post("/language-publications/preview", json=plan)
        assert preview.status_code == 200, preview.text
        assert [row["locale"] for row in preview.json()] == ["es-419", "en-US", "en-US", "pt-BR", "zh-CN"]
        assert [row["draft"]["short"] for row in preview.json()] == [False, True, False, False, False]
        prepared = await client.post("/language-publications/prepare", json=plan)
        assert prepared.status_code == 202, prepared.text
        for delivery, row in zip(plan["deliveries"], prepared.json()):
            delivery["series_id"] = row["draft"]["id"]
            if task := video_series._tasks.get(delivery["series_id"]):
                await asyncio.wait_for(task, timeout=20)
        scheduled = await client.post("/language-publications", json=plan)
        assert scheduled.status_code == 202, scheduled.text
        repeated = await client.post("/language-publications", json=plan)
        assert repeated.status_code == 202, repeated.text
        assert [r["entry_id"] for r in repeated.json()] == [r["entry_id"] for r in scheduled.json()]

    entries = scheduled.json()
    assert [(row["account_alias"], row["series_part"]) for row in entries] == [
        ("spanish", 1), ("english", 1), ("english", 2), ("english-tt", 1), ("english-tt", 2),
        ("portuguese", 1), ("portuguese", 2), ("mandarin", 1),
    ]
    assert [row["scheduled_at"] for row in entries] == [
        "2099-12-12T13:00:00+00:00", "2099-12-12T14:00:00+00:00", "2099-12-13T22:30:00+00:00",
        "2099-12-12T15:00:00+00:00", "2099-12-13T22:30:00+00:00",
        "2099-12-12T16:00:00+00:00", "2099-12-12T18:00:00+00:00", "2099-12-12T17:00:00+00:00",
    ]
    episode, = agenda.list_agenda().episodes
    assert [(event.locale, event.part) for event in episode.publication_events] == [
        ("es-419", None), ("en-US", 1), ("en-US", 1), ("pt-BR", 1), ("zh-CN", None),
        ("pt-BR", 2), ("en-US", 2), ("en-US", 2),
    ]

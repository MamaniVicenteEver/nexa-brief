"""Isolated admission, version reuse, original card and delivery regression tests."""
import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from PIL import Image, ImageDraw

from src.core import drafts, draft_thumbnails as thumbs
from src.core.draft_details import DraftDetails, PlatformDetails
from src.core.job import JobStage
from test_draft_thumbnails import sample_job


def picture(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1280, 720), "#203050")
    ImageDraw.Draw(image).rectangle((100, 100, 1000, 600), fill="#e0b060")
    image.save(path, "JPEG")


@pytest.mark.parametrize("template", ["promo-editorial", "lyrics-caution"])
def test_option_versions_reuse_and_resources(tmp_path, monkeypatch, template):
    job = sample_job(tmp_path, template)
    details = DraftDetails(song_name="Un gran momento", artist="Nexa")
    initial = thumbs.preview_manifest(job, details)
    options = initial["options"]
    options["B"]["text"] = "Otro momento"
    b_edit = thumbs.preview_manifest(job, details, options)
    assert initial["option_fingerprints"]["A"] == b_edit["option_fingerprints"]["A"]
    assert initial["option_fingerprints"]["B"] != b_edit["option_fingerprints"]["B"]
    calls = []
    async def capture(manifest, option, target):
        calls.append(option); picture(target)
    monkeypatch.setattr(thumbs, "_capture_svg", capture)
    monkeypatch.setattr("src.core.draft_thumbnail_assets.embedded_assets", AsyncMock(return_value={}))
    async def run():
        pair = await asyncio.gather(*(thumbs.capture_selected("isolation", job, details, "A", initial["options"]) for _ in range(2)))
        assert pair[0] == pair[1]
        a = pair[0]
        stat = a.stat()
        same_a = await thumbs.capture_selected("isolation", job, details, "A", b_edit["options"])
        assert same_a == a and a.stat().st_mtime_ns == stat.st_mtime_ns
        b = await thumbs.capture_selected("isolation", job, details, "B", b_edit["options"])
        assert b != a
        assert await thumbs.capture_selected("isolation", job, details, "B", b_edit["options"]) == b
        assert calls == ["A", "B"]
        from src.core.draft_thumbnail_delivery import update_card, card_path
        ma = thumbs.ThumbnailSet.model_validate(b_edit)
        ma.selected = "B"
        card = update_card(template, "isolation", ma, a)
        before = card.read_bytes()
        assert card_path(template) == card and card.suffix == ".webp"
        assert json.loads((card.parent / "current.json").read_text())["option"] == "A"
        options["B"]["design"]["darkness"] = 0.7
        assert thumbs.preview_manifest(job, details, options)["option_fingerprints"]["A"] == ma.option_fingerprints["A"]
        assert card.read_bytes() == before
    asyncio.run(run())
    options["A"]["text"] = "Texto nuevo"
    assert thumbs.preview_manifest(job, details, options)["option_fingerprints"]["A"] != initial["option_fingerprints"]["A"]
    (job.artifacts.config_json_path).write_text('{"changed":true}')
    assert thumbs.preview_manifest(job, details, options)["option_fingerprints"]["B"] != b_edit["option_fingerprints"]["B"]


@pytest.mark.asyncio
async def test_admission_edit_selection_render_and_delivery(tmp_path, monkeypatch, api_client):
    from src.core.data import collection
    from src.core.draft_thumbnail_delivery import prepare_delivery
    from src.core.schedule import engine, queue_repository
    from src.core.schedule.models import QueueSource
    job = sample_job(tmp_path, "promo-editorial")
    details = DraftDetails(song_name="Un gran momento", artist="Nexa", copies={
        o: PlatformDetails(title="Título", description="Descripción") for o in drafts.DEFAULT_RECORD_OUTPUTS})
    manifest = thumbs.ThumbnailSet.model_validate(thumbs.preview_manifest(job, details))
    draft = drafts.Draft(draft_id="isolation", template_id="promo-editorial", niche_id="promo_video_editorial",
                         original=True, status="prepared", details=details, thumbnails=manifest,
                         preview_url="/preview", created_at="2026-12-12", updated_at="2026-12-12")
    await collection("drafts").insert(draft.model_dump(mode="json")); drafts._save_job(draft.draft_id, job)
    assert drafts.can_render(draft, job)  # no JPG, admission remains possible
    updated = await drafts.update_thumbnail_option(draft, "B", text="Otro momento", design=manifest.options["B"].design)
    updated = await drafts.select_thumbnail(updated, "B")  # both decorators accept Draft
    assert updated.thumbnails.selected == "B"
    calls=[]
    async def capture(manifest, option, target):
        calls.append(option); picture(target)
    monkeypatch.setattr(thumbs, "_capture_svg", capture)
    monkeypatch.setattr("src.core.draft_thumbnail_assets.embedded_assets", AsyncMock(return_value={}))
    async def pipeline_run(j, **kw):
        assert j.artifacts.thumbnail_path.is_file() and calls == ["B"]
        return j.model_copy(update={"stage": JobStage.PACKAGED})
    monkeypatch.setattr(drafts.pipeline, "run", pipeline_run)
    from src.core import draft_recording
    job = await draft_recording.admit(updated, job, drafts.RenderOptions(formats=["16x9"]))
    result = await drafts.run_render(draft.draft_id, job)
    assert result.stage == JobStage.PACKAGED
    rendered = await drafts.get(draft.draft_id)
    assert rendered.status == "rendered"
    # A different post-render selection captures only A, never calls pipeline again.
    await collection("drafts").update(draft.draft_id, {"job_id": job.job_id})
    monkeypatch.setattr("src.presentation.api.routers.drafts._export_original", lambda _: None)
    response = await api_client.put(f"/api/v1/drafts/{draft.draft_id}/thumbnails", json={"option": "A"})
    assert response.status_code == 200 and response.json()["status"] == "rendered"
    a = await prepare_delivery(job.job_id, "youtube", "16x9")
    rendered = await drafts.select_thumbnail(rendered, "B")
    b = await prepare_delivery(job.job_id, "youtube", "16x9")
    assert a["option"] == "A" and b["option"] == "B" and a["version"] != b["version"]
    assert calls == ["B", "A"]
    response = await api_client.put(f"/api/v1/drafts/{draft.draft_id}/thumbnails/B",
        json={"text": rendered.thumbnails.options["B"].text, "design": rendered.thumbnails.options["B"].design})
    assert response.status_code == 200 and response.json()["status"] == "rendered"
    assert calls == ["B", "A"]
    assert (await prepare_delivery(job.job_id, "youtube", "9x16"))["sent"] is False
    ig = await prepare_delivery(job.job_id, "instagram", "9x16")
    assert Image.open(ig["path"]).size == (720, 1280)
    assert (await prepare_delivery(job.job_id, "tiktok", "9x16"))["capability"] == "video_frame"
    # The real queue engine with a fake connector freezes B before the upload.
    video = tmp_path / "video.mp4"; video.write_bytes(b"isolated video")
    monkeypatch.setattr(engine.job_tracker, "get", lambda _: {"file_paths": {"youtube": str(video)}, "format_paths": {"16x9": str(video)}})
    monkeypatch.setattr(engine.job_tracker, "get_summary", lambda _: details.model_dump())
    class FakeConnector:
        async def publish_video(self, *args, **kwargs):
            assert Path(kwargs["thumbnail_path"]) == Path(b["path"])
            snap = collection("queue_entries").get(entry.entry_id)["thumbnail_snapshot"]
            assert snap["option"] == "B" and snap["sha256"] == b["sha256"]
            from types import SimpleNamespace
            return SimpleNamespace(success=True, post_id="isolated", url="https://example.invalid/video", error=None)
    entry = await queue_repository.create(job.job_id, "youtube", "isolated", source=QueueSource.IMMEDIATE, format="16x9")
    await engine.publish_entry(FakeConnector(), entry)
    assert collection("queue_entries").get(entry.entry_id)["thumbnail_snapshot"]["version"] == b["version"]


def test_original_publication_preferences_live_in_profile(tmp_path, monkeypatch):
    from src.config.settings import settings
    from src.core import template_original as original
    bundled = tmp_path / "publish.json"
    bundled.write_text('{"song_name":"Bundled original"}')
    before = bundled.read_bytes()
    monkeypatch.setattr(settings, "storage_profile_dir", tmp_path)
    monkeypatch.setattr(settings, "storage_layout_version", 3)
    monkeypatch.setattr(original, "publish_path", lambda _: bundled)
    original._store().put("promo-editorial", {"music_asset_id": "keep-me"})
    details = DraftDetails(song_name="Profile original", artist="Artist")
    original.write_publish("promo-editorial", details, "promo", {"A": "Uno", "B": "Dos"}, "B")
    assert bundled.read_bytes() == before
    assert original._store().get("promo-editorial")["music_asset_id"] == "keep-me"
    assert original.read_publish("promo-editorial").song_name == "Profile original"
    assert original.read_thumbnail_selection("promo-editorial") == "B"
    assert original.read_thumbnail_texts("promo-editorial") == {"A": "Uno", "B": "Dos"}

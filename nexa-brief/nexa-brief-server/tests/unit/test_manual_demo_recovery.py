from pathlib import Path
import pytest
from src.adapters.recorder.infrastructure.playwright_ffmpeg_adapter import PlaywrightFFmpegAdapter
from src.core import drafts
from src.core.data import collection
from src.core.draft_details import DraftDetails, PlatformDetails
from src.core.job import Job, JobInput, JobStage

@pytest.mark.asyncio
async def test_manual_details_clear_prior_failed_preparation(monkeypatch):
    job = Job(input=JobInput(category_name="lyrics_video_caution"), stage=JobStage.HTML_GENERATED)
    draft = await drafts.create(template_id="lyrics-caution", niche_id="lyrics_video_caution", inputs=drafts.DraftInputs(), job=job)
    await collection("drafts").update(draft.draft_id, {"status": "preview_ready", "errors": ["old failure"]})
    drafts._running.discard(draft.draft_id)
    monkeypatch.setattr(drafts, "thumbnail_manifest", lambda *_args, **_kw: None)
    result = await drafts.save_details(draft.draft_id, DraftDetails(copies={"youtube": PlatformDetails(title="Title", description="Description")}))
    assert result.status == "prepared"
    assert result.errors == []
    assert result.details.copies["youtube"].title == "Title"

@pytest.mark.asyncio
async def test_browser_encoder_limits_output_to_requested_duration(monkeypatch, tmp_path: Path):
    calls = []
    async def capture(*args): calls.append(args)
    monkeypatch.setattr(PlaywrightFFmpegAdapter, "_run_ffmpeg", staticmethod(capture))
    await PlaywrightFFmpegAdapter()._encode(tmp_path / "raw.webm", tmp_path / "song.mp3", tmp_path / "video.mp4", crf=20, preset="fast", duration_seconds=2)
    args = calls[0]
    assert args[args.index("-t") + 1] == "2"

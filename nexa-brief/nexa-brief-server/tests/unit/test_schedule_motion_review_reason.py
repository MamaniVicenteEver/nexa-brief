"""Contract between recording admission and Agenda review reasons."""
from src.core import drafts
from src.core.draft_details import DraftDetails, PlatformDetails
from src.core.draft_thumbnails import ThumbnailOption, ThumbnailSet
from src.core.job import Job, JobArtifacts, JobInput, JobStage
from src.core.nodemotion.promo import readiness
from src.schedule.adapters.nodemotion import _readiness


def test_promo_missing_jpeg_is_not_misreported_when_review_fingerprint_is_stale(tmp_path, monkeypatch):
    html = tmp_path / "index.html"
    html.write_text("<title>synthetic preview</title>")
    job = Job(input=JobInput(category_name="synthetic"), stage=JobStage.HTML_GENERATED,
              artifacts=JobArtifacts(output_dir=tmp_path, html_path=html))
    copies = {output: PlatformDetails(title="Title", description="Description")
              for output in drafts.DEFAULT_RECORD_OUTPUTS}
    draft = drafts.Draft(draft_id="synthetic", template_id="promo-trendy", niche_id="synthetic",
        status="prepared", preview_url="/preview/synthetic", created_at="2026-01-01", updated_at="2026-01-01",
        details=DraftDetails(copies=copies), thumbnails=ThumbnailSet(fingerprint="0" * 20, selected="A",
        options={"A": ThumbnailOption(text="A"), "B": ThumbnailOption(text="B")}))
    session = {"state": "ready", "revision": 1, "approved_revision": 1,
               "reviewed_fingerprint": "old", "quality": {"passed": True}}
    row, raw_job = draft.model_dump(mode="json"), job.model_dump(mode="json")
    monkeypatch.setattr(readiness, "approved_for_recording", lambda _: False)
    state, reason = _readiness(row, raw_job, session)
    assert state == "needs_review"
    assert "aprobación editorial" in reason
    assert "miniatura" not in reason
    monkeypatch.setattr(readiness, "approved_for_recording", lambda _: True)
    assert _readiness(row, raw_job, session) == ("ready", None)


def test_publication_total_matches_actionable_distinct_videos(monkeypatch):
    from src.schedule.application import agenda
    def episode(ident, video, library):
        return agenda.Episode(episode_id=ident, title=ident, video_id=video, category="node_actualidad",
                              origin="legacy", status="rendered", version=1, stages={}, library_job_id=library)
    monkeypatch.setattr(agenda, "_episodes", lambda *_args, **_kw: [
        episode("current", "one", "job"), episode("duplicate", "one", "job"),
        episode("unavailable", "two", None),
    ])
    page = agenda.list_agenda()
    assert page.status_counts["ready_publish"] == 1
    assert page.total == 3  # Recorded history remains visible.
    actionable = agenda.list_agenda(status="ready_publish", actionable=True)
    assert {item.episode_id for item in actionable.episodes} == {"current", "duplicate"}

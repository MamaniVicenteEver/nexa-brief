from pathlib import Path

from src.core import content_registry
from src.core.explainer import production_templates, render_paths


def test_catalog_definition_snapshot_reuses_reads_and_refreshes_next_request(monkeypatch, tmp_path):
    calls = []

    def load_definitions(root):
        calls.append(root)
        yield {"id": "demo"}, root / "demo"

    monkeypatch.setattr(production_templates, "_read_definitions", load_definitions)
    with production_templates.catalog_definition_snapshot():
        first = list(production_templates.definitions(tmp_path))
        assert list(production_templates.definitions(tmp_path)) == first
        with production_templates.catalog_definition_snapshot():
            assert list(production_templates.definitions(tmp_path)) == first
        assert calls == [tmp_path]
    with production_templates.catalog_definition_snapshot():
        assert list(production_templates.definitions(tmp_path)) == first
    assert calls == [tmp_path, tmp_path]


def test_recording_inventory_shares_definitions_only_within_each_scan(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from src.schedule.application import recordings

    calls = []

    def load_definitions(root):
        calls.append(root)
        yield {"id": "demo"}, root / "demo"

    def videos():
        list(production_templates.definitions(tmp_path))
        list(production_templates.definitions(tmp_path))
        return []

    monkeypatch.setattr(production_templates, "_read_definitions", load_definitions)
    monkeypatch.setattr(recordings, "list_videos", videos)
    monkeypatch.setattr(recordings.workflows, "list_workflows", lambda: [])
    monkeypatch.setattr(recordings, "collection", lambda _: SimpleNamespace(list=lambda: []))
    recorder = SimpleNamespace(list_jobs=lambda active: [])

    assert recordings._inventory(recorder, ["9x16"]) == []
    assert recordings._inventory(recorder, ["9x16"]) == []
    assert calls == [tmp_path, tmp_path]


def test_video_details_do_not_read_resources_or_logs(monkeypatch):
    class Videos:
        def get(self, video_id):
            return {"video_id": video_id} if video_id == "present" else None

    class Details:
        def get(self, video_id):
            return {"recordings": {"full": {"duration": "full"}}}

    collections = []
    docs = []
    monkeypatch.setattr(content_registry, "_layout", lambda: None)
    monkeypatch.setattr(content_registry, "collection", lambda name: collections.append(name) or Videos())
    monkeypatch.setattr(content_registry, "documents", lambda name: docs.append(name) or Details())

    assert content_registry.get_video_details("present") == {"recordings": {"full": {"duration": "full"}}}
    assert content_registry.get_video_details("missing") is None
    assert collections == ["content_videos", "content_videos"]
    assert docs == ["content_video_details"]


def test_registered_renders_skip_previews_and_editions(monkeypatch, tmp_path):
    video = tmp_path / "video.mp4"
    video.touch()
    items = {
        "complete": {"duration": "full", "asset_ids": ["full"]},
        "preview": {"duration": "preview", "asset_ids": ["preview"]},
        "edition": {"duration": "full", "revision": "rev-1", "asset_ids": ["edition"]},
    }
    seen = []
    monkeypatch.setattr(content_registry, "get_video_details", lambda _: {"recordings": items})
    monkeypatch.setattr(content_registry, "resolve_resource", lambda asset: seen.append(asset) or video)

    assert render_paths._registered_full_renders(Path("present")) == [video]
    assert seen == ["full"]

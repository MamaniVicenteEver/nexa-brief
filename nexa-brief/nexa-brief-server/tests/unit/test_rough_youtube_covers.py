from io import BytesIO
from shutil import copy2
from types import SimpleNamespace

from fastapi import FastAPI
import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

from src.core.explainer import static_thumbnails, thumbnails
from src.core.explainer.catalog import TEMPLATES_DIR, load_video
from src.core.explainer.publishing import opening
from src.presentation.api.routers import explainer, showcase


@pytest.mark.asyncio
async def test_rough_preview_selection_and_recording_export_share_one_composition(tmp_path, monkeypatch):
    import anyio.to_thread

    async def inline(func, *args, **kwargs):
        return func(*args)

    monkeypatch.setattr(anyio.to_thread, "run_sync", inline)
    demo, _ = static_thumbnails.showcase_covers()
    episode = tmp_path / demo.name
    for name in ("manifest.json", "publish.json", "assets/storyboard.json",
                 "assets/media/preocupada.jpg", "assets/media/chat-juicio.png"):
        path = episode / name
        path.parent.mkdir(parents=True, exist_ok=True)
        copy2(demo / name, path)
    monkeypatch.setattr(opening, "TEMPLATES_DIR", tmp_path)
    monkeypatch.setattr(static_thumbnails, "storage", lambda _: tmp_path / "cover-storage")
    video = load_video(episode)
    assert video and video.design == "rough"
    monkeypatch.setattr(explainer, "_video_or_404", lambda _: video)
    monkeypatch.setattr(explainer, "get_recorder", lambda: SimpleNamespace(latest_for_video=lambda *_: None))
    app = FastAPI()
    app.include_router(explainer.router, prefix="/api/v1")
    app.dependency_overrides[explainer.require_internal] = lambda: None
    storyboard = episode / "assets/storyboard.json"
    opening_before = storyboard.read_bytes()
    publication_before = (episode / "publish.json").read_bytes()
    info = explainer._thumbnails(video)
    assert info.chosen == "C"
    assert [item.option for item in info.options] == ["A", "B", "C"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        previews = {}
        for item in info.options:
            assert item.url is None
            response = await client.get(item.preview_url)
            assert response.status_code == 200
            with Image.open(BytesIO(response.content)) as image:
                assert image.size == (1280, 720)
            previews[item.option] = response.content
        assert not static_thumbnails.storage(video).exists()

        choice = await client.put(f"/api/v1/explainer/videos/{video.video_id}/thumbnail", json={"option": "B"})
        assert choice.status_code == 200
        assert choice.json()["chosen"] == "B"
        assert not list(static_thumbnails.storage(video).glob("*.jpg"))

        variants = thumbnails.youtube_specs(video)
        selected = thumbnails.chosen_youtube_option(video, variants)
        published = static_thumbnails.export(video, variants, selected, tmp_path / "recording")
        assert published.read_bytes() == previews["B"]
        for item in explainer._thumbnails(video).options:
            downloaded = await client.get(item.url)
            assert downloaded.status_code == 200
            assert downloaded.content == previews[item.option]
    assert storyboard.read_bytes() == opening_before
    assert (episode / "publish.json").read_bytes() == publication_before


def test_showcase_keeps_rough_intros_and_serves_only_rough_cover_examples(tmp_path, monkeypatch):
    from src.adapters.showcase.filesystem import FilesystemShowcaseAdapter
    from src.core.showcase.service import ShowcaseService

    adapter = FilesystemShowcaseAdapter(tmp_path, TEMPLATES_DIR)
    builtins = adapter._builtin()
    monkeypatch.setattr(adapter, "get_design", builtins.get)
    service = ShowcaseService(adapter)
    catalog = service.catalog("rough")
    entries = {entry.id: entry for entry in catalog.entries}
    assert entries["rough.introv2"].preview_kind == "iframe"
    assert entries["common.tabloid"].preview_kind == "iframe"
    covers = next(group for group in catalog.groups if group.id == "youtube-covers")
    assert covers.components == ["rough.thumbnailV1", "rough.thumbnailV2", "rough.thumbnailTabloid"]
    assert all(not ident.startswith("common.thumbnail") for ident in entries)
    for ident in covers.components:
        assert entries[ident].data["intro_ref"] in entries
        assert service.preview("rough", ident, "16x9") == entries[ident].preview_url
        result = showcase.rough_cover_sample(ident)
        with Image.open(BytesIO(result.body)) as image:
            assert image.size == (1280, 720)

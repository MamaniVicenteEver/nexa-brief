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


def test_atlas_custom_cover_and_excluded_categories_use_their_expected_flows(tmp_path, monkeypatch):
    from dataclasses import replace

    demo, _ = static_thumbnails.showcase_covers()
    episode = tmp_path / demo.name
    for name in ("manifest.json", "publish.json", "assets/storyboard.json",
                 "assets/media/preocupada.jpg", "assets/media/chat-juicio.png"):
        path = episode / name
        path.parent.mkdir(parents=True, exist_ok=True)
        copy2(demo / name, path)
    monkeypatch.setattr(opening, "TEMPLATES_DIR", tmp_path)
    monkeypatch.setattr(static_thumbnails, "storage", lambda _: tmp_path / "cover-storage")
    original = load_video(episode)
    original_intros = thumbnails.intro_specs(original)
    monkeypatch.setattr(thumbnails, "intro_specs", lambda _: original_intros)
    atlas = replace(original, design="atlas", category_path="node_atlas")
    variants = thumbnails.youtube_specs(atlas)
    assert set(variants) == {"A", "B", "C"}
    assert variants["C"]["component"] == "atlas.thumbnailMap"
    assert variants["C"]["layout"]["renderer"] == "nodeatlas"
    # The card and export consume a frame produced by the Atlas engine.
    map_asset = tmp_path / "engine-map.jpg"
    Image.new("RGB", (1280, 720), "#386186").save(map_asset)
    original_c = static_thumbnails.jpeg(atlas, variants["C"])
    monkeypatch.setattr(static_thumbnails, "engine_map_path", lambda _: map_asset)
    with_map = thumbnails.youtube_specs(atlas)["C"]
    assert with_map["engine_map"] == map_asset
    assert static_thumbnails.fingerprint(atlas, variants["C"]) != static_thumbnails.fingerprint(atlas, with_map)
    assert static_thumbnails.jpeg(atlas, with_map) != original_c
    assert set(thumbnails.youtube_specs(atlas)["A"]) >= {"engine_map", "params"}
    impact = tmp_path / "impact-v1.jpg"
    Image.new("RGB", (1280, 720), "#956039").save(impact)
    refreshed = thumbnails.youtube_specs(atlas)
    assert refreshed["A"]["engine_map"] == refreshed["B"]["engine_map"] == map_asset
    assert refreshed["C"]["engine_map"] == impact
    assert static_thumbnails.fingerprint(atlas, refreshed["C"]) != static_thumbnails.fingerprint(atlas, with_map)
    with Image.open(BytesIO(static_thumbnails.jpeg(atlas, refreshed["C"]))) as rendered:
        assert rendered.size == (1280, 720)
        red, _, blue = rendered.getpixel((1268, 402))
        assert red > blue
    assert thumbnails.chosen_youtube_option(atlas, variants) == "C"
    thumbnails.choose_youtube(atlas, "B", variants)
    assert thumbnails.chosen_youtube_option(atlas, variants) == "B"
    preview = static_thumbnails.jpeg(atlas, variants["B"])
    assert not list(static_thumbnails.storage(atlas).glob("*.jpg"))
    exported = static_thumbnails.export(atlas, variants, "B", tmp_path / "recording")
    assert exported.read_bytes() == preview
    for category in ("node_actualidad", "node_motion/letras"):
        assert thumbnails.youtube_specs(replace(atlas, category_path=category)) == {}


def test_design_can_override_one_cover_and_default_without_copying_rough(tmp_path, monkeypatch):
    from dataclasses import replace

    demo, _ = static_thumbnails.showcase_covers()
    episode = tmp_path / demo.name
    for name in ("manifest.json", "publish.json", "assets/storyboard.json",
                 "assets/media/preocupada.jpg", "assets/media/chat-juicio.png"):
        path = episode / name
        path.parent.mkdir(parents=True, exist_ok=True)
        copy2(demo / name, path)
    monkeypatch.setattr(opening, "TEMPLATES_DIR", tmp_path)
    monkeypatch.setattr(static_thumbnails, "storage", lambda _: tmp_path / "selection")
    original = load_video(episode)
    intros = thumbnails.intro_specs(original)
    monkeypatch.setattr(thumbnails, "intro_specs", lambda _: intros)
    monkeypatch.setattr(static_thumbnails, "design_overrides", lambda design: {
        "default": "B",
        "C": {"component": "custom.thumbnailC", "intro_ref": "custom.intro",
              "layout": {"max_size": 70, "colors": {"accent": "#00ff00"}}},
    } if design == "custom" else {})
    video = replace(original, design="custom", category_path="node_history")
    variants = thumbnails.youtube_specs(video)
    assert variants["A"]["component"] == "rough.thumbnailV1"
    assert variants["B"]["component"] == "rough.thumbnailV2"
    assert variants["C"]["component"] == "custom.thumbnailC"
    assert variants["C"]["intro_ref"] == "custom.intro"
    assert variants["C"]["layout"]["max_size"] == 70
    assert variants["C"]["layout"]["colors"]["accent"] == "#00ff00"
    assert thumbnails.chosen_youtube_option(video, variants) == "B"
    _, samples = static_thumbnails.showcase_covers("custom", "node_history")
    assert samples["custom.thumbnailC"]["layout"] == variants["C"]["layout"]
    thumbnails.choose_youtube(video, "A", variants)
    assert thumbnails.chosen_youtube_option(video, variants) == "A"


def test_legacy_relative_media_path_creates_image_cover(tmp_path, monkeypatch):
    from dataclasses import replace

    demo, _ = static_thumbnails.showcase_covers()
    episode = tmp_path / demo.name
    episode.mkdir()
    for name in ("manifest.json", "publish.json"):
        copy2(demo / name, episode / name)
    media = episode / "assets/media"
    media.mkdir(parents=True)
    (media / "source.jpg").write_bytes(b"fixture")
    original = load_video(episode)
    video = replace(original, design="rough", edition_path=None)
    monkeypatch.setattr(thumbnails, "_package", lambda _: None)
    monkeypatch.setattr(thumbnails, "read_publish", lambda _: {
        "thumbnail_text": "TEST", "thumbnail_image": "assets/media/source.jpg"})
    monkeypatch.setattr(thumbnails, "kit_catalog", lambda: {
        "rough.introv1": {"name": "rough.introv1"},
        "rough.introv2": {"name": "rough.introv2"},
    })
    monkeypatch.setattr(thumbnails, "intro_params", lambda comp, text, *args, **kw: {
        "text": text, **({"src": kw["image_src"]} if kw.get("image_src") else {})})
    monkeypatch.setattr(thumbnails, "media_src", lambda folder, name: "/assets/media/" + name)
    variants = thumbnails.youtube_specs(video)
    assert set(variants) == {"A", "B", "C"}
    assert variants["B"]["params"]["image"] == "source.jpg"
    assert thumbnails._media_filename("../source.jpg") == ""
    assert thumbnails._media_filename("/assets/media/source.jpg") == ""


def test_incomplete_episode_has_provisional_covers_without_approving_package(tmp_path, monkeypatch):
    from dataclasses import replace

    demo, _ = static_thumbnails.showcase_covers()
    video = replace(load_video(demo), design="memorias", category_path="node_history",
                    title="Un título existente")
    monkeypatch.setattr(thumbnails, "intro_specs", lambda _: {})
    def invalid(_):
        raise ValueError("paquete editorial incompleto")
    monkeypatch.setattr(thumbnails, "_package", invalid)
    monkeypatch.setattr(static_thumbnails, "storage", lambda _: tmp_path / "covers")
    variants = thumbnails.youtube_specs(video)
    assert set(variants) == {"A", "B", "C"}
    assert all(spec["params"]["text"] == video.title for spec in variants.values())
    assert thumbnails.chosen_youtube_option(video, variants) == "C"
    assert not static_thumbnails.storage(video).exists()

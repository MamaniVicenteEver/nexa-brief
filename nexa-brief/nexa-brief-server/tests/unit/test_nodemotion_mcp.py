import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from src.core.agente.flow import StageError
from src.presentation.api.routers import agente, agent_motion, drafts, promos


def test_motion_catalog_preserves_native_groups_and_existing_catalog_contract():
    designs = agent_motion.catalog()["disenos"]
    assert {row["id"]: row["motion"]["group"] for row in designs} == {
        "promo-editorial": "promos", "promo-kinetic": "promos", "promo-trendy": "promos",
        "promo-dynamic": "promos", "promo-urban": "promos", "promo-sports": "promos",
        "promo-breaking": "promos", "promo-mono": "promos", "promo-pulse": "promos",
        "lyrics-neon": "letras",
    }
    catalog = asyncio.run(agente.list_catalog())
    assert all(row["id"] != "node_motion" for row in catalog["categorias"])
    assert catalog["motion_category"]["id"] == "node_motion"


@pytest.mark.asyncio
async def test_lyrics_admission_recovers_lost_response_without_new_draft(monkeypatch):
    rows = {}
    prepared = []

    @asynccontextmanager
    async def lock(_):
        yield

    async def create(request, *, song_notes, agent_creation):
        assert request.auto_render is None
        assert request.music_asset_id == "audio-1"
        assert request.template_inputs.media == {"background": ["image-1"]}
        assert request.template_inputs.media_kinds == {"background": ["image"]}
        assert song_notes == "Notas"
        rows[agent_creation["id"]] = {"mcp_creation": agent_creation}

    async def status(job_id):
        return {"job_id": job_id, "estado": "processing"}

    monkeypatch.setattr("src.core.explainer.runtime.named_lock", lock)
    monkeypatch.setattr(agent_motion, "_row", lambda workflow, ident: rows.get(ident))
    monkeypatch.setattr(drafts, "_create_draft", create)
    monkeypatch.setattr("src.core.nodemotion.shared.agent_context.eligible_song",
                        lambda asset_id: SimpleNamespace(asset_id=asset_id, track_name="Voz", artist="Artista", language="es"))
    monkeypatch.setattr("src.core.nodemotion.shared.agent_context.eligible_visual",
                        lambda kind, asset_id: (kind, asset_id) == ("image", "image-1"))
    monkeypatch.setattr(agent_motion, "status", status)
    monkeypatch.setattr(agent_motion, "_start_lyrics", prepared.append)

    body = agente.JobRequest(categoria="node_motion", diseno="lyrics-neon", tema="Piloto Neón",
                              detalles="Notas", music_asset_id="audio-1", image_asset_id="image-1")
    key = "a" * 48
    first = await agent_motion.create(body, key)
    assert first == await agent_motion.create(body, key)
    assert len(rows) == len(prepared) == 1 and agent_motion.creation_status(key)
    with pytest.raises(StageError) as error:
        await agent_motion.create(body.model_copy(update={"topic": "Otro tema"}), key)
    assert error.value.code == "ERR_INVALID_INPUT"


@pytest.mark.asyncio
async def test_editorial_admission_preserves_verified_executor_guard(monkeypatch):
    @asynccontextmanager
    async def lock(_):
        yield

    monkeypatch.setattr("src.core.explainer.runtime.named_lock", lock)
    monkeypatch.setattr(agent_motion, "_row", lambda *_: None)
    monkeypatch.setattr(promos.service, "agents", lambda: {"agents": [{"available": False}]})
    body = agente.JobRequest(categoria="node_motion", diseno="promo-editorial", tema="Piloto Editorial")
    with pytest.raises(StageError) as error:
        await agent_motion.create(body, "b" * 48)
    assert error.value.code == "ERR_UNAVAILABLE"


@pytest.mark.asyncio
async def test_promo_requires_exact_native_approval_before_ready(monkeypatch):
    row = {"state": "review", "revision": 3, "mcp_creation": {"title": "Piloto Editorial"},
           "quality": {"passed": True}, "draft_id": "0123456789ab"}

    async def draft_ready(draft_id, **kwargs):
        assert draft_id == row["draft_id"]
        return row["state"] == "ready", {"A": "Abre el juego", "B": "Sigue la jugada"}

    monkeypatch.setattr(agent_motion, "_parts", lambda _: ("promo", "native", row))
    monkeypatch.setattr(agent_motion, "_draft_ready", draft_ready)
    awaiting = await agent_motion.status("motion-p-" + "a" * 32)
    assert awaiting["human_approval_required"] and awaiting["revision"] == 3
    assert not awaiting["listo_para_grabar"]
    with pytest.raises(StageError):
        await agent_motion.result("motion-p-" + "a" * 32)
    row["state"] = "ready"
    result = await agent_motion.result("motion-p-" + "a" * 32)
    assert result["listo_para_grabar"] and not result["grabado"]


def test_bundled_editorial_metadata_is_bound_to_the_same_song(monkeypatch):
    from src.core import template_original

    class Assets:
        def get(self, template_id):
            assert template_id == "lyrics-neon"
            return {"music_asset_id": "bundled-song"}

    monkeypatch.setattr(template_original, "_store", Assets)
    assert template_original.prepared_details_for_music("lyrics-neon", "other-song") is None
    details = template_original.prepared_details_for_music("lyrics-neon", "bundled-song")
    assert details and details._thumbnail_texts.keys() == {"A", "B"}
    assert details.copies["youtube_shorts"].title


@pytest.mark.asyncio
async def test_neon_readiness_reads_the_persisted_transcript_reference(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from src.core import draft_thumbnails, drafts as core_drafts
    from src.core.nodemotion import service

    options = {option: SimpleNamespace(text=option) for option in ("A", "B")}
    draft = SimpleNamespace(thumbnails=SimpleNamespace(options=options), auto_render=None, errors=[],
                            preview_url="/preview", template_id="lyrics-neon")
    job = SimpleNamespace(artifacts=SimpleNamespace(lyrics_json=None))
    images = tmp_path / "image.jpg"
    images.touch()

    async def get(_):
        return draft

    monkeypatch.setattr(core_drafts, "get", get)
    monkeypatch.setattr(core_drafts, "load_job", lambda _: job)
    monkeypatch.setattr(core_drafts, "can_render", lambda *_: True)
    monkeypatch.setattr(draft_thumbnails, "image_path", lambda *_: images)
    monkeypatch.setattr(service, "lyrics_for_job", lambda _: {"segments": [{"text": "test"}]})
    assert (await agent_motion._draft_ready("native"))[0]
    monkeypatch.setattr(service, "lyrics_for_job", lambda _: {"segments": [{"text": ""}]})
    assert not (await agent_motion._draft_ready("native"))[0]


def test_lyrics_context_only_lists_node_motion_tracks_with_timed_vocals(monkeypatch, tmp_path):
    from src.core.library import asset_library
    from src.core.nodemotion.shared import agent_context

    clip = tmp_path / "song.mp3"
    clip.touch()

    def track(asset_id, **attrs):
        return SimpleNamespace(**{
            "asset_id": asset_id, "category": "node_motion", "category_id": "", "category_name": "", "resource_origins": [],
            "source": "upload", "bundled_key": "", "has_lyrics_cache": True, "track_name": asset_id,
            "display_name": asset_id, "artist": "Artista", "language": "es",
            "duration_seconds": 60, "license_note": "CC BY 4.0", **attrs,
        })

    candidates = [
        track("real"), track("instrumental"), track("bad"), track("demo", bundled_key="demo.mp3"),
        track("other", category="node_history"),
        track("removed", license_note="CC BY 4.0. DESCARTADA: no usar"), track("no_cache", has_lyrics_cache=False),
    ]
    data = {
        "real": {"metadata": {"model": "vocal"}, "segments": [{"words": [{"word": "private", "start": 0, "end": 1}]}]},
        "removed": {"metadata": {"model": "vocal"}, "segments": [{"words": [{"word": "unused", "start": 0, "end": 1}]}]},
        "instrumental": {"metadata": {"kind": "promo"}, "segments": [{"words": [{"word": "beat", "start": 0, "end": 1}]}]},
        "bad": {"metadata": {"model": "vocal"}, "segments": [{"words": [{"word": "without times"}]}]},
    }
    monkeypatch.setattr(asset_library, "search_assets", lambda kind, **kwargs: candidates)
    monkeypatch.setattr(asset_library, "get_music_entry",
                        lambda asset_id: next(record for record in candidates if record.asset_id == asset_id))
    monkeypatch.setattr("src.core.data.documents", lambda _: SimpleNamespace(all_documents=lambda: data))
    monkeypatch.setattr(asset_library, "resolve_music_path", lambda _: clip)

    view = agent_context.context("lyrics-neon", "audio")
    assert [entry["asset_id"] for entry in view["tracks"]] == ["real"]
    assert "private" not in str(view)
    assert agent_context.context("promo-editorial", "audio") is None
    assert agent_context.context("lyrics-neon", "script") is None
    script = agent_context.context("promo-editorial", "script")
    assert script["components"] and "images" not in script and "tracks" not in script


def test_promo_media_context_only_exposes_assets_resolvable_by_native_fetch(monkeypatch, tmp_path):
    import json

    from src.core.library import asset_library
    from src.core.nodemotion.shared import agent_context

    root = tmp_path
    monkeypatch.setattr("src.config.profile_layout.layout_for_settings", lambda _: SimpleNamespace(resources_dir=root))
    for asset_id, source, ready in [("clip-ready", "wikimedia", True), ("clip-broken", "wikimedia", False),
                                    ("clip-demo", "template", True)]:
        folder = root / "videos" / asset_id
        folder.mkdir(parents=True)
        resource = {
            "id": asset_id, "type": "video", "name": "Fútbol de barrio", "orientation": "landscape",
            "source": source, "file": "source.mp4", "ready_file": "hyperframes.mp4",
            "author": "Autora", "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "source_url": "https://example.com/assets", "duration_seconds": 8,
        }
        (folder / "resource.json").write_text(json.dumps(resource))
        (folder / "source.mp4").touch()
        if ready:
            (folder / "hyperframes.mp4").touch()
    monkeypatch.setattr(asset_library, "resolve_asset_path", lambda kind, asset_id: root / "videos" / asset_id / "source.mp4")

    context = agent_context.context("promo-editorial", "media", "futbol")
    assert [asset["asset_id"] for asset in context["videos"]] == ["clip-ready"]
    assert "team-win-2" not in {slot["id"] for slot in context["slots"]}
    assert "source.mp4" not in str(context)
    assert agent_context.context("promo-editorial", "media")["videos"] == []


@pytest.mark.parametrize(
    "name,scenes,slots",
    [("kinetic", 29, 0), ("trendy", 10, 12), ("dynamic", 19, 17),
     ("urban", 14, 6), ("sports", 18, 6), ("breaking", 44, 15),
     ("mono", 21, 9), ("pulse", 46, 18)],
)
def test_promo_packages_read_native_stage_contracts(name, scenes, slots):
    from src.core.nodemotion.shared.agent_context import context

    design = f"promo-{name}"
    brief = context(design, "brief")
    script = context(design, "script")
    media = context(design, "media")
    publication = context(design, "publication")
    assert brief["design_schema"]["properties"]["template"]["const"] == design
    assert len(script["components"]) == scenes
    assert len(media["slots"]) == slots and "tracks" not in media
    assert [(row["scene"], row["slot"]) for row in media["scene_slot_uses"]] == [
        (number, slot)
        for number, scene in enumerate(script["components"], 1)
        for slot in scene.get("media", [])
    ]
    assert publication["prompt_version"] and publication["thumbnail_design"]["A"]
    assert "promo_plan" in next(row["motion"]["required_inputs"] for row in agent_motion.catalog()["disenos"]
                                if row["id"] == design)


@pytest.mark.asyncio
async def test_promo_mcp_requires_external_copy_before_creating_a_native_session(monkeypatch):
    monkeypatch.setattr(promos.service, "agents", lambda: pytest.fail("MCP must not invoke an internal agent"))
    request = agente.JobRequest(categoria="node_motion", diseno="promo-dynamic", tema="La ciudad a otro ritmo")
    with pytest.raises(StageError) as error:
        await agent_motion.create(request, "c" * 48)
    assert error.value.code == "ERR_INVALID_INPUT"

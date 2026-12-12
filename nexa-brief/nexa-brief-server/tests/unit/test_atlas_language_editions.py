"""Atlas uses the shared editorial pipeline and retains its own native scene."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.config.settings import settings
from src.core.agente.unified_catalog import video_languages
from src.core.explainer.catalog import ExplainerVideo
from src.core.explainer.editions.external_editorial import editorial_context
from src.core.explainer.editions.external_submission import submit_external
from src.core.explainer.editions.io import active_revision, read, write
from src.core.explainer.editions.preview import edition_config
from src.core.explainer.editions.service import EditionService
from src.core.explainer.publishing.opening import CHOSEN_TO_OPTION

DEFINITION = Path(__file__).resolve().parents[2] / "src/designs/nodeatlas/atlas-news"
DESIGN = read(DEFINITION / "design.json")["id"]


def transcript(texts, starts, duration):
    return {"metadata": {"duration": duration}, "segments": [
        {"text": text, "words": [{"word": word, "start": start + offset * .4, "end": start + offset * .4 + .3}
                                   for offset, word in enumerate(text.split())]}
        for text, start in zip(texts, starts, strict=True)
    ]}


def package():
    return {
        "schema_version": 2, "category": "node_atlas", "preserve_opening": True,
        "thumbnail": {
            "chosen": "text_only", "kicker": "ATLAS",
            "text_only": {"lines": ["PUERTO", "ACTIVO"], "highlight": "ACTIVO", "pair_title": "A"},
            "with_image": {"text": "EL PUERTO", "pair_title": "B", "image": "port.png", "composition": "Right side"},
            "tabloid": {"text": "NUEVA RUTA", "pair_title": "C", "image": "port.png"},
        },
        "titles": {"youtube": [{"option": option, "text": title, "strategy": 1, "emotion": "Interés"}
                               for option, title in zip("ABC", ["El puerto abre", "Una nueva ruta", "Tráfico marítimo"])],
                   "chosen": "A", "facebook": {"title": "El puerto", "first_line": "La nueva ruta"},
                   "tiktok": {"caption": "El puerto"}},
        "description": {"hook": "El puerto abre", "context": "El puerto ahora opera.",
                        "chapters": [], "reflection": "Informe", "question": ""},
        "sources": ["Source: https://example.test/port"],
        "credits": ["Port image — Named Authority — CC BY 4.0 — https://example.test/port.png"],
        "tags": {"youtube": ["puerto"], "youtube_hashtags": [], "tiktok": [], "facebook": []},
        "pinned_comment": "La ruta del puerto.",
        "youtube_title": "El puerto abre", "youtube_description": "Fuente https://example.test/port",
    }


@pytest.mark.parametrize(("locale", "language", "first", "second", "label"), [
    ("en-US", "en", "The port is open again.", "Ships return to the route.", "Port open"),
    ("pt-BR", "pt", "O porto voltou a operar.", "Navios retomam a rota.", "Porto aberto"),
])
async def test_atlas_delivery_activates_localized_scene_and_native_packaging(
    tmp_path, monkeypatch, locale, language, first, second, label,
):
    profile = tmp_path / "profile"
    original = profile / "productions/nodeatlas/port-brief"
    stage_assets = original / "assets"
    write(profile / "profile.json", {"schema_version": 3, "id": "atlas-language-test"})
    monkeypatch.setattr(settings, "storage_profile_dir", profile)
    monkeypatch.setattr(settings, "storage_layout_version", 3)
    monkeypatch.setattr(settings, "data_dir", profile / "data")
    spanish = ["El puerto vuelve a operar.", "Los barcos retoman la ruta."]
    localized = [first, second]
    source_lyrics = transcript(spanish, [1., 12.], 26.)
    write(stage_assets / "script.json", {"title": "El puerto abre", "language": "es", "segments": [
        {"id": f"s{i}", "text": text} for i, text in enumerate(spanish, 1)
    ]})
    write(stage_assets / "lyrics.json", source_lyrics)
    write(stage_assets / "config.json", {"configs": [{"id": "default", "sceneUrl": "assets/scene.json"}]})
    source_scene = {
        "format": "atlas-v1", "duration": 26, "lang": "es", "outro": False,
        "places": {"Port": [-77.04, 38.9]}, "regions": {},
        "camera": [{"t": 0, "center": [-77.04, 38.9]}, {"t": "@barcos", "center": [-8, 40]}],
        "layers": [{"type": "arc", "from": "Port", "to": [1.1, 2.2], "t": "@barcos"}],
        "hud": [
            {"type": "city", "text": "Puerto activo", "at": "Port", "t": "@puerto", "out": "@operar:end"},
            {"type": "lower-title", "t": 0, "lines": [{"text": "Puerto activo", "size": 54}]},
            {"type": "bar-compare", "t": 1, "highlight": "Ruta", "steps": [
                {"t": "@barcos", "bars": [{"label": "Ruta", "value": 3.3}]},
            ]},
        ],
    }
    write(stage_assets / "scene.json", source_scene)
    (stage_assets / "media").mkdir()
    (stage_assets / "media/port.png").write_bytes(b"fixture")
    (original / "index.html").write_text("<html lang='es'></html>")
    write(original / "publish.json", package())
    write(original / "research.json", {"sources": [{"url": "https://example.test/port", "fact": "Fixture report"}]})
    video = ExplainerVideo("port-brief", original, DESIGN, "node_atlas", "El puerto abre", "ready", 26)
    calls = []

    async def tool(name, source, stage, edition):
        calls.append(name)
        if name == "voice":
            (stage / "song.mp3").write_bytes(b"fixture audio")
        elif name == "transcribe":
            for file in ("transcript-raw.json", "lyrics.json"):
                write(stage / file, transcript(localized, [1., 17.], 31.))
        else:
            raise AssertionError("Atlas editions must keep the native news sign-off.")

    service = EditionService(video_getter=lambda _: video, tools=SimpleNamespace(run=tool))
    monkeypatch.setattr("src.core.explainer.editions.service.probe_media", AsyncMock(return_value=(31., {"audio"})))
    render = AsyncMock()
    monkeypatch.setattr("src.core.explainer.thumbnails.render", render)
    prepared, _, _, edition = service._prepare(video.video_id, locale)
    assert [row["locale"] for row in video_languages(DESIGN, DEFINITION.parents[2] / "templates")["editions"]] == [
        "en-US", "pt-BR",
    ]
    assert edition.voice.voice == "Charon" and edition.persona_id == "atlas-newsroom"
    assert edition.transcription["language"] == language
    assert edition.transcription["tts_language"] == locale
    if locale == "pt-BR":
        assert edition.transcription["initial_prompt"].startswith("Noticiário internacional")
        assert edition.lexicon["UE"] == "União Europeia"
    context, _ = editorial_context(prepared.path, edition)
    strings = {key: (label if key.startswith("scene.") else first)
               for key in context["strings"]["entries"] if not key.startswith("seg.")}
    title = first
    proposal = {"locale": locale, "strings": strings, "cues": {}, "observations": [],
        "segments": [{"id": f"s{i}", "text": text, "delivery_note": "Neutral news delivery."}
                     for i, text in enumerate(localized, 1)],
        "publish": {"youtube": {"title": title, "description": "Source: https://example.test/port",
                               "tags": ["port"], "chapters": [], "pinned": "The port."},
                    "facebook": {"title": title, "description": first},
                    "instagram": {"title": title, "description": second},
                    "tiktok": {"caption": second, "hashtags": ["port"]}},
        "packaging": {"titles": [{"option": option, "text": text, "strategy": 1, "emotion": "Interest"}
                                 for option, text in zip("ABC", (title, second, label))],
                      "chosen_title": "A", "kicker": "ATLAS", "chosen_thumbnail": "text_only",
                      "text_only": {"lines": [label.upper()], "highlight": label.split()[-1].upper(), "pair_title": "A"},
                      "with_image": {"text": second, "pair_title": "B"},
                      "tabloid": {"text": label, "accent": label.split()[0], "pair_title": "C"}},
    }
    try:
        invalid = deepcopy(proposal)
        invalid["packaging"]["with_image"]["text"] = "one two three four five six"
        rejection = await submit_external(service, video.video_id, locale, context["source_revision"],
                                          context["source_hash"], invalid)
        assert not rejection["accepted"]
        assert "entre una y cinco palabras" in rejection["errors"]["packaging"][0]
        assert not service.repository.jobs(video.video_id, locale)

        result = await submit_external(service, video.video_id, locale, context["source_revision"],
                                       context["source_hash"], proposal)
        assert result["accepted"], result
        for task in tuple(service.tasks.values()):
            await task
        jobs = service.repository.jobs(video.video_id, locale)
        assert jobs[0]["status"] == "completed", jobs[0].get("error")
        folder = active_revision(original, locale)
        translated = read(folder / "scene.json")
        assert translated["places"] == source_scene["places"]
        assert translated["layers"][0]["to"] == source_scene["layers"][0]["to"]
        assert translated["hud"][0]["text"] == label and translated["lang"] == language
        assert 17 <= translated["camera"][1]["t"] <= 18
        assert translated["layers"][0]["t"] == translated["camera"][1]["t"]
        assert translated["hud"][1]["lines"] == [{"text": label, "size": 54}]
        chart = translated["hud"][2]
        assert chart["locale"] == locale
        assert chart["highlight"] == label
        assert chart["steps"] == [{
            "t": translated["camera"][1]["t"], "bars": [{"label": label, "value": 3.3}],
        }]
        assert read(stage_assets / "scene.json") == source_scene
        config = read(edition_config(stage_assets / "config.json", locale))["configs"][0]
        assert config["sceneUrl"].endswith("/scene.json") and config["audio"]["src"].endswith("/song-with-outro.mp3")
        assert calls == ["voice", "transcribe"]
        copy = read(folder / "publish.json")["youtube"]["description"]
        assert "Port image — Named Authority — CC BY 4.0 — https://example.test/port.png" in copy
        assert CHOSEN_TO_OPTION[read(folder / "publication.json")["thumbnail"]["chosen"]] == "A"
        render.assert_awaited_once()
    finally:
        await service.shutdown()

"""Check the public TITANES package without running providers."""

from pathlib import Path

import pytest

from src.config.settings import settings
from src.core.agent.registry import definition_file, definition_ids, localization_dir
from src.core.agente import designs
from src.core.agente.flow import StageError
from src.core.editions.schemas import DesignFormats, IdentityMarket, Localizable
from src.core.explainer.agent_context import prepare_design_context
from src.core.explainer.designs import load_design
from src.core.explainer.production_templates import definitions


def test_registered_identity_and_producer(tmp_path):
    adapter = designs.for_design("titanes")
    assert definition_ids(settings.templates_dir).count("titanes") == 1
    assert definition_file(settings.templates_dir, "titanes").parent == Path(__file__).resolve().parents[1]
    assert load_design("titanes").voice == adapter.voice_profile()["voice"] == "Alnilam"
    assert adapter.design_flow().next_input("escenas") == "publicacion"
    assert adapter.design_flow().review_formats == ["16x9", "9x16"]
    manifest, demo = next((definition, path) for definition, path in definitions(settings.templates_dir)
                          if definition["id"] == "titanes")
    assert manifest["category"] == "nodeeconomy"
    assert demo.name == "titanes-ibm"
    preparation = prepare_design_context(tmp_path, "titanes")
    assert (preparation / "entries/titanes.foto.json").is_file()
    assert (preparation / "entries/common.capas.json").is_file()


def test_scene_uses_only_registered_layers_and_submitted_media(tmp_path):
    adapter = designs.for_design("titanes")
    media = tmp_path / "assets/media"
    media.mkdir(parents=True)
    (media / "saturn-v.jpg").touch()
    plan = {"planos": [
        {"tipo": "titanes.introv1", "segundo": 0, "parametros": {"text": "LA CUENTA"}},
        {"tipo": "titanes.foto", "ancla": "el costo de la misión",
         "duracion": 6, "parametros": {"src": "saturn-v"}},
        {"tipo": "common.capas", "segundo": 12, "duracion": 6,
         "parametros": {"elenco": [{"id": "personaje", "asset": "ejecutivo", "pose": "de-pie"}]}},
    ]}
    result = adapter.assemble(tmp_path, {"topic": "Apolo"}, plan)
    assert result["beats"][1]["params"]["src"] == "assets/media/saturn-v.jpg"
    plan["planos"][2]["parametros"]["elenco"][0]["asset"] = "ejecutivo-revision"
    with pytest.raises(StageError):
        adapter.assemble(tmp_path, {"topic": "Apolo"}, plan)


def test_language_contracts_preserve_the_original_voice():
    root = localization_dir(settings.templates_dir, "titanes")
    market = IdentityMarket.model_validate_json((root / "identity/markets/es-419.json").read_text())
    spec = Localizable.model_validate_json((root / "localizable.json").read_text())
    formats = DesignFormats.model_validate_json((root / "formats.json").read_text())
    assert market.voice.voice == "Alnilam"
    assert spec.components["titanes.foto"].fields["src"].translate is False
    assert spec.components["common.capas"].fields["textos.*.texto"].translate is True
    assert "common.capas" in formats.supports["documental-largo"].components


def test_dramatic_scene_contract_is_shared(tmp_path):
    import json

    from src.designs.nodeeconomy.titanes.adapter.scenes import dramatic_scenes, shot

    package_catalog = definition_file(settings.templates_dir, "titanes", catalog=True)
    entries = {item["id"]: item for item in json.loads(package_catalog.read_text())["entries"]}
    producer_context = prepare_design_context(tmp_path, "titanes")
    for component, (_, scene) in dramatic_scenes().items():
        entry = entries[component]
        assert entry["label"] == scene["label"]
        result = shot(tmp_path, {"tipo": component, "segundo": 2, "duracion": 7,
                                 "parametros": entry["example"]}, "plano")
        assert result["params"] == entry["example"]
        assert (producer_context / "entries" / f"{component}.json").is_file()


def test_dramatic_scene_editable_cast_palette_and_archive(tmp_path):
    from src.designs.nodeeconomy.titanes.adapter.scenes import shot

    media = tmp_path / "assets/media"
    media.mkdir(parents=True)
    (media / "speaker-reaction.mp4").touch()
    params = {
        "title": "When the room answered",
        "line": "A pause before the response",
        "reaction": "applause",
        "archiveClip": "speaker-reaction",
        "start": 2,
        "set": "titanes-place-civic-square",
        "accent": "#A4BBC1",
        "cast": {"speaker": {"asset": "ejecutivo", "pose": "de-pie"}},
        "revealAt": 0.64,
    }
    item = {"tipo": "titanes.beforeTheApplause", "segundo": 4, "duracion": 8, "parametros": params}
    beat = shot(tmp_path, item, "plano")
    assert beat["params"]["archiveClip"] == "assets/media/speaker-reaction.mp4"
    assert beat["params"]["cast"] == params["cast"]
    assert beat["params"]["revealAt"] == 0.64

    for key, invalid in {"cast": {"speaker": {"asset": "ejecutivo-revision"}},
                         "set": "ejecutivo", "accent": "steel", "revealAt": 0.95,
                         "archiveClip": "absent-clip", "title": " "}.items():
        with pytest.raises(StageError):
            shot(tmp_path, {**item, "parametros": {**params, key: invalid}}, "plano")

"""Regression tests for Imperio's route into the shared flow."""

import hashlib
import json
from inspect import signature
from importlib import import_module

import pytest

from src.config.settings import settings
from src.core.agent.registry import definition_ids, packages
from src.core.agente import catalog, designs, publication
from src.core.agente.flow import StageError
from src.core.explainer.publishing import strategies


def test_package_preserves_public_identity_catalog_and_voice():
    package = packages(settings.templates_dir)["imperio"]
    adapter = designs.for_design("imperio")
    assert package.load_adapter() is adapter
    assert {"creation_key", "request_digest"} <= signature(adapter.create).parameters.keys()
    assert definition_ids(settings.templates_dir).count("imperio") == 1
    assert catalog.find("node_politics", "imperio")[1]["nombre"] == "Imperio"
    assert adapter.characters() == []
    assert not hasattr(adapter, "styles")
    assert not hasattr(adapter, "voices")
    assert adapter.design_flow().review_formats == ["16x9", "9x16"]
    assert adapter.design_flow().next_input("escenas") == "publicacion"
    assert adapter.design_flow().next_input("publicacion") == "listo"
    assert adapter.design_flow().research_limits == adapter.research_limits()
    assert adapter.design_flow().media_limits == adapter.media_limits()
    reference = json.loads(package.profile("narration").read_text())
    assert adapter.voice_profile() == json.loads((settings.templates_dir / reference["source"]).read_text())["voice"]
    assert adapter.voice_profile()["voice"] == "Charon"
    assert hashlib.sha256((package.root / "showcase/catalog.json").read_bytes()).hexdigest() == (
        "a7d22b77619139b3fe596b3729136710dfa70ac02eca44499d62e2989af3a30d"
    )


def test_mcp_scene_uses_real_media_and_original_openings(tmp_path):
    adapter = designs.for_design("imperio")
    record = {"topic": "A historical decision"}
    media = tmp_path / "assets/media"
    media.mkdir(parents=True)
    (media / "archivo.jpg").touch()
    intro = {"tipo": "imperio.introv2", "segundo": 0, "duracion": 8,
             "parametros": {"text": "ARCHIVO", "src": "archivo"}}
    date = {"tipo": "imperio.date", "ancla": "abril", "parametros": {"text": "ABRIL"}}
    plan = {"planos": [intro, date]}
    storyboard = adapter.assemble(tmp_path, record, plan)
    assert storyboard["family"] == "imperio"
    assert storyboard["beats"][0]["params"]["src"] == "assets/media/archivo.jpg"
    assert storyboard["beats"][1]["at"] == "abril"
    with pytest.raises(StageError):
        adapter.assemble(tmp_path, record, {"planos": [
            {**intro, "parametros": {"text": "ARCHIVO", "src": "../archivo.jpg"}},
        ]})
    with pytest.raises(StageError):
        adapter.assemble(tmp_path, record, {"planos": [{**intro, "tipo": "rough.introv2"}]})
    assert {piece["tipo"] for piece in adapter.brief(record, "escenas")["limites"]["piezas"]} >= {
        "imperio.campaign", "imperio.introv2", "common.tabloid", "common.question",
    }
    assert [option["componente"] for option in publication.thumbnail_components("imperio")] == [
        "imperio.introv1", "imperio.introv2", "common.tabloid",
    ]


def test_publication_persists_direct_producer_rules(tmp_path, monkeypatch):
    adapter = import_module("src.designs.nodepolitics.imperio.adapter.publication")
    record = {"category_path": "node_politics"}
    expected = strategies.resolve_editorial_rules("node_politics", "imperio").rules
    assert adapter.publication_rules(record, tmp_path) == expected

    def reject_resolution(*args, **kwargs):
        raise AssertionError("The original editorial rules should be reused")

    monkeypatch.setattr(strategies, "resolve_editorial_rules", reject_resolution)
    assert adapter.publication_rules(record, tmp_path) == expected


def test_direct_kit_creates_imperio_with_the_shared_engine(tmp_path, monkeypatch):
    import importlib.util
    import sys
    from types import SimpleNamespace

    tools = settings.templates_dir / "_tools/explainer-kit/tools"
    monkeypatch.syspath_prepend(str(tools))
    spec = importlib.util.spec_from_file_location("nexa_test_kit_imperio", tools / "kit.py")
    kit = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, kit)
    spec.loader.exec_module(kit)
    monkeypatch.setattr(kit, "production_root", lambda: tmp_path)
    monkeypatch.setattr(kit, "find_video", lambda video_id: None)
    monkeypatch.setattr(kit, "layout_for_settings", lambda _: SimpleNamespace(schema_version=2))
    monkeypatch.setattr(kit, "content_key", lambda _: "temporary-test")
    monkeypatch.setattr(kit.registro, "registrar", lambda *args, **kwargs: None)
    kit.cmd_new(SimpleNamespace(design="imperio", id="imperio-direct-test", title="Imperio",
                                folder="nodepolitics", force=False, minutes=2))
    root = tmp_path / "nodepolitics/imperio-direct-test"
    config = json.loads((root / "assets/config.json").read_text())["configs"][0]
    script = json.loads((root / "assets/script.json").read_text())
    storyboard = json.loads((root / "assets/storyboard.json").read_text())
    assert config["design"] == script["design"] == storyboard["family"] == "imperio"
    assert storyboard["beats"][0]["use"] == "imperio.title"
    assert "_tools/explainer-kit/engine/" in (root / "index.html").read_text()
    assert not (root / "engine").exists()

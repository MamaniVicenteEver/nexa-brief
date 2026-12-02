"""Exercise Binary's original contracts through the shared package flow."""

import hashlib
import json
from inspect import signature

import pytest

from src.config.settings import settings
from src.core.agent.registry import definition_file, definition_ids, packages
from src.core.agente import catalog, designs, publication
from src.core.agente.flow import StageError
from src.core.explainer.publishing.strategies import resolve_editorial_rules


def test_binary_package_keeps_catalog_voice_and_stage_contract():
    package = packages(settings.templates_dir)["binary"]
    adapter = designs.for_design("binary")
    assert adapter is package.load_adapter()
    assert catalog.find("node_history", "binary")[1]["requiere_personaje"] is False
    assert definition_ids(settings.templates_dir).count("binary") == 1
    assert {"creation_key", "request_digest"} <= signature(adapter.create).parameters.keys()
    path = definition_file(settings.templates_dir, "binary", catalog=True)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == (
        "cffe71a0ed612d29e3387fa485cac428c70c15a0e74ede1071669e51bc1c78ca"
    )
    engine = settings.templates_dir / "_tools/explainer-kit/designs/binary/design.json"
    assert adapter.voice_profile() == json.loads(engine.read_text())["voice"]
    assert adapter.voice_profile()["voice"] == "Charon"
    assert adapter.design_flow().review_formats == ["16x9", "9x16"]
    assert adapter.design_flow().next_input("escenas") == "publicacion"


def test_scene_plan_reuses_binary_glyph_and_archive_components(tmp_path):
    adapter = designs.for_design("binary")
    media = tmp_path / "assets/media"
    media.mkdir(parents=True)
    (media / "archive-photo.jpg").touch()
    intro = {"tipo":"binary.introv2","segundo":0,"duracion":8,
             "parametros":{"text":"ARCHIVO","src":"archive-photo"}}
    scene = adapter.assemble(tmp_path, {"topic":"Historia"}, {"planos":[intro]})
    assert scene["family"] == "binary"
    assert scene["beats"][0]["params"]["src"] == "assets/media/archive-photo.jpg"
    with pytest.raises(StageError):
        adapter.assemble(tmp_path, {"topic":"Historia"}, {"planos":[{**intro, "tipo":"imperio.introv2"}]})
    parts = {p["tipo"]:p for p in adapter.brief({"topic":"Historia"}, "escenas")["limites"]["piezas"]}
    assert parts["binary.timeline"]["especifica"] and "items" in parts["binary.timeline"]["requisitos_especificos"]
    assert [c["componente"] for c in publication.thumbnail_components("binary")] == [
        "binary.introv1", "binary.introv2", "common.tabloid"
    ]
    assert resolve_editorial_rules("node_history", "binary").rules.thumbnail.id == "thumb_two_modes_v2"


def test_direct_kit_preserves_binary_scaffold(tmp_path, monkeypatch):
    import importlib.util
    import sys
    from types import SimpleNamespace

    tools = settings.templates_dir / "_tools/explainer-kit/tools"
    monkeypatch.syspath_prepend(str(tools))
    spec = importlib.util.spec_from_file_location("nexa_test_kit_binary", tools / "kit.py")
    kit = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, kit)
    spec.loader.exec_module(kit)
    monkeypatch.setattr(kit, "production_root", lambda: tmp_path)
    monkeypatch.setattr(kit, "find_video", lambda _: None)
    monkeypatch.setattr(kit, "layout_for_settings", lambda _: SimpleNamespace(schema_version=2))
    monkeypatch.setattr(kit, "content_key", lambda _: "temporary-test")
    monkeypatch.setattr(kit.registro, "registrar", lambda *args, **kwargs: None)
    kit.cmd_new(SimpleNamespace(design="binary", id="binary-test", title="Archivo",
                                folder="nodehistory", force=False, minutes=2))
    root = tmp_path / "nodehistory/binary-test"
    config = json.loads((root / "assets/config.json").read_text())["configs"][0]
    plan = json.loads((root / "assets/storyboard.json").read_text())
    assert config["design"] == plan["family"] == "binary"
    assert plan["beats"][0]["use"] == "binary.title"
    assert "/_tools/explainer-kit/engine/" in (root / "index.html").read_text()
    assert not (root / "engine").exists()


def test_binary_shared_domain_components_require_anchored_subject_data(monkeypatch):
    import importlib.util
    import sys

    tools = settings.templates_dir / "_tools/explainer-kit/tools"
    monkeypatch.syspath_prepend(str(tools))
    spec = importlib.util.spec_from_file_location("nexa_test_check_binary", tools / "check_storyboard.py")
    checker = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, checker)
    spec.loader.exec_module(checker)
    rows = [
        {"use":"binary.timeline","b":{"at":"exact spoken anchor",
         "domain_reason":"The dated milestones correspond to the acts being narrated.",
         "params":{"items":[{"year":"1961","label":"Build"},{"year":"1989","label":"Open"}]}}},
        {"use":"binary.counter","b":{"at":"exact spoken anchor","params":{"value":"23:30","label":"Time"}}},
    ]
    assert checker.shared_domain_components({"design":"binary"}, rows) == set()
    config = {"design":"binary","assistant_shared_domain_components":True}
    assert checker.shared_domain_components(config, rows) == {"binary.timeline"}

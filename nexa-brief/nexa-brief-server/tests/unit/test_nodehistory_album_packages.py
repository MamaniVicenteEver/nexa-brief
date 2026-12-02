"""Keep the original archive designs connected to all three production entry points."""

import hashlib
import importlib.util
import json
import sys
from inspect import signature
from types import SimpleNamespace

import pytest

from src.config.settings import settings
from src.core.agent.registry import definition_file, definition_ids, packages
from src.core.agente import catalog, designs, publication
from src.core.agente.designs import rough_catalog
from src.core.agente.flow import StageError
from src.core.explainer.publishing.strategies import resolve_editorial_rules

CASES = [
    ("acuarela", "Tinta", "acuarela.photo", "src", "d8de09f13a66b9c712e2998914f04b4f2c7a00b6a407addc6f24e1cf6207139e"),
    ("carta", "Carta", "carta.nota", "src", "52dc502bc9bd985da9c1c106b22eb98f6ab099a623553ec8548e830417bc0230"),
    ("collage", "Hemeroteca", "collage.headline", "photo", "6febf180a47754d1ae0d8f8b23a0b120cf6064f1aede2277874bd899d52a4d8a"),
    ("cronica", "Crónica", "cronica.slide", "src", "3ee15dbc1d3b52b8ec9786b192b13c0aeca1f37a46754181d21370014419ded5"),
    ("enmienda", "Enmienda", "enmienda.document", "src", "7a3ad9dda2a2e5c51d248de53385e7cdd11db15beb0e2aadc775e4f5a3d5e198"),
    ("grunge", "Grunge", "grunge.photo", "src", "80c336b02f7bc71f3888c05cba58487ef98cda74951a2104aea61c3f05caf62b"),
    ("pelicula", "Película", "pelicula.photo", "src", "8b28c4fdc682b0bd420ed4ce08cc6c5e8166defd2be34e02e1cf6ab0253bd20c"),
    ("periodico", "Periódico", "periodico.photo", "src", "d6f01a474364de6282b90f3a8f8a4de96de0f9bd759b3b104c83a3c39121edcc"),
    ("pop", "Pop", "pop.frame", "src", "fde129e3f970d8fed91e4adc1867439831406583dbec8c4a45f34b8553468d7f"),
    ("memorias", "Memorias", "memorias.scene", "src", "27897a6b20ebd1a48768a8f93328536bf83adc1d4e88755b7a261d62ea41e320"),
]


@pytest.mark.parametrize("design,label,component,media_key,digest", CASES)
def test_mcp_and_showcase_use_the_original_catalog_and_voice(design, label, component, media_key, digest, tmp_path):
    package = packages(settings.templates_dir)[design]
    adapter = designs.for_design(design)
    assert package.load_adapter() is adapter
    entry = catalog.find("node_history", design)[1]
    assert entry["nombre"] == label and not entry["requiere_personaje"]
    assert definition_ids(settings.templates_dir).count(design) == 1
    assert {"creation_key", "request_digest"} <= signature(adapter.create).parameters.keys()
    path = definition_file(settings.templates_dir, design, catalog=True)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    engine = settings.templates_dir / "_tools/explainer-kit/designs" / design / "design.json"
    assert adapter.voice_profile() == json.loads(engine.read_text())["voice"]
    assert adapter.voice_profile()["voice"] == "Charon"
    assert adapter.design_flow().review_formats == ["16x9", "9x16"]
    assert adapter.design_flow().next_input("escenas") == "publicacion"

    record = {"design": design, "topic": "Historia documentada"}
    shots = adapter.brief(record, "escenas")["limites"]
    contracts = {piece["tipo"]: piece for piece in shots["piezas"]}
    assert contracts[component]["especifica"]
    assert media_key in contracts[component]["requisitos_especificos"]
    assert all(contracts[name]["especifica"] for name in json.loads(rough_catalog.storyboard_profile(design).read_text()))
    assert [x["componente"] for x in publication.thumbnail_components(design)] == [
        f"{design}.introv1", f"{design}.introv2", "common.tabloid",
    ]
    assert resolve_editorial_rules("node_history", design).rules.thumbnail.id == "thumb_two_modes_v2"

    photos = tmp_path / "assets/media"
    photos.mkdir(parents=True)
    (photos / "archive-photo.jpg").touch()
    scene = adapter.assemble(tmp_path, record, shots["formato"])
    assert scene["family"] == design
    assert scene["beats"][1]["params"][media_key] == "assets/media/archive-photo.jpg"
    wrong = {"planos": [{**shots["formato"]["planos"][0], "tipo": "binary.introv1"}]}
    with pytest.raises(StageError):
        adapter.assemble(tmp_path, record, wrong)


@pytest.mark.parametrize("design", [case[0] for case in CASES])
def test_direct_producer_scaffold_uses_the_shared_engine(design, tmp_path, monkeypatch):
    tools = settings.templates_dir / "_tools/explainer-kit/tools"
    monkeypatch.syspath_prepend(str(tools))
    spec = importlib.util.spec_from_file_location("nexa_test_history_album_kit", tools / "kit.py")
    kit = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, kit)
    spec.loader.exec_module(kit)
    monkeypatch.setattr(kit, "production_root", lambda: tmp_path)
    monkeypatch.setattr(kit, "find_video", lambda _: None)
    monkeypatch.setattr(kit, "layout_for_settings", lambda _: SimpleNamespace(schema_version=2))
    monkeypatch.setattr(kit, "content_key", lambda _: "temporary-test")
    monkeypatch.setattr(kit.registro, "registrar", lambda *args, **kwargs: None)

    kit.cmd_new(SimpleNamespace(design=design, id="archive-test", title="Archivo",
                                folder="nodehistory", force=False, minutes=2))

    root = tmp_path / "nodehistory/archive-test"
    config = json.loads((root / "assets/config.json").read_text())["configs"][0]
    plan = json.loads((root / "assets/storyboard.json").read_text())
    assert "assistant_shared_domain_components" not in config
    assert config["design"] == plan["family"] == design
    assert plan["beats"][0]["use"] == f"{design}.title"
    assert "/_tools/explainer-kit/engine/" in (root / "index.html").read_text()
    assert not (root / "engine").exists()

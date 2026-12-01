"""Contract checks for the packaged Cara a Cara design."""

import importlib
import json
from pathlib import Path

from src.config.settings import settings
from src.core.agent.registry import definition_file, packages
from src.core.agente import designs
from src.core.explainer import cara_a_cara_production


def test_package_is_shared_by_agent_showcase_and_producer():
    package = packages(settings.templates_dir)["cara-a-cara"]
    adapter = designs.for_design("cara-a-cara")
    assert adapter is importlib.import_module("src.designs.nodeactualidad.cara-a-cara.adapter")
    assert definition_file(settings.templates_dir, "cara-a-cara") == package.root / "design.json"
    catalog = definition_file(settings.templates_dir, "cara-a-cara", catalog=True)
    assert catalog == package.root / "showcase/catalog.json"
    assert json.loads(catalog.read_text())["revision"] == package.manifest["revision"]
    profile = json.loads(package.profile("characters").read_text())
    assert set(profile["characters"]) == cara_a_cara_production.CHARACTERS
    assert {row["id"] for row in adapter.characters()} == set(profile["characters"])
    for character in profile["characters"]:
        assert cara_a_cara_production.identity(character)["voz"]["nombre"]


def test_flow_preserves_script_publication_and_scene_contract():
    adapter = designs.for_design("cara-a-cara")
    flow = adapter.design_flow()
    assert flow.review_formats == ["9x16"]
    assert [flow.next_input(stage) for stage in ("investigacion", "guion", "medios")] == ["guion", "medios", "escenas"]
    assert adapter.research_limits() == flow.research_limits
    assert adapter.media_limits() == flow.media_limits
    rec = {"topic": "Comparar eclipses", "description": "", "character_id": "nara",
           "target_minutes": 2, "short_test": True, "category_path": "nodeactualidad"}
    script = adapter.brief(rec, "guion")
    assert "Nara" in script["instrucciones"]
    assert script["limites"]["publicacion_max_caracteres"] == cara_a_cara_production.PUBLICATION_LIMITS
    scenes = adapter.brief(rec, "escenas")
    assert scenes["limites"]["poses"] == cara_a_cara_production.visual_contract("nara")["poses"]
    for stage in ("investigacion", "guion", "medios", "escenas"):
        assert "<!-- fragment -->" not in adapter.brief(rec, stage)["instrucciones"]


async def _restore_packaged_contract(tmp_path, journal_key):
    from types import SimpleNamespace
    from src.adapters.showcase.engine_production import RegisteredEngineProduction

    templates = tmp_path / "src/templates"
    templates.mkdir(parents=True)
    package = templates.parent / "designs/nodeactualidad/cara-a-cara"
    (package / "showcase").mkdir(parents=True)
    manifest = {"id": "cara-a-cara", "revision": "revised"}
    (package / "design.json").write_text(json.dumps(manifest))
    (package / "showcase/catalog.json").write_text('{}')
    adapter = SimpleNamespace(templates=templates, store=None)
    service = RegisteredEngineProduction(adapter, SimpleNamespace(runtime_dir=tmp_path / "runtime"))
    journal_path = tmp_path / "journal.json"
    old_manifest = {"id": "cara-a-cara", "revision": "original"}
    await service._restore(journal_path, {"files": {journal_key: old_manifest}, "states": {}, "plan": None})
    assert json.loads((package / "design.json").read_text()) == old_manifest
    assert not (templates / "_tools/design-definitions/cara-a-cara/design.json").exists()


def test_recovery_resolves_packaged_and_historical_journals(tmp_path):
    import asyncio
    asyncio.run(_restore_packaged_contract(tmp_path / "new", "contract/cara-a-cara/design.json"))
    asyncio.run(_restore_packaged_contract(tmp_path / "old", "_tools/design-definitions/cara-a-cara/design.json"))

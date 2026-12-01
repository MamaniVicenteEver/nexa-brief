"""Regression coverage for the packaged Atlas Neón design."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from src.config.settings import settings
from src.core.agent.registry import definition_file, definition_ids, packages
from src.core.agente import designs
from src.core.agente.designs import rough, rough_catalog


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_package_registers_public_identity_and_shared_voice():
    package = packages(settings.templates_dir)["atlas"]
    adapter = designs.for_design("atlas")
    assert adapter is package.load_adapter()
    assert definition_ids(settings.templates_dir).count("atlas") == 1
    assert definition_file(settings.templates_dir, "atlas", catalog=True) == package.root / "showcase/catalog.json"
    assert adapter.design_flow().review_formats == ["16x9", "9x16"]
    assert adapter.design_flow().next_input("escenas") == "publicacion"
    engine = settings.templates_dir / "_tools/explainer-kit/designs/atlas/design.json"
    assert adapter.voice_profile() == json.loads(engine.read_text())["voice"]
    assert adapter.voice_profile()["voice"] == "Charon"
    assert hashlib.sha256((package.root / "showcase/catalog.json").read_bytes()).hexdigest() == "6a0fdba9245b6864a1bdc59a7950ea0bd31e4d7833fea660fd5ba48e539ca48b"


def test_instructions_and_storyboard_match_original(tmp_path):
    adapter = designs.for_design("atlas")
    record = {"topic":"Baseline Atlas", "description":"Visual parity", "target_minutes":2,
              "short_test":True, "design":"atlas", "narrative_id":None}
    briefs = {stage: adapter.brief(record, stage) for stage in ("investigacion", "guion", "medios", "escenas")}
    assert digest(briefs) == "205c7ee20767b68a0849a10be22960dd1e6c5acde4ebbb009a5aadb28ad2c168"
    plan = {"planos":[{"tipo":"atlas.introv1", "segundo":0, "duracion":5, "parametros":{"text":"BASELINE"}},
                       {"tipo":"atlas.country", "ancla":"a spoken phrase", "parametros":{"country":"Germany", "label":"Germany"}}]}
    assert digest(adapter.assemble(tmp_path, record, plan)) == "73a68b6f12e12bf63fe66a0c2ee3742fb4b3e13e10e308dae2d85af0b3ccbf07"
    assert "atlas.country" in rough_catalog.components("atlas")
    assert "rough.introv1" in rough_catalog.components("rough")
    assert rough.assemble(tmp_path, record, plan, family="atlas") == adapter.assemble(tmp_path, record, plan)


def test_publication_rules_are_frozen_on_first_use(tmp_path, monkeypatch):
    from importlib import import_module
    from src.core.explainer import catalog
    from src.core.explainer.publishing import strategies
    module = import_module("src.designs.nodeatlas.atlas-neon.adapter.publication")
    video = SimpleNamespace(path=tmp_path, category_path="node_atlas", design="atlas")
    monkeypatch.setattr(catalog, "get_video", lambda ident: video)
    expected = strategies.resolve_for_video(video).rules
    first = module.publication_rules({"video_id":"test"}, tmp_path)
    assert first == expected
    def fail(*args, **kwargs):
        raise AssertionError("resumed work must use frozen publication rules")
    monkeypatch.setattr(strategies, "resolve_editorial_rules", fail)
    assert module.publication_rules({"video_id":"test"}, tmp_path) == first


def test_storyboard_audits_packaged_catalog(tmp_path, monkeypatch):
    import importlib.util
    import sys
    tools = settings.templates_dir / "_tools/explainer-kit/tools"
    monkeypatch.syspath_prepend(str(tools))
    spec = importlib.util.spec_from_file_location("neon_storyboard_check", tools / "check_storyboard.py")
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    target = tmp_path / "assets/components/catalog.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"comps":[{"name":"atlas.country"}, {"name":"local.missing"}]}))
    storyboard = {"beats":[{"use":"atlas.country"}, {"use":"local.missing"}]}
    assert checker.unpublished_local_components(tmp_path, "atlas", storyboard) == ["local.missing"]


def test_opening_review_uses_design_frame_preparation(tmp_path, monkeypatch):
    import asyncio
    from src.core.agente import review
    seen = []
    async def inspect(root, times, *, strict, orientation="16x9", prepare=None):
        seen.append((orientation, prepare))
        return {t: b"frame" for t in times}, []
    monkeypatch.setattr(review, "inspect_video", inspect)
    monkeypatch.setattr(review, "is_empty_frame", lambda frame: False)
    adapter = designs.for_design("atlas")
    asyncio.run(rough._inspect_opening(tmp_path, [3.0], adapter.REVIEW_FORMATS, prepare=adapter.prepare_review))
    assert seen == [("16x9", adapter.prepare_review), ("9x16", adapter.prepare_review)]

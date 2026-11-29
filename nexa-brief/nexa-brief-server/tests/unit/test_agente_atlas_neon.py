"""Atlas Neón uses its own catalog and the shared validated storyboard format."""
import pytest

from src.core.agente.designs import atlas_neon, rough_catalog
from src.core.agente.flow import StageError


def test_catalog_is_design_specific():
    entries = rough_catalog.components("atlas")
    assert "atlas.introv1" in entries and "atlas.country" in entries
    assert "rough.introv1" not in entries
    assert "rough.introv1" in rough_catalog.components()


def test_scene_plan_preserves_atlas_parameters(tmp_path):
    plan = {"planos": [
        {"tipo": "atlas.introv1", "segundo": 0, "duracion": 5,
         "parametros": {"text": "A VERIFIED STORY"}},
        {"tipo": "atlas.country", "ancla": "a spoken phrase",
         "parametros": {"country": "Germany", "label": "Germany"}},
    ]}
    result = atlas_neon.assemble(tmp_path, {"topic": "A geographic story"}, plan)
    assert result["family"] == "atlas"
    assert result["beats"][1]["at"] == "a spoken phrase"
    assert result["beats"][1]["params"]["country"] == "Germany"


def test_scene_rejects_other_designs_and_unknown_parameters(tmp_path):
    root = {"topic": "Geography"}
    wrong = {"planos": [{"tipo": "rough.introv1", "segundo": 0,
                         "parametros": {"text": "TITLE"}}]}
    with pytest.raises(StageError):
        atlas_neon.assemble(tmp_path, root, wrong)
    invalid = {"planos": [{"tipo": "atlas.introv1", "segundo": 0,
                           "parametros": {"text": "TITLE", "unknown": True}}]}
    with pytest.raises(StageError):
        atlas_neon.assemble(tmp_path, root, invalid)


def test_scene_instructions_use_atlas_catalog():
    brief = atlas_neon.brief({"topic": "Geography"}, "escenas")
    types = {entry["tipo"] for entry in brief["limites"]["piezas"]}
    assert "atlas.introv1" in types and "atlas.country" in types
    assert "rough.introv1" not in types
    assert atlas_neon.REVIEW_FORMATS == ("16x9", "9x16")


def test_create_requests_atlas_engine_and_preserves_creation_identity(tmp_path):
    import asyncio
    import json
    from src.core.agente import flow

    class Producer:
        def __init__(self):
            self.record = {"production_id": "p", "video_id": "video", "target_minutes": 2,
                           "topic": "Geography", "category_path": "node_atlas", "design": "atlas"}
            self.commands = []
            self.submitted = None

        async def submit(self, **kwargs):
            self.submitted = kwargs
            return dict(self.record)

        async def _update(self, production_id, **kwargs):
            self.record.update(kwargs)

        def get(self, production_id):
            return dict(self.record)

        def _root(self, record):
            return tmp_path

        async def _kit(self, arguments):
            self.commands.append(arguments)
            assets = tmp_path / "video" / "assets"
            assets.mkdir(parents=True)
            (assets / "config.json").write_text(json.dumps({"configs": [{"design": "atlas"}]}))
            return 0, "ok"

        def _prepare_video(self, record, root):
            assert root == tmp_path / "video"

    producer = Producer()
    record = asyncio.run(atlas_neon.create(producer, category="node_atlas", design="atlas",
                                          topic="Geography", description="", minutes=2,
                                          short=True, character=None, creation_key="a" * 48,
                                          request_digest="b" * 64))
    assert record["agente_stage"] == "investigacion"
    assert producer.commands[0][:3] == ["new", "atlas", "video"]
    assert producer.submitted["mcp_creation_key"] == "a" * 48
    config = json.loads((tmp_path / "video/assets/config.json").read_text())
    assert "assistant_shared_domain_components" not in config["configs"][0]
    assert producer.submitted["not_before"] == flow.FAR_FUTURE


def test_real_kit_scaffolds_atlas_in_isolated_directory(tmp_path, monkeypatch):
    import importlib.util
    import json
    import sys
    from pathlib import Path
    from types import SimpleNamespace
    from src.config.settings import settings

    kit_root = settings.templates_dir / "_tools/explainer-kit"
    monkeypatch.syspath_prepend(str(kit_root / "tools"))
    spec = importlib.util.spec_from_file_location("nexa_test_kit_atlas", kit_root / "tools/kit.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        monkeypatch.setattr(module, "production_root", lambda: tmp_path)
        monkeypatch.setattr(module, "find_video", lambda video_id: None)
        monkeypatch.setattr(module, "layout_for_settings", lambda settings: SimpleNamespace(schema_version=2))
        monkeypatch.setattr(module, "content_key", lambda path: "temporary-test")
        monkeypatch.setattr(module.registro, "registrar", lambda *args, **kwargs: None)
        module.cmd_new(SimpleNamespace(design="atlas", id="atlas-test", title="Atlas test",
                                       folder="node_atlas", force=False, minutes=2))
        root = tmp_path / "node_atlas/atlas-test"
        config = json.loads((root / "assets/config.json").read_text())
        assert config["configs"][0]["design"] == "atlas"
        assert (root / "assets/script.json").is_file()
        assert (root / "assets/storyboard.json").is_file()
    finally:
        sys.modules.pop(spec.name, None)


def test_opening_review_checks_both_formats_and_rejects_occlusion(tmp_path, monkeypatch):
    import asyncio
    from src.core.agente import review
    from src.core.agente.designs import rough

    seen = []
    async def inspect(root, times, *, strict, orientation="16x9"):
        seen.append(orientation)
        return {t: b"frame" for t in times}, ([times[0]] if orientation == "9x16" else [])

    monkeypatch.setattr(review, "inspect_video", inspect)
    monkeypatch.setattr(review, "is_empty_frame", lambda frame: False)
    with pytest.raises(StageError):
        asyncio.run(rough._inspect_opening(tmp_path, [1.0], atlas_neon.REVIEW_FORMATS))
    assert seen == ["16x9", "9x16"]

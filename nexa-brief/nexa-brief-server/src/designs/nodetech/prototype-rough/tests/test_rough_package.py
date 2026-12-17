import json
from src.config.settings import settings
from src.core.agent.registry import definition_file, packages
from src.core.agente.designs import for_design, rough

def test_definition_and_flow_resolve_to_package():
    package = packages(settings.templates_dir)["rough"]
    adapter = for_design("rough")
    assert definition_file(settings.templates_dir, "rough") == package.root / "design.json"
    assert definition_file(settings.templates_dir, "rough", catalog=True) == package.root / "showcase/catalog.json"
    assert adapter.design_flow().scene_schema == "explainer-storyboard"
    profile = json.loads(package.profile("narration").read_text())
    assert "voice" in json.loads((settings.templates_dir / profile["source"]).read_text())

def test_briefs_match_shared_original_for_short_and_long():
    adapter = for_design("rough")
    for minutes in (2, 10):
        record = {"topic": "Ejemplo", "description": "Tema", "target_minutes": minutes, "short_test": minutes == 2}
        for stage in ("investigacion", "guion", "medios", "escenas"):
            assert adapter.brief(record, stage) == rough.brief(record, stage)

def test_gallery_matches_kit_and_localization():
    package = packages(settings.templates_dir)["rough"]
    kit = json.loads((settings.templates_dir / "_tools/explainer-kit/catalog.json").read_text())
    gallery = json.loads((package.root / "showcase/catalog.json").read_text())
    local = json.loads((package.root / "localization/localizable.json").read_text())
    assert gallery["revision"] == package.manifest["revision"]
    for name in ("modelDuel", "agentRun", "evalLoop", "contextLens", "computeBudget", "decision"):
        key = "rough." + name
        entry, = [e for e in gallery["entries"] if e["id"] == key]
        component, = [e for e in kit["comps"] if e["name"] == key]
        assert component["params"] == entry["params"]
        assert local["components"][key]["fields"].keys() == entry["params"].keys()


def test_direct_producer_scaffolds_rough(tmp_path, monkeypatch):
    import importlib.util
    import sys
    from types import SimpleNamespace
    kit_root = settings.templates_dir / '_tools/explainer-kit'
    monkeypatch.syspath_prepend(str(kit_root / 'tools'))
    spec = importlib.util.spec_from_file_location('nexa_test_kit_rough', kit_root / 'tools/kit.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        monkeypatch.setattr(module, 'production_root', lambda: tmp_path)
        monkeypatch.setattr(module, 'find_video', lambda video_id: None)
        monkeypatch.setattr(module, 'layout_for_settings', lambda settings: SimpleNamespace(schema_version=2))
        monkeypatch.setattr(module, 'content_key', lambda path: 'temporary-test')
        monkeypatch.setattr(module.registro, 'registrar', lambda *args, **kwargs: None)
        module.cmd_new(SimpleNamespace(design='rough', id='rough-test', title='Rough test',
                                       folder='node_tech', force=False, minutes=2))
        root = tmp_path / 'node_tech/rough-test'
        config = json.loads((root / 'assets/config.json').read_text())
        assert config['configs'][0]['design'] == 'rough'
        assert (root / 'assets/script.json').is_file()
        assert (root / 'assets/storyboard.json').is_file()
    finally:
        sys.modules.pop(spec.name, None)

def test_review_waits_for_fonts_before_seeking():
    import asyncio
    calls = []
    class Page:
        async def wait_for_function(self, expression, *, timeout):
            calls.append(('wait', expression, timeout))
        async def evaluate(self, expression):
            calls.append(('evaluate', expression))
    asyncio.run(for_design('rough').prepare_review(Page()))
    assert calls[0][0] == 'wait' and '__promo.seek' in calls[0][1]
    assert calls[1][0] == 'evaluate' and '__tabloidFontReady' in calls[1][1]
    assert calls[1][1].index('__tabloidFontReady') < calls[1][1].index('window.__promo.seek')

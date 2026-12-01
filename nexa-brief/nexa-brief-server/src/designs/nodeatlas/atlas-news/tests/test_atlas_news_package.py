"""Regression checks for the packaged Atlas news design."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from src.config.settings import settings
from src.core.agent.orchestrator import load_flow
from src.core.agent.registry import definition_file, definition_ids, packages
from src.core.agente import designs
from src.core.agente.designs import docs
from src.core.explainer import native_production

DESIGN = 'sandbox-a476d9552a6cf43f01c78eb8'


def test_registry_keeps_one_contract_and_fixed_duration():
    package = packages(settings.templates_dir)[DESIGN]
    assert definition_ids(settings.templates_dir).count(DESIGN) == 1
    assert designs.for_design(DESIGN) is package.load_adapter()
    assert definition_file(settings.templates_dir, DESIGN, catalog=True) == package.root / 'showcase/catalog.json'
    flow = load_flow(package)
    assert flow.fixed_duration_seconds == (120, 200)
    assert flow.short_test_minutes is None and flow.standard_minutes is None
    assert flow.review_formats == ['16x9', '9x16']
    assert [flow.next_input(stage) for stage in ('investigacion','guion','medios','escenas')] == ['guion','medios','escenas','publicacion']
    assert native_production.scene_schema(DESIGN) == 'atlas-news'
    assert native_production.direct_narration_options(DESIGN) == ['--design','binary','--lead','1.2','--tail','6.0']


def test_voice_and_original_stage_guidance_remain_unchanged():
    adapter = designs.for_design(DESIGN)
    voice = json.loads((adapter.PACKAGE_DIR/'profiles/voices.json').read_text())['voice']
    assert voice['voice'] == 'Charon' and voice['lead'] == 0.6 and voice['tail'] == 1.5
    assert 'noticiero internacional' in voice['base']
    names = {'investigacion':'research','guion':'script','medios':'media','escenas':'scenes'}
    for stage,name in names.items():
        source = '\n\n'.join(filter(None, (docs.read(adapter.kit()/item['doc'], item['secciones'], item.get('excluir'))
                                              for item in adapter.contract()['documentos'][stage])))
        packaged = (adapter.PACKAGE_DIR/'agent-flow/prompts'/f'{name}.md').read_text()
        assert source == packaged
        assert not adapter._docs(stage).startswith('[English guidance requires an update')


@pytest.mark.parametrize(('style','expected'), [
    ('original','750c4bc97b4b811e5b03f72ae78e11446ad805a642cfbd2d319eaddecc675afa'),
    ('dynamic-news','dc77522cbc1de146e99793f9e11998c9df1af9416d5b2ed07bc79a239479458b'),
])
def test_reference_scene_is_unchanged(style, expected, tmp_path):
    source = Path(__file__).resolve().parents[5]/'tests/unit/test_agente_designs.py'
    spec = importlib.util.spec_from_file_location('news_reference_fixture', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not module.DEMO.is_dir():
        pytest.skip('reference demo unavailable')
    root = module._episode(tmp_path)
    plan = module._plan_from_demo(root)
    prepared, _, _ = module.noticiero.assemble(root, {**module.REC, 'estilo':style}, plan)
    encoded = json.dumps(prepared['scene'], sort_keys=True, ensure_ascii=False, separators=(',',':')).encode()
    assert hashlib.sha256(encoded).hexdigest() == expected


def test_publication_rules_are_frozen_for_resume(tmp_path, monkeypatch):
    from src.core.explainer.publishing import strategies
    adapter = designs.for_design(DESIGN)
    module = __import__(adapter.__name__ + '.publication', fromlist=['publication_rules'])
    monkeypatch.setattr(module, '_video_category', lambda root: 'node_atlas')
    first = module.publication_rules({}, tmp_path)
    def fail(*args, **kwargs):
        pytest.fail('a resumed publication must use its frozen rules')
    monkeypatch.setattr(strategies, 'resolve_editorial_rules', fail)
    assert module.publication_rules({}, tmp_path).ids() == first.ids()


def test_review_waits_for_an_atlas_frame():
    import asyncio
    from unittest.mock import AsyncMock

    adapter = designs.for_design(DESIGN)
    page = AsyncMock()
    asyncio.run(adapter.prepare_review(page))
    page.wait_for_function.assert_awaited_once_with(
        "() => window.__atlas && window.__atlas.stats().frames > 0", timeout=300_000
    )

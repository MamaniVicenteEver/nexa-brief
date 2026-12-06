"""Reusable Stencil contracts stay separate from the legacy demo timeline."""
import copy
from pathlib import Path

import pytest

from src.core.agente import flow
from src.core.agente.designs import stencil_components as components
from src.core.agente.designs import stencil_external
from src.core.agente.designs.native_asset_plan import plan


@pytest.fixture
def composition():
    prefix = components.PREFIX
    return {
        'component_schema': components.SCHEMA_ID, 'engine': 'stencil', 'duration': 8,
        'theme': {'component': prefix + 'themes.red-black', 'data': {}},
        'scenes': [
            {'id': 'one', 'start': 0, 'end': 4.5, 'bg': 'paper',
             'visual': {'component': prefix + 'scenes.plain', 'data': {}}},
            {'id': 'two', 'start': 3.5, 'end': 8, 'bg': 'accent',
             'visual': {'component': prefix + 'scenes.plain', 'data': {}},
             'in': {'component': prefix + 'transitions.fade', 'data': {'dur': 1}}},
        ],
        'credits': [{'start': 1, 'end': 2, 'lines': [{'text': 'Nueva / historia', 'style': 'title'}]}],
    }


@pytest.mark.parametrize('kind,data', [
    ('cut', {}), ('fade', {'dur': 1, 'ease': 'linear'}), ('wipe', {'dur': 1, 'angle': 45}),
    ('iris', {'dur': 1, 'shape': 'star', 'mode': 'open', 'cx': 0.4, 'cy': 0.6, 'reach': 0.8, 'spin': 20}),
    ('bars', {'dur': 1, 'count': 7}),
])
def test_transitions_pass_native_preflight(composition, kind, data):
    composition['scenes'][1]['in'] = {'component': components.PREFIX + 'transitions.' + kind, 'data': data}
    original = copy.deepcopy(composition)
    native = components.materialize(composition)
    assert composition == original
    assert native['scenes'][1]['in'] == {'type': kind, **data}
    assert native['credits'][0]['lines'] == [{'t': 'Nueva / historia', 's': 'title'}]
    assert native['component_provenance']['schema'] == components.SCHEMA_ID
    planned, copies = plan(Path.cwd() / 'src/templates', 'promo-silhouette', native, lambda _: None,
                           allow_plain_text=True)
    assert not copies and planned['audio'] is None
    assert components.public_contract('transitions.' + kind)['formats'] == ['16x9']


@pytest.mark.parametrize('theme', components.THEMES)
def test_themes_are_exposed_without_changing_showcase(composition, theme):
    from src.core.agent import design_context
    ident = 'themes.' + theme
    composition['theme']['component'] = components.PREFIX + ident
    assert components.materialize(composition)['theme'] == theme
    root = Path.cwd() / 'src/templates'
    info = design_context.component(root, 'promo-silhouette', components.PREFIX + ident)['component']
    assert info['production_contract']['id'] == components.PREFIX + ident
    rows = design_context.components(root, 'promo-silhouette', query=ident)['items']
    assert rows[0]['qualified_id'] == components.PREFIX + ident


@pytest.mark.parametrize('mutate,field', [
    (lambda c: c['scenes'][1]['in']['data'].update(dur=1.1), 'scenes[1].in.data.dur'),
    (lambda c: c['scenes'][1].update(start=5), 'scenes[1].start'),
    (lambda c: c['scenes'][1].update(id='one'), 'scenes[1].id'),
    (lambda c: c['scenes'][1]['in']['data'].update(dur=0), 'scenes[1].in.data.dur'),
    (lambda c: c['scenes'][1]['in'].update(component='promo-silhouette.transitions.unknown'), 'scenes[1].in.component'),
    (lambda c: c.update(format='9x16'), 'format'),
])
def test_invalid_input_reports_location(composition, mutate, field):
    mutate(composition)
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == field


@pytest.mark.asyncio
async def test_component_submission_and_native_compatibility(tmp_path, monkeypatch, composition):
    import json
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'manifest.json').write_text('{}')
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    async def start_post(*_args, **_kwargs):
        return {'ok': True}
    monkeypatch.setattr(flow, 'start_post', start_post)
    assert (await stencil_external.deliver_scene(None, {}, composition))['ok']
    scene = json.loads((tmp_path / 'assets/timeline.json').read_text())
    assert scene['theme'] == 'red-black'
    assert scene['scenes'][1]['in']['type'] == 'fade'
    assert scene['credits'][0]['lines'][0]['t'] == 'Nueva / historia'
    # The old contract retains its existing restrictions.
    old = components.materialize(composition)
    old['credits'][0]['lines'][0]['t'] = 'Nueva historia'
    assert (await stencil_external.deliver_scene(None, {}, old))['ok']


def test_scene_context_exposes_component_contract():
    contract = stencil_external.scene_context(None, {})['component_contract']
    assert contract['version'] == components.SCHEMA_ID
    assert 'promo-silhouette.transitions.iris' in contract['components']
    assert 'promo-silhouette.themes.blue-black' in contract['components']


def test_component_in_wrong_location_is_reported(composition):
    composition['scenes'][0]['visual'] = {'component': 'promo-silhouette.transitions.cut', 'data': {}}
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'scenes[0].visual.component'


def test_public_examples_match_component_schemas():
    from jsonschema import Draft202012Validator
    for ident in components.CONTRACTS:
        contract = components.public_contract(ident)
        Draft202012Validator(contract['data_schema']).validate(contract['example']['data'])

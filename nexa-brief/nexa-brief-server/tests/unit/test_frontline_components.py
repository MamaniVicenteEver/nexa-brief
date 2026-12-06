"""Reusable Frontline filters and transitions use the existing compiler."""
import copy
import json
from pathlib import Path

import pytest

from src.core.agente import flow
from src.core.agente.designs import frontline_components as components
from src.core.agente.designs import frontline_external
from src.core.agente.designs.frontline_scene import ScenePlan, story


@pytest.fixture
def composition():
    shots = [{'type': 'archive', 'seconds': 15, 'image': 'arc-photo-a' if i % 2 == 0 else 'arc-photo-b'}
             for i in range(7)]
    shots.append({'type': 'finale', 'seconds': 15, 'title': 'Nuevo final', 'image': 'arc-photo-b'})
    return {'component_schema': components.SCHEMA_ID,
            'plan': {'shots': shots, 'narration': False},
            'finish': {'component': components.PREFIX + 'finish.sepia', 'data': {'contrast': 1.2}},
            'transitions': [{'component': components.PREFIX + 'transitions.crossfade',
                             'data': {'shot_index': 1, 'dur': 1}}]}


def _story(composition):
    data, effects = components.split_input(composition)
    plan = ScenePlan.model_validate(data)
    native = story(plan, video_id='new-video', title='Nuevo', locale='es-419', audio=None,
                   film={'grain': 0.8}, country_ids={})
    return components.apply_to_story(native, plan, effects), effects


@pytest.mark.parametrize('kind', list(components.DEFAULT_DURATIONS))
def test_transition_preset_and_owning_shot(composition, kind):
    composition['transitions'][0]['component'] = components.PREFIX + 'transitions.' + kind
    before = copy.deepcopy(composition)
    native, _effects = _story(composition)
    assert composition == before
    assert native['scenes'][1]['in'] == {'preset': kind, 'dur': 1}
    assert components.public_contract('transitions.' + kind)['default_duration'] == components.DEFAULT_DURATIONS[kind]
    assert native['component_provenance']['components'][-1]['id'] == components.PREFIX + 'transitions.' + kind


@pytest.mark.parametrize('look', components.LOOKS)
def test_global_look_replaces_recipe_local_finishes(composition, look):
    composition['finish']['component'] = components.PREFIX + 'finish.' + look
    native, effects = _story(composition)
    assert native['finish'] == {'look': look, 'contrast': 1.2}
    assert native['film'] == {}
    compiled = components.apply_to_compiled({'shots': [{'finish': {'look': 'archive-heavy'}}, {}]}, effects)
    assert all('finish' not in shot for shot in compiled['shots'])
    assert components.public_contract('finish.' + look)['formats'] == ['16x9', '9x16']


@pytest.mark.parametrize('mutate,field', [
    (lambda c: c['transitions'][0]['data'].update(shot_index=100), 'transitions[0].data.shot_index'),
    (lambda c: c['transitions'][0]['data'].update(shot_index=7), 'transitions[0].data.shot_index'),
    (lambda c: c['transitions'][0]['data'].update(dur=12, align=1), None),
    (lambda c: c['transitions'][0]['data'].update(dur=0), 'transitions[0].data.dur'),
    (lambda c: c['transitions'][0].update(component='frontline-briefing.transitions.unknown'), 'transitions[0].component'),
])
def test_rejects_invalid_references_and_values(composition, mutate, field):
    if field is None:
        # Make the preceding source shorter than the requested transition.
        composition['plan']['shots'][0]['seconds'] = 2
        composition['plan']['shots'][2]['seconds'] = 28
        field = 'transitions[0].data.dur'
    mutate(composition)
    with pytest.raises(components.ComponentError) as caught:
        _story(composition)
    assert caught.value.field == field


def test_catalog_publishes_only_supported_contracts():
    from src.core.agent import design_context
    root = Path.cwd() / 'src/templates'
    info = design_context.component(root, 'frontline-briefing', 'frontline-briefing.transitions.fog')['component']
    assert info['production_contract']['id'] == 'frontline-briefing.transitions.fog'
    assert info['production_contract']['default_duration'] == 1.8
    rows = design_context.components(root, 'frontline-briefing', query='finish.sepia')['items']
    assert rows[0]['qualified_id'] == 'frontline-briefing.finish.sepia'


@pytest.mark.asyncio
async def test_real_compiler_receives_and_materializes_components(tmp_path, monkeypatch, composition):
    from PIL import Image
    root = tmp_path / 'new-project'
    media = root / 'assets/media'
    media.mkdir(parents=True)
    Image.new('RGB', (400, 400), '#3273b5').save(media / 'arc-photo-a.jpg')
    Image.new('RGB', (400, 400), '#cf7c39').save(media / 'arc-photo-b.jpg')
    (root / 'manifest.json').write_text('{}')
    rec = {'production_id': 'qa-frontline', 'design': 'frontline-briefing',
           'topic': 'Nuevo proyecto', 'editorial_locale': 'es-419', 'target_minutes': 2}
    monkeypatch.setattr(flow, 'root_of', lambda *_: root)
    async def start_post(*_args, **kwargs):
        return {'duration': kwargs['duration']}
    monkeypatch.setattr(flow, 'start_post', start_post)
    result = await frontline_external.deliver_scene(None, rec, composition)
    assert result['duration'] == 120
    scene = json.loads((root / 'assets/scene.json').read_text())
    spec = json.loads((root / 'assets/story.json').read_text())
    assert spec['scenes'][1]['in'] == {'preset': 'crossfade', 'dur': 1}
    assert scene['shots'][1]['in'] == {'preset': 'crossfade', 'dur': 1}
    assert scene['finish'] == {'look': 'sepia', 'contrast': 1.2}
    assert scene['film'] == {}
    assert all('finish' not in shot for shot in scene['shots'])
    assert scene['component_provenance']['schema'] == components.SCHEMA_ID
    assert scene['assets']['arc-photo-a'] == 'media/arc-photo-a.jpg'


def test_component_in_wrong_location_is_reported(composition):
    composition['finish'] = {'component': 'frontline-briefing.transitions.crossfade', 'data': {'shot_index': 1}}
    with pytest.raises(components.ComponentError) as caught:
        components.split_input(composition)
    assert caught.value.field == 'finish.component'


def test_public_examples_match_component_schemas():
    from jsonschema import Draft202012Validator
    for ident in components.CONTRACTS:
        contract = components.public_contract(ident)
        Draft202012Validator(contract['data_schema']).validate(contract['example']['data'])

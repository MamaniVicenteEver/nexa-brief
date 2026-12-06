"""The documented component compositions must satisfy their production adapters."""
import json
import re
from pathlib import Path

from src.core.agente.designs import frontline_components, sovereign_components, stencil_components
from src.core.agente.designs.frontline_scene import ScenePlan, story


def test_documented_compositions_match_real_contracts():
    doc = (Path.cwd() / 'docs/nodevisual-uso-componentes.md').read_text(encoding='utf-8')
    examples = [json.loads(value) for value in re.findall(r'```json\n(.*?)\n```', doc, re.DOTALL)]
    assert len(examples) == 3
    sovereign = sovereign_components.materialize(examples[0])
    assert sovereign['video_assets'] == ['clip_a'] and sovereign['lyrics']['mode'] == 'word'
    stencil = stencil_components.materialize(examples[1])
    assert stencil['theme'] == 'blue-black' and stencil['scenes'][1]['in']['type'] == 'fade'
    data, effects = frontline_components.split_input(examples[2])
    plan = ScenePlan.model_validate(data)
    native = story(plan, video_id='example', title='Ejemplo', locale='es-419', audio=None, film={}, country_ids={})
    frontline_components.apply_to_story(native, plan, effects)
    assert native['finish']['look'] == 'sepia' and native['scenes'][1]['in']['preset'] == 'crossfade'

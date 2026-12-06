"""Opt-in component contracts for Stencil's existing timeline producer."""
from __future__ import annotations

from copy import deepcopy
from jsonschema import Draft202012Validator

SCHEMA_ID = 'stencil-components-v1'
PREFIX = 'promo-silhouette.'
THEMES = ('noir-crimson', 'red-black', 'white-black', 'blue-black')
EASES = ('linear', 'in', 'out', 'inOut', 'inQuad', 'outQuad', 'inOutQuad',
         'outExpo', 'inExpo', 'inOutExpo', 'outBack')
NUMBER = {'type': 'number'}
ID = {'type': 'string', 'pattern': r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$'}


def obj(properties, required=()):
    return {'type': 'object', 'properties': properties, 'required': list(required),
            'additionalProperties': False}


STAR = obj({'x': NUMBER, 'y': NUMBER, 'r': {'type': 'number', 'exclusiveMinimum': 0},
            'at': {'type': 'number', 'minimum': 0}, 'rot': NUMBER,
            'color': {'type': 'string', 'pattern': r'^(ink|paper|accent|detail|#[0-9a-fA-F]{6})$'}},
           ['x', 'y', 'r'])
COMMON = {'dur': {'type': 'number', 'exclusiveMinimum': 0}, 'ease': {'enum': EASES}}
CONTRACTS = {
    'scenes.plain': obj({'stars': {'type': 'array', 'maxItems': 20, 'items': STAR}}),
    'transitions.cut': obj({}),
    'transitions.fade': obj(COMMON, ['dur']),
    'transitions.wipe': obj({**COMMON, 'angle': NUMBER}, ['dur']),
    'transitions.iris': obj({**COMMON, 'shape': {'enum': ['star', 'circle']},
                             'mode': {'enum': ['close', 'open']},
                             'reach': {'type': 'number', 'exclusiveMinimum': 0}, 'spin': NUMBER,
                             'cx': {'type': 'number', 'minimum': 0, 'maximum': 1},
                             'cy': {'type': 'number', 'minimum': 0, 'maximum': 1}}, ['dur']),
    'transitions.bars': obj({**COMMON, 'count': {'type': 'integer', 'minimum': 1, 'maximum': 30}}, ['dur']),
}
for name in THEMES:
    CONTRACTS['themes.' + name] = obj({})


def choice(names):
    return {'oneOf': [obj({'component': {'const': PREFIX + name}, 'data': CONTRACTS[name]},
                          ['component', 'data']) for name in names]}


LINE = obj({'text': {'type': 'string', 'minLength': 1, 'maxLength': 180},
            'style': {'enum': ['role', 'name', 'amp', 'note', 'studio', 'title']}}, ['text'])
CREDIT = obj({'start': {'type': 'number', 'minimum': 0}, 'end': {'type': 'number', 'minimum': 0},
              'x': {'type': 'number', 'minimum': 0, 'maximum': 1},
              'y': {'type': 'number', 'minimum': 0, 'maximum': 1},
              'align': {'enum': ['left', 'center', 'right']},
              'fade': {'type': 'number', 'minimum': 0},
              'scale': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 4},
              'lines': {'type': 'array', 'minItems': 1, 'maxItems': 8, 'items': LINE}},
             ['start', 'end', 'lines'])
SCENE = obj({'id': ID, 'start': {'type': 'number', 'minimum': 0},
             'end': {'type': 'number', 'minimum': 0}, 'bg': {'enum': ['ink', 'paper', 'accent', 'none']},
             'visual': choice(['scenes.plain']),
             'in': choice([name for name in CONTRACTS if name.startswith('transitions.')])},
            ['id', 'start', 'end', 'visual'])
SCHEMA = obj({'component_schema': {'const': SCHEMA_ID}, 'engine': {'const': 'stencil'},
              'duration': {'type': 'number', 'exclusiveMinimum': 0}, 'format': {'const': '16x9'},
              'theme': choice(['themes.' + name for name in THEMES]),
              'scenes': {'type': 'array', 'minItems': 1, 'maxItems': 200, 'items': SCENE},
              'credits': {'type': 'array', 'maxItems': 200, 'items': CREDIT}},
             ['component_schema', 'engine', 'duration', 'scenes'])


class ComponentError(ValueError):
    def __init__(self, field, issue):
        self.field, self.issue = field, issue
        super().__init__(f'{field}: {issue}')


def _field(path):
    result = ''
    for part in path:
        result += f'[{part}]' if isinstance(part, int) else ('.' if result else '') + str(part)
    return result or '$'


def component_schema():
    return deepcopy(SCHEMA)


def public_contract(ident):
    name = ident.removeprefix(PREFIX)
    schema = CONTRACTS.get(name)
    if schema is None:
        return None
    example = {'dur': 0.7} if name.startswith('transitions.') and name != 'transitions.cut' else {}
    family = name.split('.', 1)[0]
    return {'id': PREFIX + name, 'schema_version': SCHEMA_ID, 'family': family,
            'data_schema': deepcopy(schema), 'example': {'component': PREFIX + name, 'data': example},
            'formats': ['16x9'], 'time_units': 'seconds', 'availability': 'supported_by_adapter'}


def materialize(composition):
    errors = list(Draft202012Validator(SCHEMA).iter_errors(composition))
    if errors:
        error = errors[0]
        if error.validator == 'oneOf' and isinstance(error.instance, dict):
            value = error.instance.get('component')
            allowed = {option.get('properties', {}).get('component', {}).get('const')
                       for option in error.schema.get('oneOf', [])}
            if value not in allowed:
                raise ComponentError(_field([*error.absolute_path, 'component']), 'Componente no disponible para esta ubicación')
            name = value.removeprefix(PREFIX) if isinstance(value, str) and value.startswith(PREFIX) else ''
            contract = CONTRACTS.get(name)
            if contract is None:
                raise ComponentError(_field([*error.absolute_path, 'component']), 'Componente no disponible para esta ubicación')
            if 'data' not in error.instance:
                raise ComponentError(_field([*error.absolute_path, 'data']), 'Se requieren los datos del componente')
            details = list(Draft202012Validator(contract).iter_errors(error.instance['data']))
            if details:
                raise ComponentError(_field([*error.absolute_path, 'data', *details[0].absolute_path]), details[0].message)
        raise ComponentError(_field(error.absolute_path), error.message)
    duration = composition['duration']
    scenes, usage, seen = [], [], set()
    for i, scene in enumerate(composition['scenes']):
        field = f'scenes[{i}]'
        if scene['id'] in seen:
            raise ComponentError(field + '.id', 'ID de escena duplicado')
        seen.add(scene['id'])
        if not 0 <= scene['start'] < scene['end'] <= duration:
            raise ComponentError(field, 'La escena debe estar dentro de la duración')
        if i == 0 and scene['start'] != 0:
            raise ComponentError(field + '.start', 'La primera escena debe empezar en cero')
        if i and not scenes[-1]['start'] < scene['start'] <= scenes[-1]['end']:
            raise ComponentError(field + '.start', 'Las escenas deben estar ordenadas y sin huecos')
        visual = scene['visual']
        row = {key: deepcopy(value) for key, value in scene.items() if key not in {'visual', 'in'}}
        row['type'] = visual['component'].removeprefix(PREFIX + 'scenes.')
        row['params'] = deepcopy(visual['data'])
        usage.append({'id': visual['component'], 'location': f'scenes.{i}.visual'})
        if 'in' in scene:
            transition = scene['in']
            kind = transition['component'].removeprefix(PREFIX + 'transitions.')
            if i == 0:
                raise ComponentError(field + '.in', 'La primera escena no tiene escena anterior')
            length = transition['data'].get('dur', 0)
            if scene['start'] + length > min(scene['end'], scenes[-1]['end']):
                raise ComponentError(field + '.in.data.dur', 'Las dos escenas deben cubrir toda la transición')
            row['in'] = {'type': kind, **deepcopy(transition['data'])}
            usage.append({'id': transition['component'], 'location': f'scenes.{i}.in'})
        scenes.append(row)
    if scenes[-1]['end'] != duration:
        raise ComponentError('scenes', 'La última escena debe llegar al final')
    theme = composition.get('theme')
    if theme:
        usage.append({'id': theme['component'], 'location': 'theme'})
    credits = []
    for i, credit in enumerate(composition.get('credits', [])):
        if not 0 <= credit['start'] < credit['end'] <= duration:
            raise ComponentError(f'credits[{i}]', 'El crédito debe estar dentro del video')
        if credit.get('fade', 0) * 2 > credit['end'] - credit['start']:
            raise ComponentError(f'credits[{i}].fade', 'El fundido del crédito excede su duración')
        row = {key: deepcopy(value) for key, value in credit.items() if key != 'lines'}
        row['lines'] = [{'t': line['text'], 's': line.get('style', 'name')} for line in credit['lines']]
        credits.append(row)
    return {'duration': duration, 'format': '16x9', 'audio': None,
            'theme': theme['component'].removeprefix(PREFIX + 'themes.') if theme else 'noir-crimson',
            'scenes': scenes, 'credits': credits,
            'component_provenance': {'schema': SCHEMA_ID, 'components': usage}}

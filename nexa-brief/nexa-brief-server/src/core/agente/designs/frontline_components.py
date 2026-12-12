"""Opt-in post-processing contracts for the existing Frontline producer."""
from __future__ import annotations

from copy import deepcopy
from jsonschema import Draft202012Validator

SCHEMA_ID = 'frontline-components-v1'
PREFIX = 'frontline-briefing.'
DEFAULT_DURATIONS = {'crossfade': 0.6, 'dip': 0.6, 'whip': 0.5, 'flash': 0.35,
                     'zoom': 0.5, 'ink': 0.9, 'fog': 1.8, 'fog-quick': 1.0,
                     'clouds': 1.4, 'bars': 1.0, 'cloth': 0.7, 'blood': 2.4}
LOOKS = ('clean', 'sepia', 'color', 'archive', 'archive-heavy', 'pacific', 'teal')
COLOR = {'type': 'string', 'pattern': r'^#[0-9a-fA-F]{6}$'}
NUMBER = {'type': 'number'}


def obj(properties, required=()):
    return {'type': 'object', 'properties': properties, 'required': list(required),
            'additionalProperties': False}


UNIT = {'type': 'number', 'minimum': 0, 'maximum': 1}
POSITIVE = {'type': 'number', 'exclusiveMinimum': 0}
TRANSITION_COMMON = {'shot_index': {'type': 'integer', 'minimum': 1},
                     'dur': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 12},
                     'align': UNIT}
TRANSITION_OPTIONS = {
    'crossfade': {}, 'dip': {}, 'whip': {'angle': NUMBER, 'amount': UNIT},
    'flash': {'color': COLOR}, 'zoom': {'amount': UNIT},
    'ink': {'soft': POSITIVE, 'seed': NUMBER},
    'fog': {'soft': POSITIVE, 'seed': NUMBER, 'color': COLOR, 'amount': UNIT},
    'fog-quick': {'soft': POSITIVE, 'seed': NUMBER, 'color': COLOR, 'amount': UNIT},
    'clouds': {'soft': POSITIVE, 'seed': NUMBER, 'color': COLOR, 'amount': UNIT},
    'bars': {'angle': NUMBER, 'seed': NUMBER, 'count': {'type': 'integer', 'minimum': 1, 'maximum': 30},
             'color': COLOR, 'color2': COLOR},
    'cloth': {'angle': NUMBER, 'soft': POSITIVE, 'seed': NUMBER, 'color': COLOR, 'amount': UNIT},
    'blood': {'seed': NUMBER, 'color': COLOR, 'amount': UNIT},
}
FINISH = {'desat': UNIT, 'redKeep': UNIT, 'redWidth': POSITIVE,
          'contrast': POSITIVE, 'brightness': {'type': 'number', 'minimum': 0, 'maximum': 3},
          'gamma': POSITIVE, 'lift': NUMBER, 'tint': COLOR, 'tintAmount': UNIT,
          'grain': UNIT, 'grainSize': POSITIVE, 'vignette': UNIT, 'scratches': UNIT,
          'dust': UNIT, 'flicker': UNIT, 'weave': {'type': 'number', 'minimum': 0, 'maximum': 0.1},
          'blackFloor': UNIT, 'redBoost': {'type': 'number', 'minimum': 0, 'maximum': 3}}
CONTRACTS = {'transitions.' + name: obj({**TRANSITION_COMMON, **fields}, ['shot_index'])
             for name, fields in TRANSITION_OPTIONS.items()}
CONTRACTS.update({'finish.' + name: obj(FINISH) for name in LOOKS})


def choice(names):
    return {'oneOf': [obj({'component': {'const': PREFIX + name}, 'data': CONTRACTS[name]},
                          ['component', 'data']) for name in names]}


SCHEMA = obj({'component_schema': {'const': SCHEMA_ID}, 'plan': {'type': 'object'},
              'finish': choice(['finish.' + name for name in LOOKS]),
              'transitions': {'type': 'array', 'maxItems': 71,
                              'items': choice(['transitions.' + name for name in TRANSITION_OPTIONS])}},
             ['component_schema', 'plan'])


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
        from .frontline_maps import public_contract as map_contract
        return map_contract(name)
    family, variant = name.split('.', 1)
    example = {'shot_index': 1} if family == 'transitions' else {}
    result = {'id': PREFIX + name, 'schema_version': SCHEMA_ID, 'family': family,
              'data_schema': deepcopy(schema), 'example': {'component': PREFIX + name, 'data': example},
              'formats': ['16x9', '9x16'], 'time_units': 'seconds',
              'availability': 'supported_by_adapter'}
    if family == 'transitions':
        result.update(default_duration=DEFAULT_DURATIONS[variant], default_alignment=0.5,
                      location='Entrada del plano por índice desde cero; solo entre dos planos archive',
                      timing='La transición se centra en el límite por defecto')
    else:
        result['location'] = 'Acabado de todo el video; sustituye los acabados de las recetas'
    return result


def split_input(composition):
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
    return deepcopy(composition['plan']), {key: deepcopy(composition[key]) for key in ('finish', 'transitions') if key in composition}


def apply_to_story(story, plan, effects):
    """Apply only to the new path; images are still resolved by the compiler."""
    usage = []
    finish = effects.get('finish')
    if finish:
        story['finish'] = {'look': finish['component'].removeprefix(PREFIX + 'finish.'), **finish['data']}
        # Film minima and recipe-local looks would otherwise override the requested global look.
        story['film'] = {}
        usage.append({'id': finish['component'], 'location': 'finish'})
    intervals, indices = [], set()
    for i, component in enumerate(effects.get('transitions', [])):
        field = f'transitions[{i}].data'
        data = deepcopy(component['data'])
        index = data.pop('shot_index')
        if index >= len(plan.shots):
            raise ComponentError(field + '.shot_index', 'El plano no existe')
        if index in indices:
            raise ComponentError(field + '.shot_index', 'Ya existe una transición para este plano')
        indices.add(index)
        if plan.shots[index - 1].type != 'archive' or plan.shots[index].type != 'archive':
            raise ComponentError(field + '.shot_index', 'Esta transición requiere dos planos archive con imágenes disponibles')
        kind = component['component'].removeprefix(PREFIX + 'transitions.')
        dur = data.get('dur', DEFAULT_DURATIONS[kind])
        align = data.get('align', 0.5)
        boundary = story['scenes'][index]['t0']
        start, end = boundary - dur * align, boundary + dur * (1 - align)
        if start < story['scenes'][index - 1]['t0'] or end > story['scenes'][index]['t1']:
            raise ComponentError(field + '.dur', 'La transición excede el tramo de los planos vecinos')
        if any(start < other_end and end > other_start for other_start, other_end in intervals):
            raise ComponentError(field + '.dur', 'Las transiciones no pueden superponerse')
        intervals.append((start, end))
        story['scenes'][index]['in'] = {'preset': kind, **data}
        usage.append({'id': component['component'], 'location': f'scenes.{index}.in'})
    story['component_provenance'] = {'schema': SCHEMA_ID, 'components': usage}
    return story


def apply_to_compiled(scene, effects):
    if effects.get('finish'):
        for shot in scene.get('shots', []):
            shot.pop('finish', None)
    return scene

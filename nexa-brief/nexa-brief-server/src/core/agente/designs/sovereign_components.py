"""Convert the opt-in Sovereign component contract to the native scene format."""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import textwrap
from jsonschema import Draft202012Validator

SCHEMA_ID = 'sovereign-components-v1'
PREFIX = 'sovereign-reel.'
NUMBER = {'type': 'number'}
COLOR = {'type': 'string', 'minLength': 1, 'maxLength': 80}
ID = {'type': 'string', 'pattern': r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$'}
VECTOR2 = {'type': 'array', 'items': NUMBER, 'minItems': 2, 'maxItems': 2}

LAYER_OPTIONS = {
    'id': ID, 'x': NUMBER, 'y': NUMBER, 'w': {'type': 'number', 'exclusiveMinimum': 0},
    'h': {'type': 'number', 'exclusiveMinimum': 0}, 'rot': NUMBER,
    'opacity': {'type': 'number', 'minimum': 0, 'maximum': 1},
    'depth': NUMBER, 'fixed': {'type': 'boolean'},
    'fadeIn': {'type': 'number', 'minimum': 0}, 'fadeOut': {'type': 'number', 'minimum': 0},
    't0': {'type': 'number', 'minimum': 0}, 't1': {'type': 'number', 'minimum': 0},
    'enabled': {'type': 'boolean'},
}
IMAGE_OPTIONS = {
    **LAYER_OPTIONS,
    'asset': ID,
    'fit': {'type': 'string', 'enum': ['cover', 'contain', 'rect']},
    'overscan': {'type': 'number', 'exclusiveMinimum': 0},
    'flipX': {'type': 'boolean'}, 'anchor': VECTOR2,
    'sat': {'type': 'number', 'minimum': 0}, 'contrast': {'type': 'number', 'minimum': 0},
    'bright': NUMBER, 'tint': COLOR, 'bias': NUMBER,
}
TEXT_OPTIONS = {
    **LAYER_OPTIONS, 'text': {'type': 'string', 'minLength': 1, 'maxLength': 500},
    'color': COLOR, 'stroke': COLOR, 'strokeWidth': {'type': 'number', 'minimum': 0},
    'letterSpacing': NUMBER, 'anchor': VECTOR2,
}
FINISH_OPTIONS = {
    'saturation': {'type': 'number', 'minimum': 0},
    'contrast': {'type': 'number', 'minimum': 0},
    'brightness': NUMBER, 'warmth': NUMBER,
    'vignette': {'type': 'number', 'minimum': 0, 'maximum': 1},
    'grain': {'type': 'number', 'minimum': 0, 'maximum': 1},
    'flicker': {'type': 'number', 'minimum': 0, 'maximum': 1},
    'dust': {'type': 'number', 'minimum': 0, 'maximum': 1},
    'scratches': {'type': 'number', 'minimum': 0, 'maximum': 1},
}


def object_schema(properties, required=()):
    return {'type': 'object', 'properties': properties, 'required': list(required),
            'additionalProperties': False}


def entry(data, required=()):
    return object_schema(data, required)


MASK = object_schema({'cx': NUMBER, 'cy': NUMBER, 'rx': {'type': 'number', 'exclusiveMinimum': 0},
                      'ry': {'type': 'number', 'exclusiveMinimum': 0},
                      'soft': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 1}})
INK = object_schema({'color': COLOR, 'rough': {'type': 'number', 'exclusiveMinimum': 0},
                     'dir': VECTOR2, 'keep': {'type': 'boolean'}})
TITLE_LINE = object_schema({'text': {'type': 'string', 'minLength': 1, 'maxLength': 160},
                            'color': COLOR, 'h': {'type': 'number', 'exclusiveMinimum': 0},
                            'y': NUMBER}, ['text'])
STARS = object_schema({'rows': {'type': 'integer', 'minimum': 1, 'maximum': 12},
                       'cols': {'type': 'integer', 'minimum': 1, 'maximum': 12},
                       'size': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 0.5},
                       'stagger': {'type': 'boolean'}, 'color': COLOR})
CANTON = object_schema({'w': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 1},
                        'h': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 1},
                        'color': COLOR, 'stars': STARS}, ['color'])
CLOTH = object_schema({'field': COLOR, 'ratio': {'type': 'number', 'minimum': 0.5, 'maximum': 5},
                       'stripes': {'type': 'array', 'minItems': 1, 'maxItems': 20, 'items': COLOR},
                       'stripesDir': {'enum': ['horizontal', 'vertical']}, 'canton': CANTON})
CLOTH['anyOf'] = [{'required': ['field']}, {'required': ['stripes']}]
WIND = object_schema({'amp': {'type': 'number', 'minimum': 0, 'maximum': 0.5},
                      'freq': {'type': 'number', 'minimum': 0, 'maximum': 10},
                      'speed': {'type': 'number', 'minimum': -5, 'maximum': 5},
                      'droop': {'type': 'number', 'minimum': -1, 'maximum': 1},
                      'skew': NUMBER, 'curl': NUMBER})
POLE = object_schema({'length': {'type': 'number', 'minimum': 0},
                      'width': {'type': 'number', 'exclusiveMinimum': 0},
                      'above': NUMBER, 'color': COLOR})
POINTS = {'type': 'array', 'minItems': 4, 'maxItems': 4, 'items': VECTOR2}
UNIT_POINT = {'type': 'array', 'items': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'minItems': 2, 'maxItems': 2}
UNIT_POINTS = {'type': 'array', 'minItems': 4, 'maxItems': 4, 'items': UNIT_POINT}
SHADOW = object_schema({'opacity': {'type': 'number', 'minimum': 0, 'maximum': 1},
                        'offset': VECTOR2, 'soft': {'type': 'number', 'exclusiveMinimum': 0},
                        'grow': {'type': 'number', 'minimum': 0}})
QUAD_COMMON = {key: LAYER_OPTIONS[key] for key in ('id', 'opacity', 'depth', 'fixed', 't0', 't1', 'fadeIn', 'fadeOut', 'enabled')}
CAMERA_KEY = object_schema({'t': {'type': 'number', 'minimum': 0}, 'x': NUMBER, 'y': NUMBER,
                            'zoom': {'type': 'number', 'exclusiveMinimum': 0}, 'rot': NUMBER,
                            'ease': {'type': 'string', 'maxLength': 80}}, ['t'])
SHAKE = object_schema({'at': {'type': 'number', 'minimum': 0}, 'amp': {'type': 'number', 'minimum': 0, 'maximum': 3},
                       'dur': {'type': 'number', 'exclusiveMinimum': 0},
                       'freq': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 120}}, ['at', 'amp', 'dur'])
CONTRACTS = {
    'layers.solid': entry({**LAYER_OPTIONS, 'color': COLOR, 'top': COLOR, 'bottom': COLOR}),
    'layers.quad': entry({**QUAD_COMMON, 'asset': ID, 'corners': POINTS, 'shadow': SHADOW}, ['asset', 'corners']),
    'layers.quad-frame': entry({**QUAD_COMMON, 'asset': ID, 'parent': ID, 'rel': UNIT_POINTS, 'shadow': SHADOW}, ['asset', 'parent', 'rel']),
    'layers.portal': entry({**LAYER_OPTIONS, 'shot': ID, 'fill': {'enum': ['screen', 'rect']},
                            'zoom': {'type': 'number', 'exclusiveMinimum': 0}}, ['shot']),
    'camera.parallax': entry({'keys': {'type': 'array', 'minItems': 2, 'maxItems': 100, 'items': CAMERA_KEY},
                              'interpolation': {'enum': ['eased', 'continuous']}}, ['keys']),
    'camera.shake': entry({'events': {'type': 'array', 'minItems': 1, 'maxItems': 50, 'items': SHAKE}}, ['events']),
    'layers.pillar': entry({**LAYER_OPTIONS, 'color': COLOR, 'edge': COLOR,
                            'soft': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 0.5}}),
    'layers.flag': entry({**LAYER_OPTIONS, 'cloth': CLOTH, 'wind': WIND, 'pole': POLE,
                          'flipX': {'type': 'boolean'}, 'seed': NUMBER, 'phase': NUMBER,
                          'light': {'type': 'number', 'minimum': 0}, 'gloss': {'type': 'number', 'minimum': 0}}, ['cloth']),
    'layers.image': entry(IMAGE_OPTIONS, ['asset']),
    'layers.image-portrait': entry({**IMAGE_OPTIONS, 'mask': MASK}, ['asset']),
    'layers.image-ink': entry({**IMAGE_OPTIONS, 'ink': INK,
                               'reveal_duration': {'type': 'number', 'exclusiveMinimum': 0}}, ['asset']),
    'layers.text-title': entry({**LAYER_OPTIONS, 'lines': {'type': 'array', 'minItems': 1, 'maxItems': 3, 'items': TITLE_LINE},
                                'color': COLOR, 'stroke': COLOR, 'strokeWidth': {'type': 'number', 'minimum': 0},
                                'stagger': {'type': 'number', 'minimum': 0},
                                'entrance_duration': {'type': 'number', 'minimum': 0}}, ['lines']),
    'layers.video': entry({**IMAGE_OPTIONS, 'source_in': {'type': 'number', 'minimum': 0},
                           'source_out': {'type': 'number', 'exclusiveMinimum': 0},
                           'audio': {'const': 'mute'}}, ['asset']),
    'layers.text': entry(TEXT_OPTIONS, ['text']),
    'finish.clean': entry(FINISH_OPTIONS),
    'finish.sepia': entry(FINISH_OPTIONS),
    'transitions.crossfade': entry({
        'from': ID, 'to': ID, 't0': NUMBER, 't1': NUMBER,
        'ease': {'type': 'string', 'maxLength': 80},
    }, ['from', 'to', 't0', 't1']),
}


# Each preset is still rendered by the existing Sovereign engine.
for look in ('noir', 'red-black', 'trailer', 'poster', 'poster-rwb'):
    CONTRACTS['finish.' + look] = entry(FINISH_OPTIONS)

TRANSITION_COMMON = {'from': ID, 'to': ID, 't0': NUMBER, 't1': NUMBER,
                     'ease': {'type': 'string', 'maxLength': 80}}
TRANSITION_OPTIONS = {
    'fade': {'color': COLOR, 'hold': {'type': 'number', 'minimum': 0, 'exclusiveMaximum': 1}},
    'ink': {'ink': COLOR, 'inkAlpha': {'type': 'number', 'minimum': 0, 'maximum': 1},
            'scale': {'type': 'number', 'exclusiveMinimum': 0},
            'edge': {'type': 'number', 'exclusiveMinimum': 0}, 'dir': VECTOR2},
    'whip': {'angle': NUMBER, 'length': {'type': 'number', 'minimum': 0}},
    'zoomflash': {'length': {'type': 'number', 'minimum': 0}, 'flash': NUMBER, 'center': VECTOR2},
    'startear': {'center': VECTOR2, 'points': {'type': 'number', 'exclusiveMinimum': 0},
                 'rotation': NUMBER, 'rough': {'type': 'number', 'minimum': 0},
                 'rim': {'type': 'number', 'exclusiveMinimum': 0}, 'paper': COLOR},
    'blinds': {'count': {'type': 'integer', 'minimum': 1},
               'stagger': {'type': 'number', 'minimum': 0}, 'vertical': {'type': 'boolean'},
               'color1': COLOR, 'color2': COLOR},
    'iris': {'center': VECTOR2, 'color': COLOR, 'rim': {'type': 'number', 'exclusiveMinimum': 0},
             'rimColor': COLOR, 'rimAlpha': {'type': 'number', 'minimum': 0, 'maximum': 1}},
}
for transition, options in TRANSITION_OPTIONS.items():
    CONTRACTS['transitions.' + transition] = entry(
        {**TRANSITION_COMMON, **options}, ['from', 'to', 't0', 't1'])

COVER_COMMON = {'from': ID, 'to': ID, 't0': NUMBER, 't1': NUMBER,
                'switch': {'type': 'number', 'exclusiveMinimum': 0, 'exclusiveMaximum': 1},
                'direction': {'enum': ['forward', 'reverse']}}
CONTRACTS['transitions.cover-pillar'] = entry({**COVER_COMMON, 'color': COLOR, 'edge': COLOR}, ['from', 'to', 't0', 't1'])
CONTRACTS['transitions.cover-cloth'] = entry({**COVER_COMMON, 'color': COLOR}, ['from', 'to', 't0', 't1'])
CONTRACTS['transitions.cover-flag'] = entry({**COVER_COMMON, 'cloth': CLOTH}, ['from', 'to', 't0', 't1', 'cloth'])
CONTRACTS['transitions.cover-waves'] = entry({**COVER_COMMON, 'asset': ID}, ['from', 'to', 't0', 't1', 'asset'])


def choice(names):
    return {'oneOf': [object_schema({
        'component': {'const': PREFIX + name},
        'data': CONTRACTS[name],
    }, ['component', 'data']) for name in names]}


CAMERA = object_schema({
    'keys': {'type': 'array', 'items': object_schema({
        't': NUMBER, 'x': NUMBER, 'y': NUMBER, 'zoom': {'type': 'number', 'exclusiveMinimum': 0},
        'rot': NUMBER, 'ease': {'type': 'string', 'maxLength': 80},
    }, ['t'])},
    'interpolation': {'enum': ['eased', 'continuous']},
})
SHOT = object_schema({
    'id': ID, 't0': NUMBER, 't1': NUMBER, 'label': {'type': 'string', 'maxLength': 200},
    'bg': COLOR, 'camera': CAMERA,
    'camera_components': {'type': 'array', 'maxItems': 2,
                          'items': choice(['camera.parallax', 'camera.shake'])},
    'portrait': object_schema({'x': NUMBER, 'y': NUMBER,
                               'zoom': {'type': 'number', 'exclusiveMinimum': 0}}),
    'layers': {'type': 'array', 'minItems': 1, 'maxItems': 100,
               'items': choice(['layers.solid', 'layers.pillar', 'layers.flag', 'layers.quad', 'layers.quad-frame', 'layers.portal',
                                'layers.image', 'layers.image-portrait', 'layers.image-ink',
                                'layers.video', 'layers.text', 'layers.text-title'])},
}, ['id', 't0', 't1', 'layers'])

LYRIC_WORD = object_schema({
    'start': {'type': 'number', 'minimum': 0}, 'end': {'type': 'number', 'minimum': 0},
    'word': {'type': 'string', 'minLength': 1, 'maxLength': 120},
}, ['start', 'end', 'word'])
LYRIC_SEGMENT = object_schema({
    'start': {'type': 'number', 'minimum': 0}, 'end': {'type': 'number', 'minimum': 0},
    'text': {'type': 'string', 'minLength': 1, 'maxLength': 500},
    'words': {'type': 'array', 'maxItems': 200, 'items': LYRIC_WORD},
}, ['start', 'end', 'text'])
LYRICS = object_schema({
    'mode': {'enum': ['line', 'word']},
    'segments': {'type': 'array', 'minItems': 1, 'maxItems': 1000, 'items': LYRIC_SEGMENT},
    'style': object_schema({
        'color': COLOR, 'stroke': COLOR, 'strokeWidth': {'type': 'number', 'minimum': 0},
        'x': NUMBER, 'y': NUMBER, 'height': {'type': 'number', 'exclusiveMinimum': 0},
        'portrait_height': {'type': 'number', 'exclusiveMinimum': 0}, 'highlight_color': COLOR,
    }),
}, ['mode', 'segments'])

SCHEMA = object_schema({
    'component_schema': {'const': SCHEMA_ID},
    'engine': {'const': 'sovereign'},
    'duration': {'type': 'number', 'exclusiveMinimum': 0},
    'fps': {'type': 'integer', 'minimum': 1, 'maximum': 120},
    'music': object_schema({'asset_id': ID, 'start': {'type': 'number', 'minimum': 0},
                            'end': {'type': 'number', 'exclusiveMinimum': 0},
                            'source_offset': {'type': 'number', 'minimum': 0},
                            'volume': {'type': 'number', 'minimum': 0, 'maximum': 2}}, ['asset_id']),
    'lyrics': LYRICS,
    'assets': {'type': 'object', 'maxProperties': 200,
               'propertyNames': ID, 'additionalProperties': ID},
    'clips': {'type': 'object', 'maxProperties': 8,
              'propertyNames': ID, 'additionalProperties': ID},
    'finish': choice([name for name in CONTRACTS if name.startswith('finish.')]),
    'shots': {'type': 'array', 'minItems': 1, 'maxItems': 200, 'items': SHOT},
    'transitions': {'type': 'array', 'maxItems': 200,
                    'items': choice([name for name in CONTRACTS if name.startswith('transitions.')])},
}, ['component_schema', 'engine', 'duration', 'shots'])


class ComponentError(ValueError):
    def __init__(self, field, issue):
        self.field = field
        self.issue = issue
        super().__init__(f'{field}: {issue}')


def public_contract(ident):
    """Describe only components supported by this production adapter."""
    name = ident.removeprefix(PREFIX)
    schema = CONTRACTS.get(name)
    if schema is None:
        return None
    family = name.split('.', 1)[0]
    examples = {
        'layers.solid': {'color': '#222222'},
        'layers.pillar': {'color': '#252525'},
        'layers.quad': {'asset': 'imagen', 'corners': [[-3, -2], [3, -2], [3, 2], [-3, 2]]},
        'layers.quad-frame': {'asset': 'foto', 'parent': 'marco', 'rel': [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]},
        'layers.portal': {'shot': 'plano_fuente', 'w': 5, 'h': 3},
        'camera.parallax': {'keys': [{'t': 0, 'x': 0}, {'t': 2, 'x': 0.5}]},
        'camera.shake': {'events': [{'at': 1, 'amp': 0.1, 'dur': 0.3}]},
        'layers.flag': {'cloth': {'field': '#2244aa'}},
        'layers.image': {'asset': 'imagen', 'fit': 'contain'},
        'layers.image-portrait': {'asset': 'retrato', 'fit': 'contain'},
        'layers.image-ink': {'asset': 'silueta', 'ink': {'color': '#b82020'}, 'reveal_duration': 0.8},
        'layers.text-title': {'lines': [{'text': 'Título'}, {'text': 'Subtítulo'}]},
        'layers.video': {'asset': 'clip', 'fit': 'cover', 'source_in': 0, 'audio': 'mute'},
        'layers.text': {'text': 'Título', 'h': 1.2},
        'finish.clean': {}, 'finish.sepia': {},
        'transitions.crossfade': {'from': 'plano_a', 'to': 'plano_b', 't0': 3.5, 't1': 4.5},
        'transitions.cover-flag': {'from': 'plano_a', 'to': 'plano_b', 't0': 3.5, 't1': 4.5,
                                   'cloth': {'stripes': ['#2244aa', '#ffffff']}},
        'transitions.cover-waves': {'from': 'plano_a', 'to': 'plano_b', 't0': 3.5, 't1': 4.5, 'asset': 'oleaje'},
    }
    if name.startswith('finish.'):
        examples.setdefault(name, {})
    elif name.startswith('transitions.'):
        examples.setdefault(name, {'from': 'plano_a', 'to': 'plano_b', 't0': 3.5, 't1': 4.5})
    return {'id': PREFIX + name, 'schema_version': SCHEMA_ID,
            'family': family, 'data_schema': deepcopy(schema),
            'example': {'component': PREFIX + name, 'data': deepcopy(examples[name])},
            'formats': ['16x9', '9x16'],
            'time_units': 'seconds', 'availability': 'supported_by_adapter'}


def component_schema():
    return deepcopy(SCHEMA)


def _field(path):
    result = ''
    for part in path:
        result += f'[{part}]' if isinstance(part, int) else ('.' if result else '') + str(part)
    return result or '$'


def materialize(scene):
    """Validate a new component scene and return a native Sovereign scene."""
    errors = list(Draft202012Validator(SCHEMA).iter_errors(scene))
    if errors:
        error = errors[0]
        if error.validator == 'oneOf' and isinstance(error.instance, dict):
            component = error.instance.get('component')
            allowed = {option.get('properties', {}).get('component', {}).get('const')
                       for option in error.schema.get('oneOf', [])}
            if component not in allowed:
                raise ComponentError(_field([*error.absolute_path, 'component']), 'Componente no disponible para esta ubicación')
            name = component.removeprefix(PREFIX) if isinstance(component, str) and component.startswith(PREFIX) else ''
            contract = CONTRACTS.get(name)
            if contract is None:
                raise ComponentError(_field([*error.absolute_path, 'component']), 'Componente no disponible para esta ubicación')
            if 'data' not in error.instance:
                raise ComponentError(_field([*error.absolute_path, 'data']), 'Se requieren los datos del componente')
            data_errors = list(Draft202012Validator(contract).iter_errors(error.instance['data']))
            if data_errors:
                detail = data_errors[0]
                raise ComponentError(_field([*error.absolute_path, 'data', *detail.absolute_path]), detail.message)
        raise ComponentError(_field(error.absolute_path), error.message)

    duration = scene['duration']
    if 'music' in scene:
        start = scene['music'].get('start', 0)
        end = scene['music'].get('end', duration)
        if not 0 <= start < end <= duration:
            raise ComponentError('music', 'El intervalo de música debe estar dentro del video')
    assets = set(scene.get('assets', {}))
    clips = set(scene.get('clips', {}))
    if assets & clips or set(scene.get('assets', {}).values()) & set(scene.get('clips', {}).values()):
        raise ComponentError('clips', 'Las imágenes y los clips necesitan IDs distintos')
    ids = {}
    video_layers = 0
    shots = []
    for i, shot in enumerate(scene['shots']):
        field = f'shots[{i}]'
        if shot['id'] in ids:
            raise ComponentError(field + '.id', 'ID de plano duplicado')
        if not 0 <= shot['t0'] < shot['t1'] <= duration:
            raise ComponentError(field, 'El tiempo del plano debe estar dentro de la duración')
        ids[shot['id']] = shot
        native = {k: deepcopy(v) for k, v in shot.items() if k not in {'layers', 'camera_components'}}
        if shot.get('camera_components'):
            if 'camera' in shot:
                raise ComponentError(field + '.camera_components', 'Elige cámara nativa o componentes de cámara')
            camera = {}
            seen_cameras = set()
            for j, item in enumerate(shot['camera_components']):
                name = item['component'].removeprefix(PREFIX)
                if name in seen_cameras:
                    raise ComponentError(f'{field}.camera_components[{j}]', 'Componente de cámara duplicado')
                seen_cameras.add(name)
                value = item['data']
                if name == 'camera.parallax':
                    previous = -1
                    for key in value['keys']:
                        if not previous < key['t'] <= shot['t1'] - shot['t0']:
                            raise ComponentError(f'{field}.camera_components[{j}].data.keys', 'Las claves deben estar ordenadas y dentro del plano')
                        previous = key['t']
                    camera.update(deepcopy(value))
                else:
                    for event in value['events']:
                        if event['at'] + event['dur'] > shot['t1'] - shot['t0']:
                            raise ComponentError(f'{field}.camera_components[{j}].data.events', 'La sacudida excede el plano')
                    camera['shake'] = deepcopy(value['events'])
            native['camera'] = camera
        native['layers'] = []
        for j, component in enumerate(shot['layers']):
            name = component['component'].removeprefix(PREFIX)
            data = deepcopy(component['data'])
            if name in {'layers.image', 'layers.image-portrait', 'layers.image-ink', 'layers.quad', 'layers.quad-frame'} and data['asset'] not in assets:
                raise ComponentError(f'{field}.layers[{j}].data.asset', 'Recurso no declarado en assets')
            if name == 'layers.video':
                video_layers += 1
                if video_layers > 16:
                    raise ComponentError(f'{field}.layers[{j}]', 'Máximo 16 capas de video por composición')
                if data['asset'] not in clips:
                    raise ComponentError(f'{field}.layers[{j}].data.asset', 'Clip no declarado en clips')
            local_duration = shot['t1'] - shot['t0']
            local_start = data.get('t0', 0)
            local_end = data.get('t1', local_duration)
            if not 0 <= local_start < local_end <= local_duration:
                raise ComponentError(f'{field}.layers[{j}].data', 'El tiempo local de la capa debe estar dentro del plano')
            if name in {'layers.quad', 'layers.quad-frame'}:
                _validate_quad(data['corners'] if name == 'layers.quad' else data['rel'], f'{field}.layers[{j}].data')
                native['layers'].append({'type': 'quad', **data})
            elif name == 'layers.image-portrait':
                data.setdefault('sat', 0)
                data.setdefault('contrast', 1.18)
                data.setdefault('tint', '#f1e2c8')
                data['mask'] = {'cx': 0.5, 'cy': 0.48, 'rx': 0.55, 'ry': 0.56, 'soft': 0.45, **data.get('mask', {})}
                native['layers'].append({'type': 'image', **data})
            elif name == 'layers.image-ink':
                reveal = data.pop('reveal_duration', min(0.8, local_end - local_start))
                if reveal > local_end - local_start:
                    raise ComponentError(f'{field}.layers[{j}].data.reveal_duration', 'La revelación excede la capa')
                data['ink'] = {'color': '#b82020', 'rough': 5, 'dir': [1, 0.2], **data.get('ink', {})}
                data['anim'] = [{'t': local_start, 'reveal': 0}, {'t': local_start + reveal, 'reveal': 1}]
                native['layers'].append({'type': 'image', **data})
            elif name == 'layers.text-title':
                lines = data.pop('lines')
                stagger = data.pop('stagger', 0.3)
                entrance = data.pop('entrance_duration', 0.6)
                for n, line in enumerate(lines):
                    start = local_start + n * stagger
                    if start >= local_end:
                        raise ComponentError(f'{field}.layers[{j}].data.stagger', 'Las líneas deben entrar dentro de la capa')
                    line_y = line.get('y', data.get('y', 0) + (n - (len(lines) - 1) / 2) * 1.1)
                    settings = {**data, **line, 'y': line_y, 't0': start, 't1': local_end}
                    settings.setdefault('h', 0.9)
                    if 'id' in settings:
                        settings['id'] = f"{settings['id']}-{n + 1}"
                    settings['fadeIn'] = min(entrance, local_end - start)
                    native['layers'].append({'type': 'text', **settings})
            elif name == 'layers.video':
                source_in = data.pop('source_in', 0)
                source_out = data.pop('source_out', None)
                data.pop('audio', None)  # The existing clip preparation mutes source audio.
                if source_out is not None and source_out < source_in + local_end - local_start:
                    raise ComponentError(f'{field}.layers[{j}].data.source_out', 'El tramo del clip es más corto que la capa')
                video = {'source_in': source_in}
                if source_out is not None:
                    video['source_out'] = source_out
                native['layers'].append({'type': 'image', **data, 'video': video, 'endExclusive': True})
            else:
                native['layers'].append({'type': name.split('.', 1)[1], **data})
        shots.append(native)

    _validate_relationships(scene, ids)

    transitions = []
    for i, component in enumerate(scene.get('transitions', [])):
        data = deepcopy(component['data'])
        field = f'transitions[{i}].data'
        start, end = data['t0'], data['t1']
        if not 0 <= start < end <= duration:
            raise ComponentError(field, 'El tiempo de la transición debe estar dentro de la duración')
        if data['from'] == data['to']:
            raise ComponentError(field, 'La transición requiere dos planos distintos')
        for key in ('from', 'to'):
            shot = ids.get(data[key])
            if shot is None:
                raise ComponentError(field + '.' + key, 'El plano de la transición no existe')
            if not shot['t0'] <= start < end <= shot['t1']:
                raise ComponentError(field + '.' + key, 'El plano no cubre toda la transición')
        kind = component['component'].removeprefix(PREFIX + 'transitions.')
        if kind.startswith('cover-'):
            duration_local = end - start
            switch = data.pop('switch', 0.5)
            direction = -1 if data.pop('direction', 'forward') == 'reverse' else 1
            keys = [{'t': 0, 'x': -30 * direction}, {'t': duration_local * switch, 'x': 0, 'ease': 'inOutSine'},
                    {'t': duration_local, 'x': 30 * direction, 'ease': 'inOutSine'}]
            if kind == 'cover-pillar':
                layer = {'type': 'pillar', 'fixed': True, 'w': 24, 'h': 12,
                         'color': data.pop('color', '#151515'), 'edge': data.pop('edge', '#333333'), 'anim': keys}
            elif kind in {'cover-cloth', 'cover-flag'}:
                cloth = data.pop('cloth', None) if kind == 'cover-flag' else {'field': data.pop('color', '#334488')}
                layer = {'type': 'flag', 'fixed': True, 'x': -15, 'y': -6, 'w': 30, 'h': 18,
                         'cloth': cloth, 'pole': {'length': 0}, 'wind': {'amp': 0.1, 'freq': 0.8, 'speed': 1.2},
                         'anim': keys}
            else:
                asset = data.pop('asset')
                if asset not in assets:
                    raise ComponentError(field + '.asset', 'Recurso no declarado en assets')
                keys = [{'t': 0, 'y': -20 * direction}, {'t': duration_local * switch, 'y': 0, 'ease': 'inOutSine'},
                        {'t': duration_local, 'y': 20 * direction, 'ease': 'inOutSine'}]
                layer = {'type': 'image', 'asset': asset, 'fit': 'cover', 'overscan': 1.2, 'fixed': True, 'anim': keys}
            transitions.append({'type': 'cover', **data, 'switch': switch, 'layers': [layer]})
        else:
            transitions.append({'type': kind, **data})

    result = {key: deepcopy(value) for key, value in scene.items()
              if key not in {'component_schema', 'shots', 'transitions', 'finish', 'music', 'lyrics', 'clips'}}
    if clips:
        result['assets'] = {**result.get('assets', {}), **deepcopy(scene['clips'])}
        result['video_assets'] = sorted(clips)
    if scene.get('lyrics'):
        _add_lyrics(scene['lyrics'], shots, duration)
        result['lyrics'] = deepcopy(scene['lyrics'])
    usage = []
    for i, shot in enumerate(scene['shots']):
        for j, component in enumerate(shot['layers']):
            usage.append({'id': component['component'], 'location': f'shots.{i}.layers.{j}'})
        for j, component in enumerate(shot.get('camera_components', [])):
            usage.append({'id': component['component'], 'location': f'shots.{i}.camera_components.{j}'})
    for i, component in enumerate(scene.get('transitions', [])):
        usage.append({'id': component['component'], 'location': f'transitions.{i}'})
    if 'finish' in scene:
        usage.append({'id': scene['finish']['component'], 'location': 'finish'})
    result['component_provenance'] = {'schema': SCHEMA_ID, 'components': usage}
    result['shots'] = shots
    result['transitions'] = transitions
    if 'finish' in scene:
        finish = scene['finish']
        result['finish'] = {'look': finish['component'].removeprefix(PREFIX + 'finish.'),
                            **deepcopy(finish['data'])}
    return result


def _validate_quad(points, field):
    signs = []
    for i in range(4):
        a, b, c = points[i], points[(i + 1) % 4], points[(i + 2) % 4]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cross) < 1e-8:
            raise ComponentError(field, 'Las cuatro esquinas deben formar un cuadrilátero convexo')
        signs.append(cross > 0)
    if len(set(signs)) != 1:
        raise ComponentError(field, 'Las cuatro esquinas deben formar un cuadrilátero convexo')


def _validate_relationships(scene, shots):
    """Prevent ambiguous frame parents and recursive or unavailable portals."""
    layer_ids, graph, portal_fields = {}, {key: [] for key in shots}, {}
    for i, shot in enumerate(scene['shots']):
        for j, component in enumerate(shot['layers']):
            data = component['data']
            ident = data.get('id')
            if ident:
                if ident in layer_ids:
                    raise ComponentError(f'shots[{i}].layers[{j}].data.id', 'ID de capa duplicado')
                layer_ids[ident] = (shot['id'], component['component'])
    for i, shot in enumerate(scene['shots']):
        for j, component in enumerate(shot['layers']):
            name, data = component['component'].removeprefix(PREFIX), component['data']
            field = f'shots[{i}].layers[{j}].data'
            if name == 'layers.quad-frame':
                parent = layer_ids.get(data['parent'])
                if not parent or parent[0] != shot['id'] or parent[1] not in {
                    PREFIX + 'layers.image', PREFIX + 'layers.image-portrait', PREFIX + 'layers.image-ink'}:
                    raise ComponentError(field + '.parent', 'El marco debe referirse a una imagen del mismo plano')
            if name == 'layers.portal':
                target = shots.get(data['shot'])
                if target is None:
                    raise ComponentError(field + '.shot', 'El plano del portal no existe')
                start = shot['t0'] + data.get('t0', 0)
                end = shot['t0'] + data.get('t1', shot['t1'] - shot['t0'])
                if not target['t0'] <= start < end <= target['t1']:
                    raise ComponentError(field + '.shot', 'El plano del portal debe cubrir todo el intervalo')
                graph[shot['id']].append(data['shot'])
                portal_fields[(shot['id'], data['shot'])] = field + '.shot'
    state = {}
    def visit(ident):
        state[ident] = 1
        for target in graph[ident]:
            if state.get(target) == 1:
                raise ComponentError(portal_fields[(ident, target)], 'Los portales no pueden formar ciclos')
            if state.get(target) != 2:
                visit(target)
        state[ident] = 2
    for ident in graph:
        if not state.get(ident):
            visit(ident)
    @lru_cache(maxsize=None)
    def contains_video(ident):
        if any(item['component'] == PREFIX + 'layers.video' for item in shots[ident]['layers']):
            return True
        return any(contains_video(target) for target in graph[ident])
    for ident, targets in graph.items():
        for target in targets:
            if contains_video(target):
                raise ComponentError(portal_fields[(ident, target)], 'Los portales con clips de video aún no están disponibles')


def _add_lyrics(lyrics, shots, duration):
    """Add one native text layer per line/shot, with optional word marking.

    Timings are absolute; the renderer updates one bounded texture as the active
    word changes. The source lyrics remain in the saved scene for reproducibility.
    """
    style = lyrics.get('style', {})
    previous_end = 0
    items = []
    for i, segment in enumerate(lyrics['segments']):
        start, end = segment['start'], segment['end']
        field = f'lyrics.segments[{i}]'
        if not previous_end <= start < end <= duration:
            raise ComponentError(field, 'Las letras deben estar ordenadas y dentro del video')
        previous_end = end
        text = segment['text'].strip()
        if not text:
            raise ComponentError(field + '.text', 'La frase no puede estar vacía')
        # Keep lines readable and bound texture dimensions for the browser.
        if len(text) > 160:
            raise ComponentError(field + '.text', 'La frase admite hasta 160 caracteres; divídela en segmentos')
        wrapped = textwrap.fill(text, width=16, break_long_words=False, break_on_hyphens=False)
        words = []
        word_end = start
        cursor = 0
        for j, word in enumerate(segment.get('words', [])):
            if not word_end <= word['start'] < word['end'] <= end:
                raise ComponentError(f'{field}.words[{j}]', 'La palabra debe estar ordenada y dentro de la frase')
            word_end = word['end']
            target = word['word'].strip()
            if not target:
                raise ComponentError(f'{field}.words[{j}].word', 'La palabra no puede estar vacía')
            if lyrics['mode'] == 'word':
                position = wrapped.find(target, cursor)
                if position < 0:
                    raise ComponentError(f'{field}.words[{j}].word', 'La palabra debe aparecer en la frase y en el mismo orden')
                cursor = position + len(target)
                words.append({'start': word['start'], 'end': word['end'],
                              'offset': position, 'length': len(target)})
        items.append((start, end, wrapped, words))
    count = 0
    for shot in shots:
        for start, end, text, words in items:
            first, last = max(start, shot['t0']), min(end, shot['t1'])
            if first >= last:
                continue
            count += 1
            if count > 200:
                raise ComponentError('lyrics.segments', 'Demasiadas capas de letra para este motor; divide el video')
            longest = max(len(line) for line in text.split('\n'))
            lines = len(text.split('\n'))
            height = style.get('height', min(1.8, max(0.9, 0.68 * lines)))
            # Keep the wrapped texture inside the portrait safe width.
            portrait_height = style.get('portrait_height', min(height, 4.2 * (lines * 1.05 + 0.5) / (longest * 0.55 + 0.5)))
            layer = {'type': 'text', 'text': text, 'fixed': True,
                     'x': style.get('x', 0), 'y': style.get('y', 3.0), 'h': height,
                     'color': style.get('color', '#ffffff'), 'stroke': style.get('stroke', '#000000'),
                     'strokeWidth': style.get('strokeWidth', 0.04),
                     't0': first - shot['t0'], 't1': last - shot['t0'], 'endExclusive': True,
                     'portrait': {'h': portrait_height}}
            if words:
                layer['lyricWords'] = words
                layer['lyricHighlightColor'] = style.get('highlight_color', '#ffd54a')
            shot['layers'].append(layer)

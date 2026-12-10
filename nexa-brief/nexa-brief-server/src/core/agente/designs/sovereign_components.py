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
                       'stripesDir': {'enum': ['horizontal', 'vertical']}, 'canton': CANTON,
                       'emblems': {'type': 'array', 'maxItems': 6, 'items': object_schema({
                           'id': {'enum': ['hammer-sickle', 'star-outline']}, 'x': {'type': 'number', 'minimum': 0, 'maximum': 1},
                           'y': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'size': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 1},
                           'color': COLOR, 'rot': NUMBER}, ['id'])}})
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
# ---- movimiento común a todas las capas (tiempos locales del plano, en segundos)
EASE = {'type': 'string', 'maxLength': 40}
POS = {'type': 'number', 'exclusiveMinimum': 0}
UNIT = {'type': 'number', 'minimum': 0, 'maximum': 1}
ANIM_KEY = object_schema({'t': {'type': 'number', 'minimum': 0}, 'x': NUMBER, 'y': NUMBER,
                          's': {'type': 'number', 'minimum': 0}, 'r': NUMBER, 'o': UNIT,
                          'bias': NUMBER, 'bright': NUMBER, 'reveal': UNIT, 'ease': EASE}, ['t'])
ANIM = {'type': 'array', 'minItems': 1, 'maxItems': 40, 'items': ANIM_KEY}
SWAY = object_schema({'x': NUMBER, 'y': NUMBER, 'r': NUMBER, 'freq': {'type': 'number', 'minimum': 0, 'maximum': 5}})
LAYER_PORTRAIT = object_schema({'x': NUMBER, 'y': NUMBER, 'w': POS, 'h': POS, 'rot': NUMBER, 'enabled': {'type': 'boolean'}})
MOTION = {'anim': ANIM, 'sway': SWAY, 'pivot': VECTOR2, 'portrait': LAYER_PORTRAIT,
          'blend': {'enum': ['normal', 'add', 'screen', 'multiply']}, 'seed': NUMBER}
for options in (LAYER_OPTIONS, IMAGE_OPTIONS, TEXT_OPTIONS):
    options.update(MOTION)
IMAGE_OPTIONS['mask'] = MASK
FINISH_OPTIONS.update({'grade': {'enum': ['none', 'poster', 'noir']}, 'gate': UNIT, 'leak': UNIT,
                       'weave': {'type': 'number', 'minimum': 0, 'maximum': 4}, 'grainSize': {'type': 'number', 'minimum': 0.5, 'maximum': 4},
                       'aberration': {'type': 'number', 'minimum': 0, 'maximum': 0.01}, 'vignetteSoft': UNIT})

LONLAT = {'type': 'array', 'minItems': 2, 'maxItems': 2, 'prefixItems': [
    {'type': 'number', 'minimum': -180, 'maximum': 180}, {'type': 'number', 'minimum': -85, 'maximum': 85}]}
RECT = {'type': 'array', 'items': NUMBER, 'minItems': 4, 'maxItems': 4}
SOURCES2 = {'type': 'array', 'minItems': 1, 'maxItems': 12, 'items': VECTOR2}
TIMES = {'type': 'array', 'minItems': 1, 'maxItems': 40, 'items': {'type': 'number', 'minimum': 0}}
SQUAD_GROUP = object_schema({
    'shape': {'enum': ['v', 'rows', 'line']}, 'count': {'type': 'integer', 'minimum': 1, 'maximum': 60},
    'cols': {'type': 'integer', 'minimum': 1, 'maximum': 12}, 'spacing': POS,
    'planes': {'type': 'array', 'minItems': 1, 'maxItems': 60, 'items': {'type': 'array', 'items': NUMBER, 'minItems': 2, 'maxItems': 3}},
    'from': VECTOR2, 'to': VECTOR2, 'dur': POS, 'delay': {'type': 'number', 'minimum': 0},
    'size': POS, 'rot': NUMBER, 'flipX': {'type': 'boolean'}}, ['from', 'to'])
FIREWORK = object_schema({'at': {'type': 'number', 'minimum': 0}, 'x': NUMBER, 'y': NUMBER, 'color': COLOR, 'color2': COLOR}, ['at', 'x', 'y'])
MAP_GROUP = object_schema({'id': ID, 'countries': {'type': 'array', 'minItems': 1, 'maxItems': 80,
                                                   'items': {'type': 'string', 'minLength': 2, 'maxLength': 60}},
                           'color': COLOR, 'side': COLOR, 'highlight': COLOR,
                           'grid': object_schema({'color': COLOR, 'alpha': UNIT, 'size': POS, 'width': POS})}, ['countries'])
MAP_ARROW = object_schema({'path': {'type': 'array', 'minItems': 2, 'maxItems': 30, 'items': LONLAT},
                           't0': {'type': 'number', 'minimum': 0}, 't1': POS, 'width': {'type': 'number', 'exclusiveMinimum': 0, 'maximum': 0.2},
                           'head': POS, 'color': COLOR, 'side': COLOR, 'ease': EASE}, ['path'])
MAP_TOKEN = object_schema({'asset': ID, 'at': LONLAT, 'height': POS, 'dx': NUMBER, 'dy': NUMBER, 'rot': NUMBER,
                           'anchorY': UNIT,
                           'rise': object_schema({'at': {'type': 'number', 'minimum': 0}, 'dur': POS}),
                           'break': object_schema({'at': {'type': 'number', 'minimum': 0}, 'dur': POS, 'color': COLOR})}, ['asset', 'at'])
BEAM = object_schema({'x': NUMBER, 'y': NUMBER, 'angle': NUMBER,
                      'sweep': object_schema({'amp': NUMBER, 'freq': {'type': 'number', 'minimum': 0}, 'phase': NUMBER})}, ['x', 'y'])
BOMB_EMITTER = object_schema({'from': VECTOR2, 'to': VECTOR2, 'dur': POS, 'delay': {'type': 'number', 'minimum': 0},
                              'at': {'type': 'number', 'minimum': 0}, 'count': {'type': 'integer', 'minimum': 1, 'maximum': 40},
                              'interval': POS, 'offset': VECTOR2, 'size': POS}, ['from', 'to'])
LENS = object_schema({'x': NUMBER, 'y': NUMBER, 'r': POS, 'zoom': POS,
                      'center': {'type': 'array', 'items': UNIT, 'minItems': 2, 'maxItems': 2}, 'opacity': UNIT}, ['x', 'y', 'r'])
FLAME_SOURCE = {'type': 'array', 'items': NUMBER, 'minItems': 2, 'maxItems': 4}
FX = {
    'layers.sunburst': ({'size': POS, 'count': {'type': 'integer', 'minimum': 4, 'maximum': 80}, 'colorA': COLOR, 'colorB': COLOR,
                         'core': COLOR, 'coreAlpha': UNIT, 'glow': UNIT, 'spin': NUMBER}, []),
    'layers.rays': ({'color': COLOR, 'intensity': UNIT, 'count': {'type': 'integer', 'minimum': 1, 'maximum': 40},
                     'speed': NUMBER, 'spread': {'type': 'number', 'minimum': 0, 'maximum': 3}, 'sharp': {'type': 'number', 'minimum': 0}}, []),
    'layers.smoke': ({'sources': SOURCES2, 'color': COLOR, 'alpha': UNIT, 'height': POS, 'width': POS, 'drift': NUMBER}, ['sources']),
    'layers.particles': ({'preset': {'enum': ['dust', 'embers', 'bubbles', 'sparks', 'debris', 'fireworks']},
                          'count': {'type': 'integer', 'minimum': 1, 'maximum': 2000}, 'size': POS, 'alpha': UNIT,
                          'color': COLOR, 'color2': COLOR, 'speed': NUMBER, 'region': RECT, 'at': {'type': 'number', 'minimum': 0},
                          'origin': VECTOR2, 'angle': NUMBER, 'cone': {'type': 'number', 'minimum': 0}, 'gravity': NUMBER,
                          'life': POS, 'drift': NUMBER, 'fall': NUMBER,
                          'bursts': {'type': 'array', 'minItems': 1, 'maxItems': 20, 'items': FIREWORK}}, ['preset']),
    'layers.flash': ({'at': TIMES, 'size': POS, 'dur': POS, 'stretch': POS, 'color': COLOR}, ['at']),
    'layers.star': ({'size': POS, 'light': COLOR, 'dark': COLOR, 'stroke': COLOR}, []),
    'layers.squadron': ({'asset': ID, 'color': COLOR, 'tint': COLOR, 'bias': NUMBER, 'size': POS,
                         'groups': {'type': 'array', 'minItems': 1, 'maxItems': 8, 'items': SQUAD_GROUP}}, ['groups']),
    'layers.mapboard': ({'bbox': {'type': 'array', 'minItems': 2, 'maxItems': 2, 'items': LONLAT},
                         'projection': {'enum': ['conic', 'mercator']}, 'angle': NUMBER,
                         'sea': COLOR, 'land': COLOR, 'landShadow': COLOR, 'border': COLOR, 'borderWidth': POS,
                         'extrude': {'type': 'number', 'minimum': 0, 'maximum': 0.05},
                         'groups': {'type': 'array', 'maxItems': 12, 'items': MAP_GROUP},
                         'arrows': {'type': 'array', 'maxItems': 12, 'items': MAP_ARROW},
                         'tokens': {'type': 'array', 'maxItems': 12, 'items': MAP_TOKEN},
                         'corners': POINTS, 'bias': NUMBER}, ['bbox']),
    'layers.searchlight': ({'intensity': UNIT, 'beams': {'type': 'array', 'minItems': 1, 'maxItems': 8, 'items': BEAM}}, ['beams']),
    'layers.extrude': ({'text': {'type': 'string', 'minLength': 1, 'maxLength': 120}, 'font': {'enum': ['SovereignDisplay', 'SovereignCJK']},
                        'weight': {'type': 'string', 'maxLength': 4}, 'color': COLOR, 'colorTop': COLOR, 'side': COLOR, 'sideDark': COLOR,
                        'depth': {'type': 'number', 'minimum': 0, 'maximum': 0.6}, 'dir': VECTOR2,
                        'outline': {'type': 'number', 'minimum': 0, 'maximum': 0.2}, 'outlineColor': COLOR,
                        'letterSpacing': NUMBER, 'lineHeight': POS, 'align': {'enum': ['center', 'left', 'right']},
                        'wear': UNIT, 'taper': NUMBER, 'skew': NUMBER, 'corners': POINTS}, ['text']),
    'layers.flames': ({'sources': {'type': 'array', 'minItems': 1, 'maxItems': 8, 'items': FLAME_SOURCE},
                       'outer': COLOR, 'mid': COLOR, 'core': COLOR, 'alpha': UNIT, 'speed': NUMBER, 'scale': POS,
                       'lick': {'type': 'number', 'minimum': 0, 'maximum': 2}, 'soft': {'type': 'number', 'minimum': 0, 'maximum': 0.2}}, ['sources']),
    'layers.bombs': ({'emitters': {'type': 'array', 'minItems': 1, 'maxItems': 8, 'items': BOMB_EMITTER},
                      'gravity': NUMBER, 'drop': NUMBER, 'inherit': NUMBER, 'spread': {'type': 'number', 'minimum': 0},
                      'size': POS, 'life': POS, 'asset': ID, 'tint': COLOR}, ['emitters']),
    'layers.water': ({'color': COLOR, 'far': COLOR, 'glint': COLOR, 'glints': {'type': 'number', 'minimum': 0, 'maximum': 2},
                      'band': POS, 'bandX': UNIT, 'speed': NUMBER, 'scale': POS, 'perspective': POS, 'edge': UNIT}, []),
    'layers.lens': ({'lenses': {'type': 'array', 'minItems': 1, 'maxItems': 4, 'items': LENS}, 'shot': ID, 'asset': ID,
                     'time': {'enum': ['global', 'local']}, 'offset': NUMBER, 'zoom': POS,
                     'center': {'type': 'array', 'items': UNIT, 'minItems': 2, 'maxItems': 2},
                     'distort': {'type': 'number', 'minimum': -1, 'maximum': 2}, 'aberration': {'type': 'number', 'minimum': 0, 'maximum': 0.1},
                     'vignette': UNIT, 'rim': UNIT, 'rimColor': COLOR, 'rimAlpha': UNIT, 'glare': {'type': 'number', 'minimum': 0, 'maximum': 2},
                     'tint': COLOR}, ['lenses']),
    'layers.crumble': ({'asset': ID, 'fit': {'enum': ['cover', 'contain', 'rect']},
                        'region': {'type': 'array', 'items': UNIT, 'minItems': 4, 'maxItems': 4},
                        'grid': {'type': 'array', 'items': {'type': 'integer', 'minimum': 2, 'maximum': 60}, 'minItems': 2, 'maxItems': 2},
                        'at': {'type': 'number', 'minimum': 0}, 'dur': POS, 'dir': VECTOR2, 'jitter': UNIT, 'speed': NUMBER,
                        'gravity': NUMBER, 'spin': NUMBER, 'life': POS, 'overlap': {'type': 'number', 'minimum': 0, 'maximum': 0.5}, 'tint': COLOR}, ['asset']),
}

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
        'from': {'anyOf': [ID, {'type': 'null'}]}, 'to': {'anyOf': [ID, {'type': 'null'}]}, 't0': NUMBER, 't1': NUMBER,
        'ease': {'type': 'string', 'maxLength': 80}, 'color': COLOR,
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
CONTRACTS['transitions.fade']['properties'].update({'from': {'anyOf': [ID, {'type': 'null'}]}, 'to': {'anyOf': [ID, {'type': 'null'}]}})

COVER_COMMON = {'from': ID, 'to': ID, 't0': NUMBER, 't1': NUMBER,
                'switch': {'type': 'number', 'exclusiveMinimum': 0, 'exclusiveMaximum': 1},
                'direction': {'enum': ['forward', 'reverse']}}
CONTRACTS['transitions.cover-pillar'] = entry({**COVER_COMMON, 'color': COLOR, 'edge': COLOR}, ['from', 'to', 't0', 't1'])
CONTRACTS['transitions.cover-cloth'] = entry({**COVER_COMMON, 'color': COLOR}, ['from', 'to', 't0', 't1'])
CONTRACTS['transitions.cover-flag'] = entry({**COVER_COMMON, 'cloth': CLOTH}, ['from', 'to', 't0', 't1', 'cloth'])
CONTRACTS['transitions.cover-waves'] = entry({**COVER_COMMON, 'asset': ID}, ['from', 'to', 't0', 't1', 'asset'])


for _name, (_props, _required) in FX.items():
    CONTRACTS[_name] = entry({**LAYER_OPTIONS, **_props}, _required)
# Capas que fijan su propia animación: no aceptan anim libre.
for _name in ('layers.image-ink', 'layers.text-title'):
    CONTRACTS[_name] = deepcopy(CONTRACTS[_name])
    CONTRACTS[_name]['properties'].pop('anim', None)
CONTRACTS['transitions.glitch'] = entry({**TRANSITION_COMMON, 'slices': {'type': 'integer', 'minimum': 2, 'maximum': 80},
                                         'shift': {'type': 'number', 'minimum': 0, 'maximum': 0.5}, 'split': {'type': 'number', 'minimum': 0, 'maximum': 0.05},
                                         'steps': {'type': 'integer', 'minimum': 1, 'maximum': 40}, 'bars': UNIT, 'seed': NUMBER},
                                        ['from', 'to', 't0', 't1'])
CONTRACTS['transitions.cut'] = entry({**TRANSITION_COMMON, 'switch': {'type': 'number', 'exclusiveMinimum': 0, 'exclusiveMaximum': 1}},
                                     ['from', 'to', 't0', 't1'])
CONTRACTS['finish.cortometraje'] = entry(FINISH_OPTIONS)
LAYER_NAMES = ['layers.solid', 'layers.pillar', 'layers.flag', 'layers.quad', 'layers.quad-frame', 'layers.portal',
               'layers.image', 'layers.image-portrait', 'layers.image-ink', 'layers.video', 'layers.text', 'layers.text-title', *FX]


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
    'shake': {'type': 'array', 'maxItems': 50, 'items': SHAKE},
})
SHOT = object_schema({
    'id': ID, 't0': NUMBER, 't1': NUMBER, 'label': {'type': 'string', 'maxLength': 200},
    'bg': COLOR, 'camera': CAMERA,
    'camera_components': {'type': 'array', 'maxItems': 2,
                          'items': choice(['camera.parallax', 'camera.shake'])},
    'portrait': object_schema({'x': NUMBER, 'y': NUMBER,
                               'zoom': {'type': 'number', 'exclusiveMinimum': 0}}),
    'layers': {'type': 'array', 'minItems': 1, 'maxItems': 100,
               'items': choice(LAYER_NAMES)},
    'finish': object_schema(FINISH_OPTIONS),
    'drift': object_schema({'x': NUMBER, 'y': NUMBER, 'rot': NUMBER}),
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
        'layers.sunburst': {'x': 0, 'y': 3.5, 'size': 40, 'count': 30, 'colorA': '#efd8a8', 'colorB': '#c9473a', 'spin': -0.005},
        'layers.rays': {'x': 0, 'y': -5, 'w': 24, 'h': 14, 'color': '#f2e3c4', 'intensity': 0.14, 'count': 10},
        'layers.smoke': {'sources': [[-3, 2], [1, 2.4]], 'color': '#241b16', 'alpha': 0.35, 'height': 4, 'width': 0.4, 'drift': 0.6},
        'layers.particles': {'preset': 'embers', 'count': 80, 'size': 0.05, 'color': '#ffc070', 'color2': '#ff5a20', 'blend': 'add', 'region': [-6, -4, 12, 6]},
        'layers.flash': {'x': 2, 'y': -1, 'at': [0.4, 1.2], 'size': 3, 'dur': 0.25},
        'layers.star': {'x': 0, 'y': 0, 'size': 5, 'anim': [{'t': 0, 's': 0.7, 'r': -20}, {'t': 0.5, 's': 1, 'r': 0, 'ease': 'outBack'}]},
        'layers.squadron': {'asset': 'avion', 'groups': [{'shape': 'v', 'count': 5, 'spacing': 1.2, 'from': [9, -3], 'to': [-4, -4], 'dur': 3, 'size': 1.2}]},
        'layers.mapboard': {'bbox': [[104, 36], [144, 55]], 'groups': [{'countries': ['Russia'], 'color': '@red'}],
                            'arrows': [{'path': [[113.5, 47.6], [120, 46], [125.3, 43.9]], 't0': 0.3, 't1': 1.9}],
                            'tokens': [{'asset': 'ficha', 'at': [125.3, 43.9], 'height': 2, 'break': {'at': 2, 'dur': 0.5}}],
                            'corners': [[-10.5, -2.6], [10.5, -2.6], [17.5, 6.8], [-17.5, 6.8]]},
        'layers.searchlight': {'intensity': 0.3, 'beams': [{'x': -5, 'y': 1, 'angle': -15, 'sweep': {'amp': 8, 'freq': 0.2, 'phase': 0}}]},
        'layers.extrude': {'text': '大東亞新秩序', 'font': 'SovereignCJK', 'x': 0, 'y': -2, 'h': 2.2, 'color': '#efe3c8', 'side': '#6b1712',
                           'anim': [{'t': 0, 's': 1.25, 'o': 0}, {'t': 0.35, 's': 1, 'o': 1, 'ease': 'outCubic'}], 'portrait': {'h': 1.3}},
        'layers.flames': {'sources': [[-0.5, -0.5, 2.8, 3.6], [1.5, -0.1, 2.2, 3.0]], 'speed': 1.6, 'lick': 0.6},
        'layers.bombs': {'emitters': [{'from': [8.6, -1.4], 'to': [-4.4, -2.4], 'dur': 2.1, 'at': 0.45, 'count': 9, 'interval': 0.11, 'offset': [0.3, 0.8]}]},
        'layers.water': {'x': 0, 'y': 3, 'w': 24, 'h': 3.2, 'color': '#06080b', 'far': '#2b3440', 'glint': '#d8e4ff'},
        'layers.lens': {'shot': 'plano_vista', 'time': 'local', 'lenses': [{'x': -2.57, 'y': -1.06, 'r': 1.46}, {'x': 2.59, 'y': -1.06, 'r': 1.46}]},
        'layers.crumble': {'asset': 'estatua', 'fit': 'rect', 'x': 3, 'y': 0.4, 'h': 8.8, 'region': [0, 0, 1, 0.86], 'at': 1.5, 'dur': 1.8, 'dir': [1, -0.35]},
        'transitions.glitch': {'from': 'plano_a', 'to': 'plano_b', 't0': 3.5, 't1': 3.8, 'ease': 'linear'},
        'transitions.cut': {'from': 'plano_a', 'to': 'plano_b', 't0': 3.48, 't1': 3.52},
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
            if 'anim' in data:
                previous = -1
                for key in data['anim']:
                    if not previous <= key['t'] <= local_duration:
                        raise ComponentError(f'{field}.layers[{j}].data.anim', 'Las claves deben estar ordenadas y dentro del plano')
                    previous = key['t']
            if name in FX:
                for path, ref in _asset_refs(data):
                    if ref not in assets:
                        raise ComponentError(f'{field}.layers[{j}].data.{path}', 'Recurso no declarado en assets')
            if name == 'layers.lens' and ('shot' in data) == ('asset' in data):
                raise ComponentError(f'{field}.layers[{j}].data', 'La lente muestra un plano (shot) o una imagen (asset), no ambos')
            if name == 'layers.lens' and data.get('shot') == shot['id']:
                raise ComponentError(f'{field}.layers[{j}].data.shot', 'La lente no puede mostrar su propio plano')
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
            if data[key] is None:
                continue  # fundido desde o hacia el color (negro por defecto): solo crossfade y fade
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



def _asset_refs(value, path=''):
    """Pares (ruta, id) de cada clave asset anidada (fichas del mapa, sprites, lente)."""
    if isinstance(value, dict):
        for key, item in value.items():
            sub = f'{path}.{key}' if path else key
            if key == 'asset' and isinstance(item, str):
                yield sub, item
            else:
                yield from _asset_refs(item, sub)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from _asset_refs(item, f'{path}[{i}]')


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
            if name == 'layers.lens' and 'shot' in data:
                if data['shot'] not in shots:
                    raise ComponentError(field + '.shot', 'El plano de la lente no existe')
                if data.get('time', 'global') == 'global':
                    target = shots[data['shot']]
                    start = shot['t0'] + data.get('t0', 0)
                    end = shot['t0'] + data.get('t1', shot['t1'] - shot['t0'])
                    if not target['t0'] <= start < end <= target['t1']:
                        raise ComponentError(field + '.shot', 'Con time global el plano de la lente debe cubrir el intervalo; usa time local')
                graph[shot['id']].append(data['shot'])
                portal_fields[(shot['id'], data['shot'])] = field + '.shot'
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

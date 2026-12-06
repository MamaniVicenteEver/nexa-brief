#!/usr/bin/env python3
"""Frontline · genera schema/story.schema.json y schema/scene.schema.json a partir de los registros reales
(recetas de kit/recipes.py, capas de layers/index.js, presets de transiciones, looks, emblemas y fuentes).
Uso: python3 tools/build_schema.py   (desde _engine/ o con cualquier cwd)"""
import json, re, sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE / 'kit'))
from recipes import RECIPES  # noqa: E402

layers_src = (ENGINE / 'layers/index.js').read_text()
block = layers_src[layers_src.index('export const LAYERS'):layers_src.index('};', layers_src.index('export const LAYERS'))]
LAYER_TYPES = sorted(set(re.findall(r'(?:^|[\s,{])([a-z0-9]+)(?=\s*[,:]|\s*$)', block.split('{', 1)[1], re.M)) - {'d', 'w', 'preset'})
preset = lambda n: sorted(json.loads((ENGINE / 'presets' / n).read_text()).keys())
TRANSITIONS, LOOKS, EMBLEMS, FONTS = preset('transitions.json'), preset('looks.json'), preset('emblems.json'), preset('fonts.json')
SHAPES = sorted(set(re.findall(r"case '([a-z]+)'", (ENGINE / 'layers/screen.js').read_text())))

flag_id = {'enum': preset('flags.json')}
num = {'type': 'number'}
keyed = lambda v: {'description': 'valor fijo o claves [[t, valor, ease?], …] (t local al plano)', 'anyOf': [v, {'type': 'array', 'items': {'type': 'array', 'minItems': 2, 'maxItems': 3}}]}
transition = {'type': 'object', 'description': 'transición de entrada (presets/transitions.json); align 0 empieza en el corte, 1 termina en el corte',
              'properties': {'preset': {'enum': TRANSITIONS}, 'type': {'enum': TRANSITIONS}, 'dur': num, 'align': {'type': 'number', 'minimum': 0, 'maximum': 1}, 'color': {'type': 'string'}}}
finish = {'type': 'object', 'description': 'acabado (presets/looks.json) + valores sueltos', 'properties': {'look': {'enum': LOOKS}}, 'additionalProperties': True}
film = {'type': 'object', 'description': 'intensidad mínima de la textura de película en todo el video',
        'properties': {key: {'type': 'number', 'minimum': 0, 'maximum': 1} for key in ('grain', 'scratches', 'dust', 'flicker')},
        'additionalProperties': False}
captions = {'type': ['object', 'null'], 'properties': {
    'style': {'type': 'object', 'properties': {'size': num, 'y': num, 'portraitY': num, 'font': {'enum': FONTS}, 'color': {'type': 'string'}}},
    'items': {'type': 'array', 'items': {'type': 'object', 'required': ['t0', 't1', 'text'], 'properties': {'t0': num, 't1': num, 'text': {'type': 'string'}}}}}}
audio = {'type': ['object', 'null'], 'properties': {'src': {'type': 'string'}, 'offset': num}}
unit = {'type': 'number', 'minimum': 0, 'maximum': 1}
point = {'type': 'array', 'items': unit, 'minItems': 2, 'maxItems': 2}
flag = {'type': 'object', 'properties': {
    **{k: {'type': 'string'} for k in ('bg', 'image', 'disc', 'emblemColor', 'logo', 'logoColor')},
    'stripes': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1},
    'stripeDirection': {'enum': ['horizontal', 'vertical']},
    'discSize': unit, 'discPos': point, 'emblem': {'enum': EMBLEMS},
    'emblemSize': unit, 'emblemPos': point, 'logoSize': unit, 'logoPos': point,
}}
flag_options = {
    'flag': flag_id,
    'w': {'type': 'number', 'exclusiveMinimum': 0}, 'h': {'type': 'number', 'exclusiveMinimum': 0},
    'windMps': {'type': 'number', 'minimum': 5, 'maximum': 10, 'default': 7},
    'pole': {'type': ['number', 'boolean']}, 'poleColor': {'type': 'string', 'default': '#171819'},
    'wave': {'type': 'number', 'minimum': 0, 'default': 0.12}, 'speed': num, 'phase': num, 'design': flag,
}

side = {'type': 'object', 'properties': {'name': {'type': 'string'}, 'emblem': {'enum': EMBLEMS}, 'roundelFill': {'type': 'string'}, 'emblemColor': {'type': 'string'}, 'territory': {'type': 'string'}, 'flag': {'anyOf': [flag, flag_id]}}}

street_map = {
    'type': 'object', 'required': ['src', 'era', 'attribution'],
    'properties': {
        'src': {'type': 'string', 'minLength': 1, 'description': 'Imagen local relativa a la escena o engine:.'},
        'era': {'enum': ['current', 'historical']},
        'attribution': {'type': 'string', 'minLength': 1, 'maxLength': 80},
        'creditPlacement': {'enum': ['credits', 'map'], 'description': 'Créditos de la producción o atribución sobre el plano.'},
        'year': {'type': 'integer'},
    },
    'if': {'properties': {'era': {'const': 'historical'}}},
    'then': {'required': ['year']},
    'else': {'not': {'required': ['year']}},
}
street_options = {'streetMap': street_map, 'darkness': {**unit, 'default': 0.65}}
street_point = {'type': 'array', 'minItems': 2, 'maxItems': 2, 'prefixItems': [
    {'type': 'number', 'minimum': -1050, 'maximum': 1050},
    {'type': 'number', 'minimum': -700, 'maximum': 700},
]}
street_approach = {'type': 'object', 'additionalProperties': False,
                   'properties': {'start': street_point, 'target': street_point}}

story = {
    '$schema': 'https://json-schema.org/draft/2020-12/schema', '$id': 'frontline/story.schema.json', 'title': 'Frontline · story.json (frontline-story-v1)',
    'description': 'Guion de un video Frontline: escenas seguidas con tiempos absolutos de la canción y una receta cada una. kit/build_scene.py lo convierte en scene.json. Campos de cada receta y beat: BIBLIOTECA.md y catalog.json (grupo recipes).',
    'type': 'object', 'required': ['id', 'scenes'],
    'properties': {
        'id': {'type': 'string'}, 'title': {'type': 'string'}, 'duration': {'type': 'number', 'exclusiveMinimum': 0}, 'audio': audio,
        'art': {'type': 'string', 'default': 'art/', 'description': 'carpeta de láminas relativa al story (con _art.json)'},
        'aliases': {'type': 'object', 'additionalProperties': {'type': 'string'}, 'description': 'alias de recurso → clave de lámina (por defecto badge → cut-badge, eagle → cut-eagle)'},
        'sides': {'type': 'object', 'properties': {'own': side, 'enemy': side}, 'additionalProperties': side},
        'finish': finish, 'film': film, 'globe': {'type': 'object', 'description': 'colores y texturas del globo por defecto'}, 'captions': captions,
        'scenes': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['id', 'recipe', 't0', 't1'], 'properties': {
            'id': {'type': 'string'}, 'label': {'type': 'string'}, 'recipe': {'enum': sorted(RECIPES)}, 't0': num, 't1': num, 'in': transition,
            'portrait': {'type': 'object', 'description': 'ajuste vertical 9:16 de la escena', 'properties': {'width': num, 'fovScale': num, 'fov': num}},
            'data': {'type': 'object', 'description': 'parámetros de la receta (BIBLIOTECA.md)'}},
            'if': {'properties': {'recipe': {'const': 'city_plan'}}},
            'then': {'properties': {'data': {'properties': {**street_options, 'approach': street_approach}}}}}},
    },
}
layer = {'type': 'object', 'required': ['type'], 'properties': {
    'type': {'enum': LAYER_TYPES}, 'id': {'type': 'string'}, 'order': num, 'space': {'enum': ['world', 'screen']},
    't0': num, 't1': num, 'fadeIn': num, 'fadeOut': num, 'opacity': keyed(num),
    'at': {'description': 'globo {lon, lat, alt} · maqueta y pantalla [x, y, z] (admite claves)'}, 'heading': keyed(num), 'tilt': keyed(num), 'roll': keyed(num), 'scale': keyed(num),
    'face': {'enum': ['yaw', 'camera']}, 'kind': {'enum': SHAPES, 'description': 'solo shape'}, 'fit': {'enum': ['cover', 'contain', 'none']},
    'in': {'type': 'object', 'properties': {'at': num, 'dur': num, 'ease': {'type': 'string'}, 'from': {'type': 'object'}}},
    'out': {'type': 'object', 'properties': {'at': num, 'dur': num, 'ease': {'type': 'string'}, 'to': {'type': 'object'}}},
    'style': {'type': ['object', 'string'], 'description': 'partículas: objeto que sobrescribe el preset · flecha: solid | dashed | …'}}, 'additionalProperties': True}
layer['allOf'] = [{
    'if': {'properties': {'type': {'const': 'flag'}}},
    'then': {'properties': flag_options},
}, {
    'if': {'required': ['kind'], 'properties': {'type': {'const': 'shape'}, 'kind': {'const': 'streets'}}},
    'then': {'properties': street_options},
}]
shot = {'type': 'object', 'required': ['world', 't0', 't1'], 'properties': {
    'id': {'type': 'string'}, 'label': {'type': 'string'}, 'world': {'enum': ['globe', 'stage', 'screen']}, 't0': num, 't1': num, 'in': transition, 'finish': finish,
    'bg': {'type': 'string'}, 'fog': {'type': 'object'}, 'globe': {'type': 'object'},
    'camera': {'type': 'object', 'properties': {'keys': {'type': 'array', 'items': {'type': 'object', 'required': ['t'], 'properties': {'t': num, 'ease': {'type': 'string'}}}},
                                                 'spline': {'type': 'boolean'}, 'shake': {'type': 'array'}, 'portraitFov': num, 'portraitFovScale': num, 'portraitWidth': num, 'near': num, 'far': num}},
    'layers': {'type': 'array', 'items': {'$ref': '#/$defs/layer'}}}}
scene = {
    '$schema': 'https://json-schema.org/draft/2020-12/schema', '$id': 'frontline/scene.schema.json', 'title': 'Frontline · scene.json',
    'description': 'Escena compilada que lee el motor. Tiempos de plano absolutos; todo lo de dentro del plano es local. Parámetros de cada capa en catalog.json.',
    'type': 'object', 'required': ['engine', 'duration', 'shots'],
    'properties': {'engine': {'const': 'frontline'}, 'version': {'type': 'integer'}, 'id': {'type': 'string'}, 'title': {'type': ['string', 'null']},
                   'duration': {'type': 'number', 'exclusiveMinimum': 0}, 'audio': audio, 'assets': {'type': 'object', 'additionalProperties': {'type': 'string'}},
                   'finish': finish, 'film': film, 'globe': {'type': ['object', 'null']}, 'captions': captions, 'portraitWidth': num,
                   'shots': {'type': 'array', 'minItems': 1, 'items': {'$ref': '#/$defs/shot'}}},
    '$defs': {'shot': shot, 'layer': layer},
}
out = ENGINE / 'schema'; out.mkdir(exist_ok=True)
(out / 'story.schema.json').write_text(json.dumps(story, ensure_ascii=False, indent=1))
(out / 'scene.schema.json').write_text(json.dumps(scene, ensure_ascii=False, indent=1))
print('capas', LAYER_TYPES); print('recetas', sorted(RECIPES)); print('formas', SHAPES)

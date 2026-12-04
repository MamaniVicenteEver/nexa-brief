#!/usr/bin/env python3
"""Frontline · catálogo de componentes y demos del Showcase.

Genera, a partir de las definiciones de este archivo y de la escena del video demo:
  _engine/catalog.json                 catálogo del motor (rutas relativas)
  _engine/showcase/components.json     lo que lee showcase.html
  _engine/showcase/demos/<id>.json     una escena mínima por componente (fondo liso, sin mapa)
  --definitions <dir>                  además escribe design.json + catalog.json para _tools/design-definitions/<diseño>/

Uso:
    python3 tools/build_catalog.py [--project ..] [--public-prefix /api/v1/explainer/files/bundled/node_visual/frontline-briefing]
                                   [--definitions <src/templates/_tools/design-definitions/frontline-briefing>]
"""
import argparse
import hashlib
import json
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
RED, GOLD, WHITE, INK, PLATE = '#a3191b', '#d6b25e', '#f2efe8', '#151515', 'rgba(38,38,38,0.62)'
PAPER = '#efeee9'          # fondo liso de las demos
ART = '../../../assets/art/'


def P(type_, default, summary):
    return {'type': type_, 'default': default, 'summary': summary}


# Propiedades comunes a toda capa (animables con [[t, valor, ease]] salvo t0/t1).
COMMON = {
    'at': P('array|object', '[0,0,0] | {lon,lat,alt}', 'posición: px en screen, unidades en stage, {lon,lat,alt} en globe'),
    'offset': P('array', '[0,0,0]', 'desplazamiento local (animable)'),
    'heading': P('number', 0, 'giro sobre la vertical, grados'),
    'tilt': P('number', 0, 'inclinación; -90 la acuesta sobre el suelo con el borde superior al norte'),
    'roll': P('number', 0, 'giro en el plano, grados'),
    'scale': P('number|array', 1, 'escala (animable)'),
    'opacity': P('number', 1, 'opacidad (animable)'),
    'face': P('string', 'none', "'yaw' gira hacia la cámara sobre la vertical; 'camera' mira siempre a cámara"),
    't0': P('number', 'inicio del plano', 'aparece (segundos locales del plano)'),
    't1': P('number', 'fin del plano', 'desaparece'),
    'fadeIn': P('number', 0, 'fundido de entrada, s'),
    'fadeOut': P('number', 0, 'fundido de salida, s'),
    'in': P('object', '{at,dur,ease,from}', 'animación de entrada: from = {opacity, scale, offset, tilt, roll}'),
    'out': P('object', '{at,dur,ease,to}', 'animación de salida'),
    'order': P('number', 'orden de la capa', 'orden de dibujo'),
    'space': P('string', 'world', "'screen' dentro de un plano 3D = capa HUD en píxeles 1920x1080"),
}


def merge(*ds):
    out = {}
    for d in ds: out.update(d)
    return out


def scene(id_, shots, assets=(), duration=None, look='clean'):
    art = json.loads((ENGINE.parent / 'assets/art/_art.json').read_text()) if (ENGINE.parent / 'assets/art/_art.json').exists() else {}
    return {'engine': 'frontline', 'version': 1, 'id': id_, 'duration': duration or max(s['t1'] for s in shots),
            'assets': {a: ART + art.get(a, {}).get('file', f'{a}.webp') for a in assets}, 'finish': {'look': look}, 'shots': shots}


def screen_shot(layers, dur=4, bg=PAPER, camera=None, **kw):
    return {'id': 'demo', 'world': 'screen', 't0': 0, 't1': dur, 'bg': bg, 'camera': camera or {'keys': [{'t': 0, 'zoom': 1.0}, {'t': dur, 'zoom': 1.04, 'ease': 'linear'}]}, 'layers': layers, **kw}


def stage_shot(layers, dur=4, bg=PAPER, pos0=(0, 2.2, 11), pos1=(0.8, 2.0, 9), target=(0, 1.2, 0), **kw):
    return {'id': 'demo', 'world': 'stage', 't0': 0, 't1': dur, 'bg': bg, 'fog': {'color': bg, 'near': 40, 'far': 200},
            'camera': {'keys': [{'t': 0, 'pos': list(pos0), 'target': list(target), 'fov': 40}, {'t': dur, 'pos': list(pos1), 'target': list(target), 'ease': 'linear'}]}, 'layers': layers, **kw}


def K(*pairs):
    return [list(p) for p in pairs]


# ── componentes ─────────────────────────────────────────────────────────
LAYERS = [
    ('image', 'Imagen de pantalla', 'Foto o lámina a pantalla completa (cover) o con medida, con Ken Burns, tinta, grano y parpadeo de archivo.',
     {'image': P('string', '', 'clave en scene.assets'), 'fit': P('string', 'cover', 'cover | contain | none (usa w/h); cover llena también el vertical'),
      'kb': P('keys', '[[t,[zoom,dx,dy,zoomY?]]]', 'Ken Burns: zoom y desplazamiento de la textura; zoomY recorta una franja sin deformar'),
      'gray': P('number', 0, '0 color .. 1 blanco y negro'), 'brightness': P('number', 1, 'brillo'), 'contrast': P('number', 1, 'contraste'),
      'ink': P('number', 0, 'tinta: umbral duro tipo serigrafía'), 'flicker': P('number', 0, 'parpadeo de proyector')},
     lambda: scene('layers-image', [screen_shot([{'type': 'image', 'image': 'arc-tanks', 'fit': 'cover', 'gray': 1, 'flicker': 0.3, 'kb': K((0, [1.05, 0, 0]), (4, [1.2, 0.03, 0.01], 'linear'))}])], ['arc-tanks'], look='archive')),
    ('sprite', 'Recorte (sprite)', 'Imagen con alfa (maqueta, figura, avión) con pivote, borde difuminado y tinte; en cualquier mundo.',
     {'image': P('string', '', 'clave en scene.assets'), 'w': P('number', 2, 'ancho (px en screen, unidades en 3D)'), 'h': P('number', 'w / proporción', 'alto'),
      'pivot': P('string', 'bottom', 'bottom | center | top | left | right'), 'feather': P('number', 0, 'borde suave'), 'gray': P('number', 0, 'blanco y negro'),
      'tint': P('color', '', 'tinte'), 'tintAmount': P('number', 0, 'fuerza del tinte'), 'kb': P('keys', '', 'Ken Burns de la textura')},
     lambda: scene('layers-sprite', [screen_shot([{'type': 'sprite', 'image': 'cut-reichstag', 'w': 1500, 'at': [0, -470, 2], 'pivot': 'bottom', 'gray': 1,
                                                   'in': {'at': 0.3, 'dur': 0.6, 'ease': 'expoOut', 'from': {'offset': [0, -200, 0], 'opacity': 0}}}])], ['cut-reichstag'])),
    ('label', 'Rótulo de texto', 'Texto en canvas: una o varias líneas, fondo, trazo, sombra, desgaste y revelado por tecleo o barrido.',
     {'text': P('string', '', 'texto'), 'lines': P('array', '', '[{text,font,size,color}] para varias líneas'), 'texts': P('array', '', '[[t, texto]] contador que cambia'),
      'font': P('string', 'display', 'display | heavy | slab | stencil | type | hand | caption | condensed'), 'size': P('number', 96, 'px'), 'color': P('color', WHITE, ''),
      'bg': P('color', '', 'placa de fondo'), 'pad': P('array', '[16,6]', 'relleno de la placa'), 'height': P('number', 'auto', 'alto en unidades 3D'),
      'distress': P('number', 0, 'desgaste de imprenta'), 'reveal': P('string', '', "'type' teclea | 'wipe' barre (usa progress)"), 'progress': P('keys', 1, 'avance del revelado'),
      'tracking': P('number', 0, 'espaciado'), 'shadow': P('object', '', '{color,blur,y}')},
     lambda: scene('layers-label', [screen_shot([{'type': 'label', 'text': 'OPERATION TYPHOON', 'font': 'display', 'size': 110, 'color': INK, 'at': [0, 40, 2], 'reveal': 'type', 'progress': K((0.2, 0), (1.4, 1, 'linear'))},
                                                 {'type': 'label', 'text': 'OCTOBER 2nd 1941', 'font': 'display', 'size': 50, 'color': RED, 'at': [0, -60, 2], 'tracking': 0.1, 'in': {'at': 1.5, 'dur': 0.4, 'from': {'opacity': 0}}}])])),
    ('tag', 'Ficha (tag)', 'Pila de placas de texto (fecha, operación, batalla, frente, puntero, estarcido) con puntero opcional. Las recetas traen plantillas listas.',
     {'rows': P('array', '', '[{text,size,bg,color,font,pad}] de arriba abajo'), 'pointer': P('object|string', '', 'triángulo bajo la ficha'), 'height': P('number', 1.6, 'alto total'),
      'pivot': P('string', 'bottom', 'punto de apoyo')},
     lambda: scene('layers-tag', [screen_shot([{'type': 'tag', 'rows': [{'text': 'JUNE 22nd 1941', 'size': 26, 'bg': PLATE, 'pad': [12, 2]}, {'text': 'OPERATION', 'size': 30, 'bg': RED, 'pad': [12, 2]}, {'text': 'BARBAROSSA', 'size': 46, 'bg': RED, 'pad': [12, 2]}],
                                               'pointer': {'size': 14}, 'height': 420, 'at': [0, -180, 2], 'in': {'at': 0.3, 'dur': 0.35, 'ease': 'backOut', 'from': {'scale': 0}}}])])),
    ('panel', 'Panel de archivo', 'Foto enmarcada que se levanta del suelo (in.from.tilt -90), con coordenadas y ficha de batalla; parpadeo de proyector.',
     {'image': P('string', '', 'foto'), 'w': P('number', 5.2, 'ancho'), 'lift': P('number', 0, 'altura sobre el suelo'), 'border': P('number', 0.02, 'marco'),
      'coords': P('string', '', 'texto de coordenadas en el borde'), 'tag': P('object', '', 'ficha pegada: rows + pos [x,y] + height'), 'flicker': P('number', 0, ''), 'kb': P('keys', '', 'Ken Burns')},
     lambda: scene('layers-panel', [stage_shot([{'type': 'panel', 'image': 'arc-orator', 'w': 4.2, 'at': [0, 0, 0], 'coords': "53°54'N  27°34'E", 'flicker': 0.3,
                                                 'tag': {'rows': [{'text': 'BATTLE of MINSK', 'size': 30, 'bg': RED, 'pad': [10, 2]}, {'text': 'JUNE 22nd', 'size': 34, 'bg': PLATE}, {'text': '1941', 'size': 58, 'bg': PLATE}], 'pos': [-0.36, -0.12], 'height': 0.42, 'in': {'at': 0.9, 'dur': 0.3}},
                                                 'in': {'at': 0.2, 'dur': 0.7, 'ease': 'backOut', 'from': {'tilt': -90}}}], pos0=(0, 1.6, 6.5), pos1=(0.5, 1.5, 5.5), target=(0, 1.4, 0))], ['arc-orator'])),
    ('backdrop', 'Telón de maqueta', 'Lámina pintada que cubre la vista detrás de los objetos 3D (maqueta de nieve, ciudad, tren), con Ken Burns.',
     {'image': P('string', '', 'lámina'), 'kb': P('keys', '', 'Ken Burns'), 'mode': P('string', 'camera', "'camera' cubre la vista | 'world' telón fijo"), 'gray': P('number', 0, '')},
     lambda: scene('layers-backdrop', [stage_shot([{'type': 'backdrop', 'image': 'dio-moscow', 'kb': K((0, [1.05, 0, 0]), (4, [1.16, 0.02, 0], 'linear'))}])], ['dio-moscow'])),
    ('title3d', 'Título 3D', 'Letras extruidas con bisel y desgaste que se levantan una a una (GERMANY, SEELOW, BERLIN).',
     {'text': P('string', '', ''), 'size': P('number', 1.5, 'alto de letra'), 'depth': P('number', '0.25·size', 'grosor'), 'color': P('color', RED, ''), 'sideColor': P('color', 'oscuro', 'cantos'),
      'font': P('string', 'display', 'tipografía 3D (typeface)'), 'letters': P('object', '', '{at, stagger, dur, ease, from:{tilt,y}} entrada letra a letra'), 'grunge': P('number', 0.5, 'desgaste')},
     lambda: scene('layers-title3d', [stage_shot([{'type': 'title3d', 'text': 'SEELOW', 'size': 1.6, 'at': [0, 0, 0], 'color': RED, 'depth': 0.3, 'letters': {'at': 0.2, 'stagger': 0.08, 'dur': 0.55, 'ease': 'backOut', 'from': {'tilt': -85, 'y': -0.5}}, 'face': 'yaw'}], pos0=(0, 2.4, 9), pos1=(1.2, 1.6, 7.5), target=(0, 0.8, 0))])),
    ('roundel', 'Emblema circular', 'Disco con emblema (cruz, hoz y martillo) que marca un bando en el mapa o la maqueta.',
     {'radius': P('number', 1.6, 'radio'), 'fill': P('color', WHITE, 'disco'), 'emblem': P('string', 'balkenkreuz', 'presets/emblems.json'), 'emblemColor': P('color', INK, ''),
      'emblemSize': P('number', 0.68, 'proporción del emblema'), 'ring': P('color', '', 'aro'), 'distress': P('number', 0, '')},
     lambda: scene('layers-roundel', [stage_shot([{'type': 'roundel', 'at': [-1.6, 1.4, 0], 'tilt': 0, 'size': 2.2, 'fill': '#ece9e2', 'emblem': 'balkenkreuz', 'emblemColor': INK, 'in': {'at': 0.2, 'dur': 0.45, 'ease': 'backOut', 'from': {'scale': 0}}},
                                                  {'type': 'roundel', 'at': [1.6, 1.4, 0], 'tilt': 0, 'size': 2.2, 'fill': '#1b1b1b', 'emblem': 'hammer-sickle', 'emblemColor': '#ece8e0', 'in': {'at': 0.5, 'dur': 0.45, 'ease': 'backOut', 'from': {'scale': 0}}}])])),
    ('flag', 'Bandera de tela', 'Bandera que ondea (diseño en JSON: fondo, disco, emblema) con mástil opcional.',
     {'design': P('object', '', '{bg, disc, discSize, emblem, emblemPos, emblemSize, emblemColor}'), 'w': P('number', 1, 'ancho'), 'wave': P('number', 0.12, 'amplitud'),
      'speed': P('number', 1, 'velocidad'), 'pole': P('number|bool', '', 'altura del mástil'), 'phase': P('number', 0, 'desfase')},
     lambda: scene('layers-flag', [stage_shot([{'type': 'flag', 'at': [-1.8, 0.4, 0], 'w': 2.4, 'pole': 3.2, 'design': {'bg': '#b0141a', 'emblem': 'star-hammer-sickle', 'emblemPos': [0.22, 0.3], 'emblemSize': 0.36, 'emblemColor': '#e2b84a'}},
                                               {'type': 'flag', 'at': [1.8, 0.4, 0], 'w': 2.4, 'pole': 3.2, 'phase': 1.3, 'design': {'bg': '#b0141a', 'disc': '#ece9e2', 'discSize': 0.3, 'emblem': 'iron-cross', 'emblemSize': 0.42, 'emblemColor': '#111111'}}])])),
    ('arrow', 'Flecha de avance', 'Cinta que crece por una ruta (relleno, rieles dorados, punta, trazo, contorno); en globo sigue la curvatura.',
     {'path': P('array', '', 'puntos: [lon,lat] en globo, [x,z] o [x,y,z] en maqueta, [x,y] px en screen'), 'width': P('number', '60 px | 1', 'ancho'),
      'head': P('object', '{len,width}', 'punta'), 'fill': P('color', RED, 'relleno'), 'rail': P('color', GOLD, 'rieles'), 'railWidth': P('number', 0.13, 'grosor de rieles (0..0.5)'),
      'style': P('string', '', "'solid' sin rieles"), 'outline': P('bool', False, 'solo el contorno (rieles)'), 'dash': P('number', 0, 'rayado'), 'flow': P('number', 0, 'velocidad del rayado'),
      'progress': P('keys', 1, 'avance 0..1 (animable)')},
     lambda: scene('layers-arrow', [screen_shot([{'type': 'arrow', 'path': [[-700, -200], [-100, -80], [600, 160]], 'width': 120, 'head': {'len': 170, 'width': 300}, 'fill': RED, 'rail': GOLD, 'at': [0, 0, 2], 'progress': K((0.2, 0), (1.4, 1, 'expoOut'))},
                                                 {'type': 'arrow', 'path': [[-700, 260], [500, 300]], 'width': 90, 'head': {'len': 120, 'width': 210}, 'outline': True, 'fill': INK, 'rail': INK, 'railWidth': 0.14, 'at': [0, 0, 3], 'progress': K((0.8, 0), (1.8, 1, 'out'))}])])),
    ('front', 'Línea de frente', 'Chevrones negros que aparecen en orden a lo largo de una ruta.',
     {'path': P('array', '', 'ruta'), 'spacing': P('number', '0.6 | 40 px', 'separación'), 'size': P('number', '0.55·spacing', 'tamaño'), 'color': P('color', INK, ''), 'progress': P('keys', 1, 'avance')},
     lambda: scene('layers-front', [screen_shot([{'type': 'front', 'path': [[-800, -260], [-300, 0], [200, 120], [800, 300]], 'spacing': 46, 'at': [0, 0, 2], 'progress': K((0.2, 0), (2.4, 1, 'linear'))}])])),
    ('territory', 'Territorio ocupado', 'Mancha de tinta roja que se extiende desde un origen sobre países (Natural Earth) y polígonos propios; solo en el globo.',
     {'countries': P('array', '[]', 'nombres de países'), 'polygons': P('array', '[]', '[[lon,lat],…] propios'), 'holes': P('array', '[]', 'huecos'), 'origin': P('array', '', 'desde dónde crece'),
      'progress': P('keys', 1, 'crecimiento 0..1'), 'color': P('color', '#8f171a', ''), 'alpha': P('number', 0.92, ''), 'rough': P('number', 0.35, 'borde de tinta'), 'clip': P('array', '', 'recorte [lon0,lat0,lon1,lat1]')},
     None),
    ('smoke', 'Humo', 'Bocanadas de humo deterministas (preset smoke | dark), en ráfagas o caudal.',
     {'preset': P('string', 'smoke', 'smoke | dark | embers'), 'bursts': P('array', '', '[{at,n,spread,window}]'), 'rate': P('number', 0, 'partículas por segundo (con from/to)'),
      'dir': P('array', '', 'velocidad fija (estelas)'), 'style': P('object', '', '{color, shade, size, grow, life, rise, speed, spread, stretch, opacity}'), 'seed': P('number', 7, '')},
     lambda: scene('layers-smoke', [stage_shot([{'type': 'smoke', 'preset': 'dark', 'at': [-1.5, 0, 0], 'bursts': [{'at': 0.1, 'n': 14, 'spread': [0.6, 0.1, 0.6], 'window': 1.5}], 'size': [0.6, 1.4], 'seed': 4},
                                                {'type': 'smoke', 'preset': 'smoke', 'at': [1.5, 0, 0], 'bursts': [{'at': 0.4, 'n': 14, 'spread': [0.6, 0.1, 0.6], 'window': 1.5}], 'size': [0.6, 1.4], 'seed': 9}], bg='#bdbcb8')])),
    ('streaks', 'Estelas de nubes', 'Humo estirado que cruza la pantalla rápido: el vuelo a través de nubes (beat streaks de las recetas).',
     {'dir': P('array', '[-2600,-700,0]', 'px por segundo'), 'rate': P('number', 70, ''), 'style.stretch': P('number', 0.012, 'estiramiento por velocidad'), 'style.opacity': P('number', 0.7, '')},
     lambda: scene('layers-streaks', [screen_shot([{'type': 'image', 'image': 'bg-concrete', 'fit': 'cover', 'gray': 1, 'brightness': 1.15},
                                                   {'type': 'smoke', 'preset': 'smoke', 'at': [500, 120, 5], 'dir': [-2600, -700, 0], 'jitter': 0.25, 'rate': 70, 'from': -0.8, 'to': 4, 'seed': 21,
                                                    'style': {'color': '#8a8a86', 'shade': '#2e2e2c', 'size': [160, 380], 'grow': 0.3, 'life': [0.55, 0.95], 'rise': 0, 'speed': 0, 'spread': [1400, 800, 0], 'stretch': 0.012, 'opacity': 0.7}}])], ['bg-concrete'])),
    ('clouds', 'Nubes', 'Cúmulos fijos para atravesar con la cámara (se desvanecen al acercarse con nearFade).',
     {'count': P('number', 70, ''), 'spread': P('array', '[10,1.5,10]', 'volumen'), 'size': P('array', '[3,7]', ''), 'nearFade': P('number', 0, 'distancia de desvanecido'), 'color': P('color', '#f1f1ef', ''), 'shade': P('color', '#bdbdba', '')},
     lambda: scene('layers-clouds', [stage_shot([{'type': 'clouds', 'at': [0, 0, -6], 'count': 40, 'spread': [10, 1.5, 6], 'size': [1.5, 3.5], 'seed': 3, 'color': '#b9b9b5', 'shade': '#6f6f6c'}], bg='#8f8f8c', pos0=(0, 1, 10), pos1=(0, 1, 3))])),
    ('rockets', 'Cohetes', 'Estelas brillantes en salva (Katiusha) con dirección y ventana de disparo.',
     {'dir': P('array', '[6,3.2,-4]', 'velocidad'), 'count': P('number', 14, ''), 'window': P('number', 1.2, 'duración de la salva'), 'from': P('number', 0, 'inicio')},
     lambda: scene('layers-rockets', [stage_shot([{'type': 'rockets', 'at': [-4, 0.4, 0], 'dir': [9, 4, -6], 'count': 18, 'window': 2.4, 'from': 0.2, 'spread': [2, 0.2, 1], 'seed': 9, 'size': [0.05, 0.08]}], bg='#3a3a38')])),
    ('snow', 'Nieve', 'Copos que caen de forma continua.',
     {'rate': P('number', 60, ''), 'from': P('number', 0, ''), 'to': P('number', '', ''), 'spread': P('array', '[12,3,8]', '')},
     lambda: scene('layers-snow', [stage_shot([{'type': 'snow', 'at': [0, 4, 0], 'rate': 80, 'from': -6, 'to': 4, 'spread': [12, 3, 8], 'seed': 4}], bg='#6d6d6a')])),
    ('shape-rays', 'Abanico de rayos', 'Rayos alternos que giran detrás de un rótulo (shape kind rays).',
     {'kind': P('string', 'rays', ''), 'count': P('number', 18, ''), 'colors': P('array', '[RED, transparente]', ''), 'duty': P('number', 0.35, 'grosor relativo'), 'innerRadius': P('number', 0, '')},
     lambda: scene('layers-shape-rays', [screen_shot([{'type': 'shape', 'kind': 'rays', 'w': 2600, 'h': 2600, 'count': 18, 'colors': [RED, 'rgba(0,0,0,0)'], 'duty': 0.3, 'at': [0, 0, 1], 'roll': K((0, 0), (4, 12, 'linear')),
                                                       'in': {'at': 0.1, 'dur': 0.4, 'ease': 'expoOut', 'from': {'scale': 0.2}}}])])),
    ('shape-crossframe', 'Marco de cruz', 'Cruz con doble filete que enmarca recortes (shape kind crossframe).',
     {'kind': P('string', 'crossframe', ''), 'line': P('number', 0.026, 'grosor'), 'inner': P('color', RED, 'filete interior')},
     lambda: scene('layers-shape-crossframe', [screen_shot([{'type': 'shape', 'kind': 'crossframe', 'w': 900, 'line': 0.026, 'inner': RED, 'at': [0, 0, 2], 'in': {'at': 0.2, 'dur': 0.6, 'ease': 'backOut', 'from': {'scale': 2.6, 'opacity': 0}}}])])),
    ('shape-splat', 'Mancha de sangre', 'Salpicadura con gotas (shape kind splat), crece con scale.',
     {'kind': P('string', 'splat', ''), 'seed': P('number', 1, 'forma'), 'color': P('color', '#6e0b0e', '')},
     lambda: scene('layers-shape-splat', [screen_shot([{'type': 'shape', 'kind': 'splat', 'w': 700, 'seed': 30 + j, 'color': '#6e0b0e', 'at': [(j - 1) * 520, 0, 2], 'scale': K((0.2 + j * 0.2, 0.05), (1.6 + j * 0.2, 0.9, 'out'))} for j in range(3)])])),
    ('shape-emblem', 'Emblema plano', 'Emblema SVG teñido (estrella, hoz y martillo, cruz, corona) como forma.',
     {'kind': P('string', 'emblem', ''), 'emblem': P('string', '', 'presets/emblems.json'), 'color': P('color', RED, '')},
     lambda: scene('layers-shape-emblem', [screen_shot([{'type': 'shape', 'kind': 'emblem', 'emblem': e, 'color': c, 'w': 320, 'at': [(i - 1.5) * 380, 0, 2], 'in': {'at': 0.2 + i * 0.15, 'dur': 0.35, 'ease': 'backOut', 'from': {'scale': 0}}}
                                                         for i, (e, c) in enumerate([('soviet-star', RED), ('hammer-sickle', RED), ('balkenkreuz', INK), ('wreath', GOLD)])])])),
    ('shape-streets', 'Plano de calles', 'Papel con calles y río (shape kind streets) para el plano de ciudad.',
     {'kind': P('string', 'streets', ''), 'blocks': P('number', 26, 'densidad'), 'line': P('number', 1, 'grosor'), 'res': P('number', 1024, 'resolución del lienzo'), 'river': P('color', '#4f4e4b', '')},
     lambda: scene('layers-shape-streets', [screen_shot([{'type': 'shape', 'kind': 'streets', 'w': 2400, 'h': 1400, 'res': 4096, 'blocks': 64, 'line': 3.5, 'bg': '#86847f', 'color': '#c9c6bf', 'river': '#6a6965', 'at': [0, 0, 0], 'distress': 0.45}],
                                                        camera={'keys': [{'t': 0, 'zoom': 1.0, 'pitch': 0}, {'t': 4, 'zoom': 1.4, 'pitch': -30, 'rot': 8, 'ease': 'in'}]})])),
    ('bars', 'Barras diagonales', 'Franjas rojo y negro que barren en diagonal (fondo de SEELOW / MOVING THROUGH BERLIN).',
     {'count': P('number', 6, ''), 'angle': P('number', 24, 'grados'), 'thickness': P('number', 130, 'px'), 'colors': P('array', '[RED,#0e0e0e,#2b2b2b]', ''), 'stagger': P('number', 0.12, ''),
      'inAt': P('number', 0, ''), 'dur': P('number', 0.35, '')},
     lambda: scene('layers-bars', [screen_shot([{'type': 'bars', 'count': 6, 'angle': 24, 'inAt': 0.2, 'dur': 0.35, 'thickness': 130, 'colors': [RED, '#0e0e0e', '#2b2b2b'], 'stagger': 0.12, 'seed': 4}])])),
    ('city', 'Ciudad low-poly', 'Manzanas procedurales con ventanas, ruinas y estandartes rojos; vista cenital o rasante por la calle.',
     {'size': P('array', '[60,60]', 'extensión'), 'block': P('number', 6, 'manzana'), 'street': P('number', 1.6, 'ancho de calle'), 'heights': P('array', '[0.8,3.2]', ''),
      'density': P('number', 0.9, ''), 'ruin': P('number', 0.15, ''), 'banners': P('number', 0.05, 'probabilidad de estandarte'), 'windows': P('number', 0.55, 'oscuridad de ventanas'),
      'color': P('color', '#ecebe7', ''), 'ground': P('color', '#cfcdc7', ''), 'landmarks': P('array', '', '[{at:[x,z], size:[w,h,d]}]')},
     lambda: scene('layers-city', [stage_shot([{'type': 'city', 'size': [60, 60], 'block': 6, 'street': 4, 'heights': [2, 6], 'density': 0.95, 'ruin': 0.2, 'banners': 0.05, 'seed': 11, 'color': '#bdbcb8', 'ground': '#bcbbb7'}],
                                              bg='#b5b5b1', pos0=(3, 30, 26), pos1=(3, 2, 16), target=(3, 1, 0))])),
]

CAMERAS = [
    ('globe', 'Cámara de globo', 'Órbita geográfica: lon, lat, dist (o logDist), tilt (0 cenital .. 90 rasante), heading, roll, fov, oy/ox (desplaza el encuadre), clouds, dim; keys con ease o spline.', 'three-years'),
    ('stage', 'Cámara de maqueta', 'Posición y objetivo (pos, target) en unidades de la maqueta; roll, fov, shake.', 'street-assault'),
    ('screen', 'Cámara de pantalla', 'Plano de diseño 1920x1080: zoom, x, y, rot, yaw, pitch (inclina el papel), shake. En vertical muestra un ancho seguro (portraitWidth).', None),
]

TRANSITIONS = [
    ('fog', 'Niebla', 'Nube que tapa y destapa.'), ('fog-quick', 'Niebla rápida', 'Niebla corta.'), ('clouds', 'Nubes rasgadas', 'Atravesar nubes hacia el siguiente plano.'),
    ('blood', 'Sangre', 'Salpicadura roja que cubre.'), ('bars', 'Barras', 'Franjas diagonales rojo/negro.'), ('cloth', 'Tela', 'Barrido de tela roja.'),
    ('flash', 'Destello', 'Blanco de explosión.'), ('dip', 'Fundido', 'Fundido a un color.'), ('whip', 'Barrido', 'Latigazo de cámara.'),
    ('ink', 'Tinta', 'Mancha de tinta que revela.'), ('zoom', 'Zoom', 'Empuje radial.'), ('crossfade', 'Encadenado', 'Mezcla directa.'),
]

LOOKS = [('archive', 'Archivo', 'Blanco y negro con grano, viñeta y rayas de película.'), ('archive-heavy', 'Archivo intenso', 'Más grano y parpadeo.'),
         ('color', 'Color', 'Color apagado para estandartes y telas rojas.'), ('clean', 'Limpio', 'Sin efectos.'), ('sepia', 'Sepia', 'Tono cálido del final.')]

RECIPES = {
    'insignia': ('Apertura con insignia', 'Tela roja ondeando + insignia + nombre; empuje final.'),
    'footage': ('Montaje de archivo', 'Un plano por foto con cortes secos, Ken Burns, cámara en mano y capas extra por clip.'),
    'stencil_collage': ('Collage de estarcido', 'Palabras en placas (PUSH TOWARDS REICHSTAG) sobre maqueta de papel.'),
    'emblem_stamp': ('Sello del año', 'Año con águila y emblema (1945 / NAZI GERMANY).'),
    'cutout_collage': ('Recortes OLD / YOUNG / WEAK', 'Recortes con abanico rojo → marco de cruz → manchas de sangre.'),
    'banner': ('Estandarte y tren', 'Estandarte rojo con rayos dorados + tren en franja + cifra.'),
    'bars_title': ('Barras con palabra', 'Barras diagonales sobre archivo con palabra grande.'),
    'sunburst_title': ('Rótulo con rayos', 'Abanico de rayos detrás de un rótulo de varias líneas sobre archivo.'),
    'run_to': ('Flecha hacia objetivo', 'Flecha roja con riel dorado y rótulo sobre la maqueta de papel.'),
    'photo_cards': ('Tarjetas de fotos', 'Fotos con coordenadas y flechas de contorno en paneo lateral.'),
    'diary': ('Diario de campaña', 'Cuaderno con título manuscrito.'),
    'city_plan': ('Plano de calles', 'Papel de calles que se inclina y acerca.'),
    'finale': ('Final', 'Archivo con empuje lento y fundido.'),
    'screen': ('Composición libre', 'Capas 2D tal cual en tiempos absolutos.'),
    'globe_sequence': ('Secuencia de globo', 'Plano continuo sobre el globo: cámara geográfica + beats (territory, roundel, tag, label, title, panels, arrows, front, flags, tokens, clouds, streaks, sprite, hud, counter, rays, smoke, layers).'),
    'stage_sequence': ('Secuencia de maqueta', 'Telones + cámara 3D + beats (title, panels, flags, tags, label, rockets, snow, sprites, city, arrow, emblem, roundel, hud, streaks, smoke, layers).'),
}


def transition_demo(name):
    a = screen_shot([{'type': 'image', 'image': 'arc-tanks', 'fit': 'cover', 'gray': 1}], dur=1.8)
    b = screen_shot([{'type': 'image', 'image': 'arc-ruins', 'fit': 'cover', 'gray': 1}], dur=1.8)
    a['id'], b['id'] = 'a', 'b'; b['t0'], b['t1'] = 1.8, 3.6; b['in'] = {'preset': name}
    return scene(f'transitions-{name}', [a, b], ['arc-tanks', 'arc-ruins'], look='archive')


def look_demo(name):
    s = screen_shot([{'type': 'image', 'image': 'arc-snow-village', 'fit': 'cover', 'kb': K((0, [1.05, 0, 0]), (4, [1.15, 0.02, 0], 'linear'))}])
    return scene(f'finish-{name}', [s], ['arc-snow-village'], look=name)


def first_shot(scene_json, scene_id):
    for sh in scene_json['shots']:
        if sh['id'] == scene_id or sh['id'].startswith(scene_id + '-'):
            return sh['id']
    return None


def build(project, prefix, defs_dir=None):
    story = json.loads((project / 'assets/story.json').read_text())
    main = json.loads((project / 'assets/scene.json').read_text())
    demos_dir = ENGINE / 'showcase/demos'; demos_dir.mkdir(parents=True, exist_ok=True)
    for f in demos_dir.glob('*.json'): f.unlink()
    main_rel = '../assets/scene.json'
    entries = []

    def add(eid, label, kind, family, summary, params, demo=None, shot=None, tags=()):
        e = {'id': eid, 'name': eid, 'label': label, 'kind': kind, 'summary': summary, 'family': family, 'section': 'components', 'tags': list(tags), 'params': params}
        if demo is not None:
            path = demos_dir / f"{eid.replace('.', '-')}.json"; path.write_text(json.dumps(demo, ensure_ascii=False, separators=(',', ':')))
            e['example'] = {'scene': f'showcase/demos/{path.name}'}
        elif shot:
            e['example'] = {'scene': main_rel, 'shot': shot}
        entries.append(e)

    for name, label, summary, params, demo in LAYERS:
        sid = first_shot(main, 'barbarossa') if name == 'territory' else None
        add(f'layers.{name}', label, 'component', 'layers', summary, merge(COMMON, params), demo() if demo else None, sid, ('capa',))
    for name, label, summary, sid in CAMERAS:
        demo = None
        if name == 'screen':
            demo = scene('camera-screen', [screen_shot([{'type': 'image', 'image': 'bg-concrete', 'fit': 'cover', 'gray': 1}, {'type': 'sprite', 'image': 'cut-reichstag', 'w': 1500, 'at': [0, -460, 2], 'gray': 1}],
                                                       camera={'keys': [{'t': 0, 'zoom': 1.0, 'x': -200, 'yaw': -12}, {'t': 4, 'zoom': 1.2, 'x': 200, 'yaw': 12, 'ease': 'inOut'}], 'shake': [{'at': 0, 'amp': 1, 'dur': 4, 'freq': 3}]})],
                         ['bg-concrete', 'cut-reichstag'])
        add(f'camera.{name}', label, 'component', 'camera', summary, {'keys': P('array', '', '[{t, ...propiedades, ease}]'), 'spline': P('bool', False, 'interpolación suave'), 'shake': P('array', '', '[{at, amp, dur, freq}]')},
            demo, first_shot(main, sid) if sid else None, ('cámara',))
    for name, label, summary in TRANSITIONS:
        add(f'transitions.{name}', label, 'component', 'transitions', summary + " Se pide en el plano entrante: in: {preset, dur, align, color, color2}.",
            {'preset': P('string', name, ''), 'dur': P('number', 'del preset', 's'), 'align': P('number', 0.5, '0 empieza en el corte .. 1 termina en el corte'), 'color': P('color', '', ''), 'color2': P('color', '', '')},
            transition_demo(name), tags=('transición',))
    for name, label, summary in LOOKS:
        add(f'finish.{name}', label, 'component', 'finish', summary + ' finish: {look} en la escena o en un plano.',
            {'look': P('string', name, 'presets/looks.json'), 'grain': P('number', '', ''), 'vignette': P('number', '', ''), 'desat': P('number', '', ''), 'tintAmount': P('number', '', '')},
            look_demo(name), tags=('acabado',))
    used = {}
    for sc in story['scenes']: used.setdefault(sc['recipe'], sc['id'])
    for name, (label, summary) in RECIPES.items():
        sid = used.get(name)
        add(f'recipes.{name}', label, 'component', 'recipes', summary + ' Se usa en story.json: {recipe, t0, t1, in, data}.', {'data': P('object', '', 'ver BIBLIOTECA.md')},
            None, first_shot(main, sid) if sid else None, ('receta',))
    for sc in story['scenes']:
        sid = first_shot(main, sc['id'])
        add(f"sets.{sc['id']}", sc.get('label') or sc['id'], 'set', 'sets', f"Plano del video demo ({sc['t0']:.2f}–{sc['t1']:.2f} s), receta {sc['recipe']}.", {}, None, sid, ('plano', 'frontline-briefing'))

    groups = [{'id': 'layers', 'label': 'Capas', 'families': ['layers']}, {'id': 'camera', 'label': 'Cámaras', 'families': ['camera']},
              {'id': 'transitions', 'label': 'Transiciones', 'families': ['transitions']}, {'id': 'finish', 'label': 'Acabados', 'families': ['finish']},
              {'id': 'recipes', 'label': 'Recetas (escenas completas)', 'families': ['recipes']}, {'id': 'sets', 'label': 'Planos del video demo', 'families': ['sets']}]
    comp = {'engine': 'frontline', 'design': 'frontline-briefing', 'groups': groups, 'entries': entries}
    (ENGINE / 'showcase/components.json').write_text(json.dumps(comp, ensure_ascii=False, indent=1))

    def public(e):
        e = json.loads(json.dumps(e))
        ex = e.get('example', {})
        if ex.get('scene', '').startswith('showcase/'): ex['scene'] = f"{prefix}/_engine/{ex['scene']}"
        elif ex.get('scene') == main_rel: ex['scene'] = f'{prefix}/assets/scene.json'
        e['preview_url'] = f"{prefix}/_engine/showcase.html?only={e['id']}&aspect=16x9"; e['preview_kind'] = 'iframe'
        return e

    catalog = {'design_id': 'frontline-briefing', 'schema_version': 1, 'entries': [public(e) for e in entries], 'groups': groups}
    (ENGINE / 'catalog.json').write_text(json.dumps({**catalog, 'revision': None}, ensure_ascii=False, indent=1))
    print(f'{len(entries)} entradas, {len(list(demos_dir.glob("*.json")))} demos')
    if defs_dir:
        defs_dir = Path(defs_dir); defs_dir.mkdir(parents=True, exist_ok=True)
        body = json.dumps(catalog['entries'], ensure_ascii=False, sort_keys=True).encode()
        revision = hashlib.sha256(body).hexdigest()
        catalog = {'design_id': catalog['design_id'], 'schema_version': 1, 'revision': revision, 'entries': catalog['entries'], 'groups': groups}
        info = json.loads((project / 'info.json').read_text())
        design = {
            'id': 'frontline-briefing', 'name': 'Frontline', 'category': 'node_visual', 'category_path': 'node_visual', 'state': 'produccion',
            'engine_id': 'node_visual/frontline-briefing/_engine', 'engine_root': 'node_visual/frontline-briefing/_engine', 'legacy_engine_roots': [], 'episodes': [],
            'description': 'Documental bélico de mapas: globo 3D con tinta roja, fichas y flechas, maquetas, archivo y rótulos de cartel. Todo en JSON.',
            'preview_url': f'{prefix}/_engine/showcase.html', 'family': 'frontline-briefing', 'revision': revision, 'schema_version': 1, 'package_version': 1,
            'agent_scene_schema': 'frontline-story-v1',
            'production_template': {'folder': 'node_visual/frontline-briefing', 'demo': True, 'origin_folder': 'node_visual', 'project_id': 'frontline-briefing',
                                    'title': info['title'], 'preview_url': f'{prefix}/index.html'},
            'legacy_revisions': [],
        }
        (defs_dir / 'catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=1))
        (defs_dir / 'design.json').write_text(json.dumps(design, ensure_ascii=False, indent=1))
        (ENGINE / 'catalog.json').write_text(json.dumps({**catalog, 'entries': [dict(e) for e in catalog['entries']]}, ensure_ascii=False, indent=1))
        print('definiciones →', defs_dir, revision[:12])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default=str(ENGINE.parent))
    ap.add_argument('--public-prefix', default='/api/v1/explainer/files/bundled/node_visual/frontline-briefing')
    ap.add_argument('--definitions')
    a = ap.parse_args()
    build(Path(a.project), a.public_prefix.rstrip('/'), a.definitions)

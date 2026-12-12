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
from copy import deepcopy
import hashlib
import json
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
RED, GOLD, WHITE, INK, PLATE = '#a3191b', '#d6b25e', '#f2efe8', '#151515', 'rgba(38,38,38,0.62)'
PAPER = '#efeee9'          # fondo liso de las demos
ART = '../../../assets/art/'
STREET_STORY = ENGINE / 'showcase/street-maps.story.json'
BERLIN_GLOBE = ENGINE / 'showcase/berlin-globe.scene.json'


def _write_replace(path, text):
    """Escribe por renombrado atómico: sirve aunque el archivo anterior sea de otro usuario del directorio."""
    import os, tempfile
    fd, tmp = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        fh.write(text)
    os.chmod(tmp, 0o664)
    os.replace(tmp, path)


def P(type_, default, summary):
    return {'type': type_, 'default': default, 'summary': summary}


STREET_PARAMS = {
    'streetMap': P('object', None, 'Mapa preparado. src: imagen relativa a scene.json o engine:. era: current o historical. attribution: crédito de la fuente. creditPlacement: credits o map. year: entero obligatorio solo para historical.'),
    'darkness': P('number', 0.65, 'Opacidad de la capa oscura. Entre 0 y 1.'),
    'res': P('number', 4096, 'Resolución máxima de la textura en píxeles.'),
}


def streets_demo():
    sys.path.insert(0, str(ENGINE / 'kit'))
    from build_scene import build as compile_story
    raw, problems = compile_story(json.loads(STREET_STORY.read_text()), STREET_STORY.parent)
    if problems:
        raise ValueError('; '.join(problems))
    return raw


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
    ('flag', 'Bandera de tela',
     'Tela con pliegues y viento de 7 m/s por defecto. Elige el país con flag: eeuu, urss o alemania-demo. Usa design.image para otro país o combina colores, franjas y logo para un diseño propio.',
     {'flag': P('string', '', 'ID del catálogo compartido: eeuu (Estados Unidos), urss o alemania-demo (variante estilizada). En story.json pon flag en el beat flags o en un elemento de items. En scene.json ponlo en la capa type: flag.'),
      'design': P('object', '{bg, image, stripes, logo}', 'Usa un diseño propio o combínalo con flag para sobrescribir campos de ese país en esta instancia. Los guiones con side y sides.<bando>.flag siguen disponibles.'),
      'design.image': P('string', '', 'PNG o SVG de la bandera completa, guardado como recurso del proyecto. Ajusta w/h a la proporción original.'),
      'design.bg': P('color', '#b0141a', 'Color del fondo cuando no usas una bandera completa.'),
      'design.stripes': P('array', '', 'Lista de colores en orden; stripeDirection: horizontal (arriba a abajo) o vertical (izquierda a derecha).'),
      'design.logo': P('string', '', 'PNG transparente o SVG del logo. Conserva sus colores salvo que indiques logoColor.'),
      'design.logoPos': P('array', [0.5, 0.5], 'Centro del logo [x, y] de 0 a 1, desde la esquina superior izquierda.'),
      'design.logoSize': P('number', 0.42, 'Lado mayor del logo como fracción de la altura de la tela; conserva su proporción.'),
      'design.logoColor': P('color', '', 'Tinte opcional del logo.'),
      'design.disc': P('color', '', 'Disco opcional detrás del emblema o logo; ajusta discSize y discPos.'),
      'design.emblem': P('string', '', 'ID en presets/emblems.json; admite emblemColor, emblemSize y emblemPos.'),
      'w': P('number', 1.5, 'Ancho de la tela: unidades del mundo o píxeles en screen.'),
      'h': P('number', 'del país o 0.66 × w', 'Alto de la tela. Usa h = w / proporción de la imagen para no deformar un diseño propio.'),
      'windMps': P('number', 7, 'Viento de 5 a 10 m/s. Los pliegues se reproducen en bucle y se repiten al volver al mismo instante.'),
      'pole': P('number|bool', '2.6 × h', 'Altura del mástil; 0 o false para ocultarlo.'),
      'poleColor': P('color', '#171819', 'Color del mástil.'),
      'wave': P('number', 0.12, 'Cantidad de deformación; 0 deja la tela plana.'),
      'speed': P('number', 5, 'Ritmo de reproducción heredado: 5 es normal, 0 congela. El viento se cambia en windMps.'),
      'phase': P('number', 0, 'Desfase en segundos para que varias banderas no se muevan a la vez.')},
     lambda: scene('layers-flag', [stage_shot([
         {'type': 'flag', 'flag': 'urss', 'at': [-3, 0, 0], 'w': 2.5, 'h': 1.5, 'pole': 2.8},
         {'type': 'flag', 'flag': 'eeuu', 'at': [0.6, 0, 0], 'w': 2.2, 'pole': 2.55, 'phase': 1.3},
     ], pos0=(0, 2.6, 11.5), pos1=(0.6, 2.2, 11), target=(0, 1.45, 0))])),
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
    ('shape-streets', 'Plano de calles', 'Mapa urbano reutilizable. La muestra recorre Berlín y París con cartografía actual y sombra al 65 %.',
     {'kind': P('string', 'streets', ''), **STREET_PARAMS, 'blocks': P('number', 26, 'Densidad del trazado ilustrativo cuando se omite streetMap.'), 'line': P('number', 1, 'Grosor del trazado ilustrativo.'), 'river': P('color', '#4f4e4b', 'Color del río en el trazado ilustrativo.')},
     streets_demo),
    ('bars', 'Barras diagonales', 'Franjas diagonales unidas al 75 % de opacidad (fondo de SEELOW / MOVING THROUGH BERLIN).',
     {'opacity': P('number', 0.75, 'opacidad conjunta de las franjas'), 'count': P('number', 6, ''), 'angle': P('number', 24, 'grados'), 'thickness': P('number', 130, 'px'), 'colors': P('array', '[RED,#0e0e0e,#2b2b2b]', ''), 'stagger': P('number', 0.12, ''),
      'inAt': P('number', 0, ''), 'dur': P('number', 0.35, '')},
     lambda: scene('layers-bars', [screen_shot([{'type': 'bars', 'count': 6, 'angle': 24, 'inAt': 0.2, 'dur': 0.35, 'thickness': 130, 'colors': [RED, '#0e0e0e', '#2b2b2b'], 'stagger': 0.12, 'seed': 4}])])),
    ('city', 'Ciudad low-poly', 'Manzanas procedurales con ventanas, ruinas y estandartes rojos; vista cenital o rasante por la calle.',
     {'size': P('array', '[60,60]', 'extensión'), 'block': P('number', 6, 'manzana'), 'street': P('number', 1.6, 'ancho de calle'), 'heights': P('array', '[0.8,3.2]', ''),
      'density': P('number', 0.9, ''), 'ruin': P('number', 0.15, ''), 'banners': P('number', 0.05, 'probabilidad de estandarte'), 'windows': P('number', 0.55, 'oscuridad de ventanas'),
      'color': P('color', '#ecebe7', ''), 'ground': P('color', '#cfcdc7', ''), 'landmarks': P('array', '', '[{at:[x,z], size:[w,h,d]}]')},
     lambda: scene('layers-city', [stage_shot([{'type': 'city', 'size': [60, 60], 'block': 6, 'street': 4, 'heights': [2, 6], 'density': 0.95, 'ruin': 0.2, 'banners': 0.05, 'seed': 11, 'color': '#bdbcb8', 'ground': '#bcbbb7'}],
                                              bg='#b5b5b1', pos0=(3, 30, 26), pos1=(3, 2, 16), target=(3, 1, 0))])),
]

import extra_sets  # noqa: E402  componentes y escenarios de la réplica Japan 1941
LAYERS += extra_sets.layers(P, scene, screen_shot, stage_shot, K)

CAMERAS = [
    ('globe', 'Cámara de globo', 'Órbita geográfica: lon, lat, dist (o logDist), tilt (0 cenital .. 90 rasante), heading, roll, fov, oy/ox (desplaza el encuadre), clouds, dim; keys con ease o spline.', 'three-years'),
    ('stage', 'Cámara de maqueta', 'Posición y objetivo (pos, target) en unidades de la maqueta; roll, fov, shake.', 'street-assault'),
    ('screen', 'Cámara de pantalla', 'Plano de diseño 1920x1080: zoom, x, y, rot, yaw, pitch (inclina el papel), shake. En vertical muestra un ancho seguro (portraitWidth).', None),
]

TRANSITIONS = [
    ('fog', 'Niebla', 'Nube que tapa y destapa.'), ('fog-quick', 'Niebla rápida', 'Niebla corta.'), ('clouds', 'Nubes rasgadas', 'Atravesar nubes hacia el siguiente plano.'),
    ('blood', 'Sangre', 'Salpicadura roja que cubre.'), ('bars', 'Barras', 'Franjas diagonales rojo/negro al 75 % de opacidad.'), ('cloth', 'Tela', 'Barrido de tela roja.'),
    ('flash', 'Destello', 'Blanco de explosión.'), ('dip', 'Fundido', 'Fundido a un color.'), ('whip', 'Barrido', 'Latigazo de cámara.'),
    ('ink', 'Tinta', 'Mancha de tinta que revela.'), ('zoom', 'Zoom', 'Empuje radial.'), ('crossfade', 'Encadenado', 'Mezcla directa.'),
]

LOOKS = [('archive', 'Archivo', 'Blanco y negro con grano, viñeta y rayas de película.'), ('archive-heavy', 'Archivo intenso', 'Más grano y parpadeo.'),
         ('color', 'Color', 'Color apagado para estandartes y telas rojas.'), ('clean', 'Limpio', 'Sin efectos.'), ('sepia', 'Sepia', 'Tono cálido del final.')]
LOOKS += extra_sets.LOOKS

RECIPES = {
    'insignia': ('Apertura con insignia', 'Tela roja ondeando + insignia + nombre; empuje final.'),
    'footage': ('Montaje de archivo', 'Un plano por foto con cortes secos, Ken Burns, cámara en mano y capas extra por clip.'),
    'stencil_collage': ('Collage de estarcido', 'Palabras en placas (PUSH TOWARDS REICHSTAG) sobre maqueta de papel.'),
    'emblem_stamp': ('Sello del año', 'Año con águila y emblema (1945 / NAZI GERMANY).'),
    'cutout_collage': ('Recortes OLD / YOUNG / WEAK', 'Recortes con abanico rojo → marco de cruz → manchas de sangre.'),
    'banner': ('Estandarte y tren', 'Estandarte rojo con rayos dorados + tren en franja + cifra.'),
    'bars_title': ('Barras con palabra', 'Franjas diagonales unidas sobre archivo con palabra grande.'),
    'sunburst_title': ('Rótulo con rayos', 'Abanico de rayos detrás de un rótulo de varias líneas sobre archivo.'),
    'run_to': ('Flecha hacia objetivo', 'Flecha roja con riel dorado y rótulo sobre la maqueta de papel.'),
    'photo_cards': ('Tarjetas de fotos', 'Fotos con coordenadas y flechas de contorno en paneo lateral.'),
    'diary': ('Diario de campaña', 'Cuaderno con título manuscrito.'),
    'city_plan': ('Plano de calles', 'Inclina y acerca el mapa urbano preparado para la escena.'),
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


def build_set_presets(project, story, main, prefix):
    """Fija los datos locales de los planos que también se ofrecen como recetas."""
    names = ('barbarossa', 'typhoon', 'casualties', 'stalingrad', 'seelow', 'years', 'allied',
             'explosions', 'seelow-top', 'assault-cuts', 'offensive', 'train',
             'archive-1', 'defenses', 'banner', 'target', 'push', 'stamp-1945',
             'old-young-weak', 'street-war', 'berlin-map', 'street-assault',
             'archive-2', 'reichstag-model', 'photo-cards', 'fast-cuts', 'statue-bridge',
             'diary', 'archive-3', 'bars-seelow', 'tank', 'paper-reichstag',
             'insignia', 'bombers', 'bomber-close', 'street-plan', 'archive-dark', 'enter-berlin',
             'archive-4', 'bars-through', 'archive-5', 'interior', 'hitler-dead', 'arrow-down',
             'run-to', 'archive-6', 'victory')
    sys.path.insert(0, str(ENGINE / 'kit'))
    from recipes import KEYED, shift_keys, shift_layer
    # El story vive en assets/, por lo que art/ se resuelve desde esa carpeta.
    art_path = project / 'assets' / story.get('art', 'art/') / '_art.json'
    art = json.loads(art_path.read_text()) if art_path.exists() else {}
    path = ENGINE / 'presets/set-demos.json'
    presets = json.loads(path.read_text()).get('sets', {}) if path.exists() else {}
    for name in names:
        original = next((sc for sc in story['scenes'] if sc['id'] == name), None)
        if original is None:
            continue
        start = original['t0']
        data = deepcopy(original['data'])
        screen_defaults = {
            'banner': {'train': 'dio-train', 'ground': 'bg-concrete', 'emblem': 'hammer-sickle',
                       'trainW': 2200, 'trainH': 300, 'trainAt': [0, 40, 4], 'trainY': -0.06},
            'push': {'paper': 'bg-concrete', 'cutout': 'cut-reichstag', 'roll': 14, 'x': -300, 'y': 170},
            'stamp-1945': {'paper': 'bg-concrete', 'color': '#6b1214'},
            'old-young-weak': {'paper': 'bg-concrete', 'prefix': 'THE',
                               'slots': [[-470, 150, 0.42], [430, 170, 0.42], [0, -120, 0.55]],
                               'splats': 7, 'bloodW': 620, 'bloodScale': 0.75},
            'photo-cards': {'paper': 'bg-concrete', 'x0': -650, 'fromX': -200, 'toX': 700},
            'paper-reichstag': {'paper': 'bg-concrete', 'arrows': []},
            'diary': {'cutout': 'cut-reichstag', 'badge': 'cut-badge', 'flyAt': 0.55, 'pages': 5},
            'bars-seelow': {'angle': 24, 'colors': [RED, '#0e0e0e', '#2b2b2b'],
                            'x': 300, 'size': 170, 'font': 'heavy', 'color': WHITE, 'kicker': ''},
            'insignia': {'cloth': 'bg-silk', 'badge': 'cut-badge', 'badgeW': 440, 'nameSize': 50, 'punch': 2.4},
            'bomber-close': {},
            'street-plan': {'res': 4096, 'blocks': 64, 'line': 3.5, 'seed': 8,
                            'mapBg': '#86847f', 'streetColor': '#c9c6bf', 'riverColor': '#6a6965'},
            'enter-berlin': {'brightness': 0.8, 'rayColor': RED, 'duty': 0.5, 'inner': 0,
                             'x': 160, 'y': 120, 'cutoutW': 760, 'cutoutAt': [-560, -540, 3]},
            'bars-through': {'count': 6, 'thickness': 130, 'angle': 24, 'colors': [RED, '#0e0e0e', '#2b2b2b'],
                             'x': 300, 'size': 170, 'font': 'heavy', 'color': WHITE, 'kicker': ''},
            'hitler-dead': {'brightness': 0.8, 'rayColor': RED, 'duty': 0.5, 'inner': 0,
                            'x': 160, 'y': 120, 'cutoutW': 760, 'cutoutAt': [-560, -540, 3]},
            'run-to': {'paper': 'bg-concrete', 'cutout': 'cut-reichstag', 'fromX': 160, 'toX': -60,
                       'arrowPath': [[1150, 360], [450, 230], [-260, 120]], 'arrowWidth': 190,
                       'arrowColor': RED, 'railColor': GOLD},
            'victory': {},
        }
        if name in screen_defaults:
            data = {**screen_defaults[name], **data}

        def local_time(obj, keys):
            for key in keys:
                if isinstance(obj.get(key), (int, float)):
                    obj[key] = round(obj[key] - start, 4)

        def tidy(value):
            if isinstance(value, float):
                return round(value, 4)
            if isinstance(value, list):
                return [tidy(item) for item in value]
            if isinstance(value, dict):
                return {key: tidy(item) for key, item in value.items()}
            return value

        if isinstance(data.get('camera'), list):
            for key in data['camera']:
                local_time(key, ('t',))
        if original['recipe'] == 'screen' and 'layers' in data:
            data['layers'] = [tidy(shift_layer(layer, -start)) for layer in data['layers']]
        if original['recipe'] == 'finale' and 'closingLayers' in data:
            data['closingLayers'] = [tidy(shift_layer(layer, -start)) for layer in data['closingLayers']]
        for item in data.get('backdrops', []):
            local_time(item, ('t0', 't1'))
        for clip in data.get('clips', []):
            local_time(clip, ('t0',))
            if 'layers' in clip:
                # Las capas de archivo usan tiempos absolutos en el demo; el contrato
                # público usa segundos desde el inicio del escenario.
                clip['layers'] = [tidy(shift_layer(layer, -start)) for layer in clip['layers']]
        for beat in data.get('beats', []):
            local_time(beat, ('t', 'until'))
            for item in beat.get('items', []):
                if isinstance(item, dict):
                    local_time(item, ('t', 'until'))
                    if beat.get('beat') == 'sprites':
                        for field in KEYED:
                            if field in item:
                                item[field] = tidy(shift_keys(item[field], -start))
            if beat.get('beat') == 'counter':
                beat['texts'] = [[round(t - start, 4), text] for t, text in beat.get('texts', [])]
        image_ids = set()

        def find_images(value):
            if isinstance(value, dict):
                for key in ('image', 'train', 'ground', 'paper', 'cutout', 'emblem', 'badge', 'cloth'):
                    if isinstance(value.get(key), str) and (key == 'image' or value[key] in main['assets']):
                        image_ids.add(value[key])
                for child in value.values():
                    find_images(child)
            elif isinstance(value, list):
                for child in value:
                    find_images(child)

        find_images(data)
        if name in screen_defaults:
            find_images(next(shot for shot in main['shots'] if shot['id'] == name))
        images = {}
        for image_id in sorted(image_ids):
            if image_id not in main['assets']:
                raise ValueError(f'El plano {name} no tiene ruta para {image_id}')
            images[image_id] = {
                'file': f"{prefix}/assets/{main['assets'][image_id]}",
                'size': art.get(image_id, {}).get('size'),
            }
        entry = {
            'duration': round(original['t1'] - start, 4),
            'world': {'stage_sequence': 'stage', 'globe_sequence': 'globe', 'footage': 'footage',
                      'banner': 'screen', 'stencil_collage': 'screen', 'emblem_stamp': 'screen',
                      'cutout_collage': 'screen', 'photo_cards': 'screen', 'diary': 'screen',
                      'bars_title': 'screen', 'insignia': 'screen', 'screen': 'screen', 'city_plan': 'screen',
                      'sunburst_title': 'screen', 'run_to': 'screen', 'finale': 'screen'}[original['recipe']],
            'data': data, 'assets': images,
        }
        if entry['world'] == 'screen':
            entry['source_recipe'] = original['recipe']
        if 'portrait' in original:
            entry['portrait'] = deepcopy(original['portrait'])
        if 'in' in original:
            entry['in'] = deepcopy(original['in'])
        if entry['world'] == 'globe':
            fixed_targets = {'offensive': [14.3, 52.3], 'target': [13.4, 52.52], 'berlin-map': [13.4, 52.6]}
            entry['target'] = (fixed_targets[name] if name in fixed_targets else
                               next(b['at'] for b in data['beats'] if b.get('beat') == 'title'))
        presets[name] = entry
    if presets:
        path.write_text(json.dumps({'version': 1, 'sets': presets}, ensure_ascii=False, indent=1))
    return presets


def build(project, prefix, defs_dir=None):
    story = json.loads((project / 'assets/story.json').read_text())
    main = json.loads((project / 'assets/scene.json').read_text())
    set_presets = build_set_presets(project, story, main, prefix)
    extra_entries = extra_sets.presets(prefix, P)
    set_presets = json.loads((ENGINE / 'presets/set-demos.json').read_text())['sets']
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
        params = {**STREET_PARAMS, 'label': P('string', '', 'Rótulo opcional en data.')} if name == 'city_plan' else {'data': P('object', '', 'ver BIBLIOTECA.md')}
        add(f'recipes.{name}', label, 'component', 'recipes', summary + ' Se usa en story.json: {recipe, t0, t1, in, data}.', params,
            None, first_shot(main, sid) if sid else None, ('receta',))
        if name == 'city_plan':
            entries[-1]['example'] = {'scene': 'showcase/demos/layers-shape-streets.json'}
    for sc in story['scenes']:
        if sc['id'] == 'reichstag-street-map' and BERLIN_GLOBE.is_file():
            add('sets.berlin-map', 'Berlín en el globo', 'set', 'sets', 'Mapa de Berlín sobre el globo.', {},
                json.loads(BERLIN_GLOBE.read_text()), tags=('plano', 'frontline-briefing'))
        sid = first_shot(main, sc['id'])
        add(f"sets.{sc['id']}", sc.get('label') or sc['id'], 'set', 'sets', f"Plano del video demo ({sc['t0']:.2f}–{sc['t1']:.2f} s), receta {sc['recipe']}.", {}, None, sid, ('plano', 'frontline-briefing'))
        if sc['id'] in ('explosions', 'assault-cuts', 'archive-1', 'street-war',
                        'archive-2', 'fast-cuts', 'statue-bridge', 'archive-3', 'archive-dark', 'archive-4', 'archive-5'):
            # Los montajes de archivo se compilan en varios planos; la vista
            # previa debe mostrar todos los cortes, no solo el primero.
            prefix_id = sc['id'] + '-'
            shot_ids = [shot['id'] for shot in main['shots']
                        if shot['id'].startswith(prefix_id) and shot['id'][len(prefix_id):].isdigit()]
            if shot_ids:
                entries[-1]['example'] = {'scene': main_rel, 'shots': shot_ids}

    entries += extra_entries
    groups = [{'id': 'layers', 'label': 'Capas', 'families': ['layers']}, {'id': 'camera', 'label': 'Cámaras', 'families': ['camera']},
              {'id': 'transitions', 'label': 'Transiciones', 'families': ['transitions']}, {'id': 'finish', 'label': 'Acabados', 'families': ['finish']},
              {'id': 'recipes', 'label': 'Recetas (escenas completas)', 'families': ['recipes']}, {'id': 'sets', 'label': 'Planos del video demo', 'families': ['sets']},
              {'id': 'sets-pacific', 'label': 'Planos de Japan 1941 (Pacífico)', 'families': ['sets-pacific']}]
    comp = {'engine': 'frontline', 'design': 'frontline-briefing', 'groups': groups, 'entries': entries}
    (ENGINE / 'showcase/components.json').write_text(json.dumps(comp, ensure_ascii=False, indent=1))

    def public(e):
        e = json.loads(json.dumps(e))
        ex = e.get('example', {})
        if ex.get('scene', '').startswith('showcase/'): ex['scene'] = f"{prefix}/_engine/{ex['scene']}"
        elif ex.get('scene') == main_rel: ex['scene'] = f'{prefix}/assets/scene.json'
        if e['id'] in ('layers.shape-streets', 'recipes.city_plan'):
            e['data'] = {
                'guia': f'{prefix}/_engine/MAPAS.md',
                'guion_de_muestra': f'{prefix}/_engine/showcase/street-maps.story.json',
                'escena_story': json.loads(STREET_STORY.read_text())['scenes'][0],
                'preparar': 'Ejecuta _engine/tools/prepare_street_map.py desde nexa-brief-server. Pasa --name y --bbox OESTE SUR ESTE NORTE para cartografía actual. Para un archivo de época usa --historical-image, --year, --source, --credit y --license.',
                'entrada': 'En story.json usa recipe: city_plan y data.streetMap con src, era, attribution y year solo si era=historical. data.darkness controla la sombra, 0.65 por defecto.',
                'edicion': 'Un mapa actual conserva la identificación Cartografía actual. Los mapas de época requieren un archivo histórico con licencia y año.',
                'crear_video': 'Usa un plano type: city_plan con map y darkness entre 0.65 y 0.75. El servidor prepara o recupera el mapa.',
            }
        if e['id'] in ('layers.territory', 'sets.barbarossa'):
            source = next(sc for sc in story['scenes'] if sc['id'] == 'barbarossa')
            shot = deepcopy(source)
            start = shot['t0']
            duration = round(shot['t1'] - start, 4)
            shot['t0'], shot['t1'] = 0, duration
            for key in shot['data'].get('camera', []):
                key['t'] = round(key['t'] - start, 4)
            for beat in shot['data'].get('beats', []):
                for key in ('t', 'until'):
                    if key in beat:
                        beat[key] = round(beat[key] - start, 4)
                for item in beat.get('items', []):
                    if 't' in item:
                        item['t'] = round(item['t'] - start, 4)
                    if 'until' in item:
                        item['until'] = round(item['until'] - start, 4)
                    image = item.get('image')
                    if image in main['assets']:
                        item['image'] = f"{prefix}/assets/{main['assets'][image]}"
            example = {
                'id': 'territorio-ejemplo', 'title': 'Territorio y recorrido de cámara',
                'duration': duration, 'sides': deepcopy(story.get('sides', {})),
                'finish': deepcopy(story.get('finish', {})), 'film': deepcopy(story.get('film', {})),
                'scenes': [shot],
            }
            e['summary'] = ('Tinta animada sobre países o polígonos del globo. La demostración combina '
                            'territorio, cámara, flechas, fotos y textos. Copia el ejemplo story.json para editarla.')
            e['params'] = {
                'scenes[0].data.camera': P('array', '', 'Fotogramas de cámara. t en segundos, lon y lat en grados; dist, tilt, heading y ease controlan el encuadre.'),
                'scenes[0].data.beats': P('array', '', 'Lista ordenada de elementos y animaciones del plano. Se pueden añadir o quitar entradas.'),
                'territory.countries': P('array', [], 'Nombres Natural Earth en inglés o ID numérico. Se admiten países y polígonos juntos.'),
                'territory.polygons': P('array', [], 'Lista de polígonos, cada uno con puntos [longitud, latitud].'),
                'territory.origin': P('array', '', 'Origen de la expansión en grados [longitud, latitud].'),
                'territory.t / dur': P('number', '', 'Inicio y duración de la expansión en segundos absolutos del video.'),
                'territory.color / alpha': P('color|number', '#8f171a / 0.92', 'Color y opacidad de la tinta.'),
                'panels.items': P('array', '', 'Imágenes con URL, coordenadas at [lon, lat], t, ancho w, heading y textos battle o coords opcionales. Añade o elimina items.'),
                'title.text / at': P('string|array', '', 'Texto y posición [longitud, latitud] del título 3D.'),
                'arrows.items / front.path': P('array', '', 'Rutas con puntos [longitud, latitud].'),
                'scenes[0].portrait': P('object', '', 'Ajuste de cámara vertical. Las capas conservan sus posiciones en el mapa.'),
            }
            if e['id'] == 'sets.barbarossa':
                e['summary'] = ('Maqueta de mapa con territorio, rótulos, flechas y cinco paneles de archivo. '
                                'Edita imágenes, textos, posiciones, cámara y tiempos en el ejemplo de story.json.')
                e['params']['scenes[0].t0 / t1'] = P('number', '0 / 17.2', 'Inicio y fin absolutos del plano. Si se mueve en el video, desplaza también los tiempos t y until de cámara y beats.')
                e['params']['tag.rows'] = P('array', '', 'Filas de texto, tamaño y colores de las placas del mapa.')
                e['params']['panels.items[].battle'] = P('array', '', '[título, fecha, año] para la ficha de una imagen. Opcional.')
                e['params']['panels.items[].coords'] = P('string', '', 'Texto opcional de coordenadas de cada panel.')
                e['params']['smoke.items'] = P('array', '', 'Puntos [lon, lat] y opciones de humo. Elimina el beat si no quieres humo.')
                e['params']['scenes[0].in'] = P('object', '', 'Transición opcional de entrada, por ejemplo {preset: cloth}.')
            e['example'] = example
            e['data'] = {
                'uso': 'Pega el ejemplo completo en story.json y genera scene.json con _engine/kit/build_scene.py. Para otro video copia scenes[0], ajusta t0, t1 y los tiempos de camera y beats al tiempo absoluto del video.',
                'imagenes': 'Los cinco paneles están en scenes[0].data.beats, beat panels, items. Cuatro URL son distintas; una se repite. Cambia image o elimina items.',
                'mapa': 'Modifica camera, territory, arrows, front, title, tag y panels para ubicar el escenario en otro territorio. Las coordenadas son [longitud, latitud].',
                'escena': deepcopy(shot),
            }
        if e['id'] == 'sets.three-years':
            duration = 4.85
            shot = {
                'id': 'introduccion', 'recipe': 'sets.three-years', 't0': 0, 't1': duration,
                'in': {'preset': 'cloth'},
                'data': {
                    'target': [10.5, 51.0],
                    'caption': {'text': '3 YEARS LATER'},
                    'title': {'text': 'GERMANY'},
                },
            }
            e['summary'] = ('Vuelo cinematográfico sobre el globo con texto de transición y título 3D. '
                            'Reutilízalo con recipe sets.three-years, indicando lugar y textos. '
                            'La cámara y las animaciones se adaptan a la duración y al destino.')
            e['params'] = {
                'scenes[0].recipe': P('string', 'sets.three-years', 'Receta reutilizable para story.json.'),
                'scenes[0].t0 / t1': P('number', '0 / 4.85', 'Inicio y final del plano en segundos absolutos del video. Las animaciones predeterminadas se adaptan a su duración.'),
                'data.target': P('array', [10.5, 51.0], 'Destino del vuelo y posición del título [longitud, latitud] en grados.'),
                'data.caption.text': P('string', '3 YEARS LATER', 'Texto de transición que se revela letra a letra. Usa caption: null o texto vacío para ocultarlo.'),
                'data.caption.start / end': P('number', '0.85 / 3.55', 'Inicio y fin del texto, en segundos desde el comienzo del plano. Si se omiten, escalan con la duración.'),
                'data.caption.x / y': P('number', '0 / -90', 'Posición del texto de pantalla en píxeles de diseño.'),
                'data.caption.size / font / color': P('number|string|color', '92 / display / #f2efe8', 'Tamaño, fuente y color del texto de transición.'),
                'data.caption.typeDur': P('number', 1, 'Duración del tecleo en segundos. Si se omite, escala con la duración.'),
                'data.caption.sub / subSize': P('string|number', '', 'Texto secundario opcional y su tamaño en píxeles de diseño.'),
                'data.caption.fade / tracking / distress / roll': P('number', '0.35 / 0.02 / 0.15 / 0', 'Desvanecimiento, espaciado, desgaste y giro del texto en pantalla.'),
                'data.title.text': P('string', 'GERMANY', 'Palabra o nombre del lugar en letras 3D. Usa title: null o texto vacío para ocultarlo.'),
                'data.title.start': P('number', 2.15, 'Inicio de las letras 3D en segundos desde el comienzo del plano. Si se omite, escala con la duración.'),
                'data.title.at': P('array', 'data.target', 'Posición alternativa [longitud, latitud] del título 3D.'),
                'data.title.size / font / color': P('number|string|color', '6.5 / display / #a3191b', 'Tamaño en unidades del globo, fuente y color del título.'),
                'data.title.stagger / rise': P('number|bool', '0.06 / true', 'Separación temporal entre letras y opción para levantarlas.'),
                'data.title.heading / tilt': P('number', '0 / 0', 'Giro e inclinación del título 3D en grados.'),
                'data.title.depth': P('number', '0.18 × size', 'Profundidad de las letras 3D.'),
                'data.title.order / depthTest': P('number|bool', 'orden del plano / true', 'Orden de dibujo y prueba de profundidad, por ejemplo para mostrar el título delante de una imagen.'),
                'data.camera': P('array', 'vuelo automático', 'Opcional. Lista de claves {t, lon, lat, dist, tilt, heading, ease}; t es relativo al inicio del plano. Sustituye el vuelo automático.'),
                'data.globe / finish': P('object', 'estilo de la escena', 'Opciones de apariencia del globo y acabado del plano.'),
                'data.spline / shake': P('bool|array', 'false / []', 'Suavizado de cámara y sacudidas opcionales. Cada shake usa at relativo al plano.'),
                'scenes[0].in': P('object', '{preset: cloth}', 'Transición opcional al entrar desde otro plano.'),
                'scenes[0].portrait': P('object', 'ajuste del motor', 'Opcional. Controla el encuadre vertical con fov o fovScale.'),
            }
            e['example'] = {
                'id': 'introduccion-lugar', 'title': 'Introducción sobre el globo', 'duration': duration,
                'finish': deepcopy(story.get('finish', {})), 'film': deepcopy(story.get('film', {})),
                'scenes': [shot],
            }
            e['data'] = {
                'uso': 'Copia scenes[0] en story.json, cambia t0 y t1 para ubicar el plano en el video y edita data. El ejemplo completo también funciona como story.json independiente.',
                'ubicacion': 'Cambia target y el texto del título para volar hacia otro lugar. El vuelo predeterminado se orienta alrededor del nuevo punto.',
                'tiempos': 'Los tiempos de camera, caption y title son relativos al inicio del plano. Sus valores predeterminados se ajustan a t1 - t0.',
                'camara': 'Omite camera para el vuelo predeterminado o pásala para controlar cada encuadre. Usa portrait para ajustar el formato vertical.',
                'transicion': 'in es opcional. La transición de entrada se aplica cuando hay un plano anterior.',
                'escena': deepcopy(shot),
            }
        if e['id'] in ('sets.barbarossa', 'sets.typhoon', 'sets.casualties', 'sets.stalingrad', 'sets.seelow', 'sets.years', 'sets.allied',
                       'sets.explosions', 'sets.seelow-top', 'sets.assault-cuts', 'sets.offensive', 'sets.train',
                       'sets.archive-1', 'sets.defenses', 'sets.banner', 'sets.target', 'sets.push', 'sets.stamp-1945',
                       'sets.old-young-weak', 'sets.street-war', 'sets.berlin-map', 'sets.street-assault',
                       'sets.archive-2', 'sets.reichstag-model', 'sets.photo-cards', 'sets.fast-cuts', 'sets.statue-bridge',
                       'sets.diary', 'sets.archive-3', 'sets.bars-seelow', 'sets.tank', 'sets.paper-reichstag',
                       'sets.insignia', 'sets.bombers', 'sets.bomber-close', 'sets.street-plan', 'sets.archive-dark', 'sets.enter-berlin',
                       'sets.archive-4', 'sets.bars-through', 'sets.archive-5', 'sets.interior', 'sets.hitler-dead', 'sets.arrow-down',
                       'sets.run-to', 'sets.archive-6', 'sets.victory') and e['id'].split('.', 1)[1] in set_presets:
            name = e['id'].split('.', 1)[1]
            preset = set_presets[name]
            details = {
                'barbarossa': ('Recorrido de mapa con territorios, flechas, rótulos y cinco paneles. ',
                               'Mapa con imágenes, flechas y rótulos'),
                'typhoon': ('Maqueta con dos fondos, banderas, rótulos, cohetes y humo. ',
                            'Maqueta de operación'),
                'casualties': ('Maqueta de invierno con nieve, dos fondos, cinco paneles y dos rótulos de cifras. ',
                               'Maqueta de cifras y archivo'),
                'stalingrad': ('Vuelo sobre el mapa con territorio, emblemas, título 3D, cuatro fotos, humo y estelas. ',
                               'Maqueta de batalla sobre el globo'),
                'seelow': ('Maqueta de mapa con título 3D, dos rótulos de soldados, banderas, flechas, humo y tres imágenes. ',
                           'Maqueta de mapa con rótulos'),
                'years': ('Recorrido por el mapa con contador de fechas, territorio, rótulos, marcadores y flechas. ',
                          'Cronología sobre el globo'),
                'allied': ('Recorrido por el mapa con territorio, flechas de dos colores, foto, etiqueta, título 3D y humo. ',
                           'Avance sobre el globo'),
                'explosions': ('Montaje de dos imágenes de archivo con zoom, tinta y destellos de explosión. ',
                               'Explosiones de archivo'),
                'seelow-top': ('Mapa que pasa de vista aérea a inclinada, con territorio, frente, flechas, banderas, títulos y dos fotos. ',
                               'Mapa desde arriba'),
                'assault-cuts': ('Montaje de seis imágenes de archivo con cortes de ritmo variable y movimiento de cámara. ',
                                 'Montaje de asalto'),
                'offensive': ('Vuelo desde el globo a un mapa con territorio, insignias, rutas, etiquetas, cuatro fotos y nubes. ',
                              'Ofensiva sobre el mapa'),
                'train': ('Maqueta con una imagen de tren como telón, humo, título 3D, emblema y texto con fecha. ',
                          'Maqueta de tren'),
                'archive-1': ('Montaje de cuatro fotos de archivo con cortes, zoom y cámara de época. ',
                              'Montaje de cuatro imágenes'),
                'defenses': ('Maqueta con fondo de defensas, humo, banderas, dos fotografías y rótulos de cifras. ',
                             'Defensas y cifras'),
                'banner': ('Composición con imagen recortada, cifra grande, subtítulo y estandarte opcional. ',
                           'Imagen con cifra'),
                'target': ('Vuelo hacia un objetivo en el globo con insignias, flechas y fichas de lugar y fecha. ',
                           'Objetivo sobre el globo'),
                'push': ('Collage inclinado con imagen recortada y palabras en placas que entran escalonadas. ',
                         'Collage de palabras'),
                'stamp-1945': ('Sello con año dividido en dos, imagen de emblema, insignia y pie de texto. ',
                               'Sello de año'),
                'old-young-weak': ('Collage secuencial de recortes y palabras que se reúnen en un marco, con manchas opcionales. ',
                                   'Collage de personajes'),
                'street-war': ('Montaje de seis fotos de combate y población, con cortes de distinta duración y zoom. ',
                               'Montaje urbano de archivo'),
                'berlin-map': ('Mapa con rótulo de ciudad, insignia, ficha de fecha, dos flechas y rayos. ',
                               'Ciudad en el mapa'),
                'street-assault': ('Recorrido de cámara por una ciudad 3D procedimental, con rótulos, fichas, humo y flecha de pantalla. ',
                                   'Avance por la ciudad'),
                'archive-2': ('Montaje de cuatro imágenes de archivo con cortes y movimiento de cámara. ',
                              'Montaje de archivo'),
                'reichstag-model': ('Recorrido por una ciudad 3D generada, con dos títulos, humo y una imagen recortada del edificio. ',
                                    'Ciudad con edificio destacado'),
                'photo-cards': ('Galería lateral de tres fotos enmarcadas, con textos de coordenadas y flechas. ',
                                'Galería de tarjetas'),
                'fast-cuts': ('Montaje de ocho imágenes de archivo con cortes rápidos y zoom. ',
                              'Montaje rápido'),
                'statue-bridge': ('Montaje de dos imágenes de archivo con movimiento de cámara y ajustes de brillo. ',
                                  'Dos imágenes de archivo'),
                'diary': ('Página de diario con título, fecha, recorte y emblema; varias hojas salen volando. ',
                          'Diario ilustrado'),
                'archive-3': ('Montaje de dos imágenes de archivo con cortes y zoom. ',
                              'Montaje breve de archivo'),
                'bars-seelow': ('Fotografía con barras diagonales animadas y un título de impacto. ',
                                'Título con barras'),
                'tank': ('Imagen de archivo a pantalla completa con zoom, sacudida y transición de destello. ',
                         'Imagen de archivo con destello'),
                'paper-reichstag': ('Recorte de un edificio sobre papel con una tarjeta de foto y texto de coordenadas. ',
                                    'Recorte con tarjeta'),
                'insignia': ('Apertura con tela, insignia, nombre y acercamiento final de cámara. ', 'Apertura con insignia'),
                'bombers': ('Formación de tres aviones 2D sobre una maqueta 3D, con descargas de bombas, nubes, foto y rótulos. ', 'Formación de bombarderos'),
                'bomber-close': ('Avión recortado a pantalla completa con nubes y dos descargas de bombas. ', 'Bombardero en primer plano'),
                'street-plan': ('Plano sintético de calles y río con cámara que se inclina y acerca. No representa un lugar geográfico real. ', 'Plano sintético de calles'),
                'archive-dark': ('Montaje de dos fotos oscuras con movimiento de archivo. ', 'Archivo oscuro'),
                'enter-berlin': ('Título de varias líneas sobre foto, rayos y recorte opcional. ', 'Título con rayos'),
                'archive-4': ('Montaje de cuatro fotos de archivo, una de ellas con tinta y brillo. ', 'Montaje con tinta'),
                'bars-through': ('Foto con barras diagonales animadas, título y subtítulo. ', 'Título sobre barras'),
                'archive-5': ('Montaje de dos imágenes de archivo con cortes y zoom. ', 'Archivo de dos imágenes'),
                'interior': ('Imagen de archivo a pantalla completa con brillo y zoom. ', 'Archivo oscuro a pantalla completa'),
                'hitler-dead': ('Título de varias líneas sobre una imagen con rayos y destello de entrada. ', 'Titular con rayos'),
                'arrow-down': ('Foto de archivo con una flecha animada superpuesta. ', 'Archivo con flecha'),
                'run-to': ('Recorte sobre papel con flecha y rótulo de dos líneas. ', 'Flecha hacia un objetivo'),
                'archive-6': ('Imagen de archivo oscura con zoom y cámara de época. ', 'Archivo breve'),
                'victory': ('Plano de cierre con imagen y dos rótulos de varias líneas que aparecen por turnos. ', 'Cierre con imagen y textos'),
            }
            label, example_title = details[name]
            e['summary'] = (label + 'Reutiliza la escena con recipe ' + e['id']
                            + '. El ejemplo contiene cámara, elementos, posiciones, tiempos e imágenes editables.')
            if preset['world'] == 'screen':
                e['summary'] = (label + 'Reutiliza la escena con recipe ' + e['id']
                                + '. El ejemplo contiene textos e imágenes editables; Datos incluye todas las capas y la cámara para ajustes avanzados.')
            example_data = deepcopy(preset['data'])

            def image_urls(value):
                if isinstance(value, dict):
                    for key in ('image', 'train', 'ground', 'paper', 'cutout', 'emblem', 'badge', 'cloth'):
                        image_id = value.get(key)
                        if isinstance(image_id, str) and image_id in preset['assets']:
                            value[key] = preset['assets'][image_id]['file']
                    for child in value.values():
                        image_urls(child)
                elif isinstance(value, list):
                    for child in value:
                        image_urls(child)

            image_urls(example_data)
            shot = {
                'id': name, 'recipe': e['id'], 't0': 0, 't1': preset['duration'],
                'data': example_data,
            }
            if 'in' in preset:
                shot['in'] = deepcopy(preset['in'])
            if 'portrait' in preset:
                shot['portrait'] = deepcopy(preset['portrait'])
            e['example'] = {
                'id': f'{name}-ejemplo', 'title': example_title, 'duration': preset['duration'],
                'sides': deepcopy(story.get('sides', {})), 'finish': deepcopy(story.get('finish', {})),
                'film': deepcopy(story.get('film', {})), 'scenes': [shot],
            }
            camera_help = ('Claves {t, pos, target, fov, ease}; pos y target son coordenadas 3D de maqueta.'
                           if preset['world'] == 'stage' else
                           'Cada clip controla zoom, pan, rot y shake; shake.at es relativo al clip.'
                           if preset['world'] == 'footage' else
                           'Opcional: objeto {keys:[{t, zoom, x, y, ...}], shake:[...]}; t es local al escenario.'
                           if preset['world'] == 'screen' else
                           'Claves {t, lon, lat, dist, tilt, heading, ease}; lon y lat son grados.')
            e['params'] = {
                'recipe': P('string', e['id'], 'Nombre del escenario reutilizable en story.json.'),
                't0 / t1': P('number', f"0 / {preset['duration']}", 'Inicio y final absolutos del plano. Con data vacío se ajusta el ritmo predeterminado a esa duración.'),
                'data.camera': P('array', 'cámara original', camera_help + ' t es relativo al inicio del plano.'),
                'data.beats': P('array', 'elementos originales', 'Lista de elementos con sus datos y t/until relativos al plano. Añade, edita o elimina beats o items.'),
                'data.images': P('object', '', 'Opcional. Sustituye imágenes por ID, por ejemplo {"arc-trench": "https://..."}. También puedes editar image directamente en beats o backdrops.'),
                'data.texts': P('array', '', 'Opcional. Lista de textos o {text, sub, ...} para los rótulos HUD y títulos 3D en orden. Las fichas de fotos y etiquetas se editan en beats.'),
                'data.flags': P('object', '', 'Opcional. Cambia IDs de bandera, por ejemplo {"urss": "eeuu"}. Diseños propios se editan en beats.'),
                'data.finish': P('object', 'acabado del video', 'Opciones de acabado para este plano.'),
                'data.spline / shake': P('bool|array', 'false / []', 'Interpolación y sacudidas de cámara opcionales. shake.at es relativo al plano.'),
                'portrait': P('object', 'encuadre original', 'Ajuste vertical opcional mediante fovScale o fov.'),
                'in': P('object', 'transición original', 'Transición de entrada opcional. Usa {type: cut} para un corte.'),
            }
            if preset['world'] == 'footage':
                e['params'] = {
                    'recipe': P('string', e['id'], 'Receta reutilizable en story.json. Un escenario genera un plano por imagen.'),
                    't0 / t1': P('number', f"0 / {preset['duration']}", 'Inicio y fin absolutos del montaje en el video. Los cortes y destellos predeterminados se ajustan a la duración.'),
                    'data.clips': P('array', 'imágenes originales', 'Lista no vacía de {t0, image, ...}. t0 son segundos desde el inicio del montaje: el primero debe ser 0 y los demás crecer antes del final. Cada clip termina al iniciar el siguiente; puedes añadir, quitar o reordenar imágenes ajustando sus tiempos.'),
                    'data.clips[].image': P('string', '', 'URL o ruta de la imagen del clip. El ejemplo incluye las imágenes de demostración.'),
                    'data.clips[].zoom / pan': P('array', '[1.08,1.2] / [[0,0],[desplazamiento]]', 'Zoom inicial y final; pan contiene [x,y] inicial y final para el movimiento Ken Burns.'),
                    'data.clips[].brightness / contrast / ink / flicker': P('number', '1 / 1.12 / 0 / 0.35', 'Brillo, contraste, intensidad de tinta y parpadeo para cada imagen.'),
                    'data.clips[].rot / shake': P('array', '[0,0] / cámara de archivo', 'Giro inicial/final y sacudidas [{at,amp,dur,freq}]. at de shake es relativo al comienzo del clip.'),
                    'data.clips[].layers': P('array', 'sin capas extra', 'Capas opcionales, por ejemplo un destello o rótulo. Sus tiempos t0/t1, claves e in.at son relativos al inicio del montaje, no al clip.'),
                    'data.images': P('object', '', 'Opcional: reemplaza una imagen por ID en todos los clips, por ejemplo {"arc-tanks":"https://..."}.'),
                    'data.finish / clips[].finish': P('object', 'archive-heavy', 'Acabado del montaje o de un clip concreto, por ejemplo {look: "archive-heavy"}.'),
                    'portrait': P('object', 'encuadre del motor', 'Ajuste para móvil con width.'),
                    'in / clips[].in': P('object', 'corte', 'Transición del montaje o de un clip concreto.'),
                }
            elif preset['world'] == 'screen':
                e['params'] = {
                    'recipe': P('string', e['id'], 'Receta reutilizable para story.json.'),
                    't0 / t1': P('number', f"0 / {preset['duration']}", 'Inicio y fin absolutos en el video. El ritmo original se adapta a la duración.'),
                    'data.images': P('object', '', 'Reemplazo opcional por ID de imagen, por ejemplo {"bg-concrete":"https://..."}. También puedes cambiar directamente las URL del ejemplo.'),
                    'data.layers': P('array', 'capas originales', 'Control avanzado opcional: sustituye todas las capas. Copia capas_avanzadas de Datos y edita textos, imágenes, posiciones, tamaños, colores y animaciones. Si usas layers, estos valores tienen prioridad sobre las opciones simples.'),
                    'data.camera': P('object', 'cámara original', camera_help),
                    'data.finish': P('object', 'acabado original', 'Acabado opcional de este plano.'),
                    'portrait': P('object', 'encuadre original', 'Ajuste para móvil con width.'),
                    'in': P('object', 'transición original', 'Transición opcional de entrada.'),
                }
            elif preset['world'] == 'stage':
                e['params']['data.backdrops'] = P('array', 'fondos originales', 'Fondos con image, t0, t1, kb0 y kb1. Los tiempos son relativos al plano.')
                e['params']['data.beats[].at'] = P('array', '[x,y,z]', 'Posición de los objetos en la maqueta. Para ajustar una ficha cambia at, w, date, ribbon o tagSide del panel.')
                e['params']['data.beats[].items[].aspect'] = P('number', 'proporción de la imagen', 'Opcional. Ancho dividido por alto para ubicar la ficha de un panel con una imagen nueva.')
            else:
                e['params']['data.target'] = P('array', preset['target'], 'Destino [longitud, latitud]. Reubica cámara y elementos geográficos de la maqueta.')
                e['params']['data.territory'] = P('object|null', 'territorio original', 'Nuevo territorio, por ejemplo {countries: ["United States of America"], origin: [-77,39]}. Al cambiar target debes indicar el territorio que quieres pintar.')
                e['params']['data.relocate'] = P('bool', True, 'Con target, gira cámara y elementos desde la ubicación original. Usa false si ya proporcionaste coordenadas del destino.')
                e['params']['data.beats[].at / path'] = P('array', '[lon,lat]', 'Posiciones geográficas y rutas. Edita los textos y las coordenadas impresas de cada ficha en sus items.')
                e['params']['data.globe'] = P('object', 'globo del video', 'Apariencia y opciones del globo para este plano.')
            if name == 'years':
                e['params']['data.beats[beat=counter].texts'] = P('array', '', 'Fechas o textos del contador como [[segundos locales, texto], ...]; cada entrada cambia el rótulo en ese instante.')
                e['params']['data.beats[beat=label]'] = P('object', '', 'Edita text, at [longitud, latitud], height y heading del rótulo geográfico.')
                e['params']['data.beats[beat=tokens].items'] = P('array', '', 'Posiciones de los marcadores sobre el mapa como pares [longitud, latitud].')
            if name == 'allied':
                e['params']['data.beats[beat=tag]'] = P('object', '', 'Edita stencil o ribbon, sub, at [longitud, latitud] y height para cambiar la etiqueta y su fecha.')
                e['params']['data.beats[beat=panels].items'] = P('array', '', 'Cada imagen admite image, at [longitud, latitud], w, heading y t. Añade o quita items.')
            if name == 'seelow':
                e['params']['data.labels'] = P('array', '', 'Rótulos en orden: soldados alemanes y soldados rusos. Usa cadenas o {text, portraitLines}. Si cambias el texto sin indicar portraitLines, el móvil se divide automáticamente.')
                e['params']['data.labels[].portraitLines'] = P('array', '', 'Líneas para móvil. Admite cadenas o {text,font,size,color,...}; conserva el estilo de cada línea si solo cambias el texto.')
            if name == 'seelow-top':
                e['params']['data.texts'] = P('array', '["SEELOW", "BERLIN"]', 'Dos títulos 3D en orden. También puedes editar sus posiciones, tamaños y tiempos en beats.')
                e['params']['data.beats[beat=front / arrows / flags]'] = P('object', '', 'Edita la ruta del frente, las trayectorias de las flechas y flag / items para elegir banderas y posiciones.')
            if name == 'offensive':
                # La ofensiva usa fichas tag, no beats title/hud ni banderas.
                e['params'].pop('data.texts', None)
                e['params'].pop('data.flags', None)
                e['params']['data.beats[beat=tag]'] = P('object', '', 'Cada etiqueta se modifica con rows, front o pointer y su posición at. Cambia fecha, nombre de operación, frentes y lugares.')
                e['params']['data.beats[beat=roundel]'] = P('object', '', 'Edita at, radius, emblem, fill y emblemColor; si omites los colores o el emblema se usan los datos de sides.')
                e['params']['data.beats[beat=panels].items'] = P('array', '', 'Fotos con image, at, w, heading y t. Puedes dejar dos, añadir más o eliminarlas.')
            if name == 'train':
                e['params'].pop('data.flags', None)
                e['params'].pop('data.beats[].items[].aspect', None)
                e['params']['data.texts'] = P('array', '["BERLIN", {"text":"OFFENSIVE OPERATION","sub":"APRIL 20th 1945"}]', 'Título 3D y rótulo de pantalla, en ese orden. Un objeto permite cambiar texto y subtítulo sin perder su animación.')
                e['params']['data.beats[beat=emblem]'] = P('object', '', 'Cambia emblem, color, w y at, o elimina el beat para ocultarlo.')
                e['params']['data.beats[beat=smoke].items'] = P('array', '', 'Posiciones [x,y,z], cantidad y delay de cada columna de humo; ajusta el origen a la nueva imagen de fondo.')
            if name == 'defenses':
                e['params']['data.texts'] = P('array', '', 'Tres rótulos HUD en orden: título, primera cifra con subtítulo y segunda cifra con subtítulo. Usa cadenas u objetos {text,sub}.')
                e['params']['data.beats[beat=tags]'] = P('array', '', 'Cambia ribbon, sub, at y height de cada ficha en items.')
                e['params']['data.beats[beat=flags]'] = P('array', '', 'Elige flag: eeuu, urss o alemania-demo, sus tamaños y posiciones en items.')
                e['params']['data.beats[beat=panels]'] = P('array', '', 'Lista de fotos con image, at, w y t; puedes dejar una o agregar más.')
            if name == 'target':
                e['params'].pop('data.texts', None)
                e['params'].pop('data.flags', None)
                e['params']['data.beats[beat=tag]'] = P('object', '', 'Cambia pointer para el lugar y rows para fecha y nombre de la operación; ajusta at [lon,lat].')
                e['params']['data.beats[beat=roundel / arrows]'] = P('object', '', 'Insignias y flechas: edita emblem, fill, radius, at y cada path de las flechas.')
            if name == 'berlin-map':
                e['params'].pop('data.texts', None)
                e['params'].pop('data.flags', None)
                e['params']['data.labels'] = P('array', '["BERLIN"]', 'Cambia el nombre de la ciudad. También puedes editar el beat label completo, con at, height y heading.')
                e['params']['data.beats[beat=tag]'] = P('object', '', 'La fecha está en date: [mes, año]; cambia at y height para moverla o cambiar su tamaño.')
                e['params']['data.beats[beat=arrows]'] = P('object', '', 'Cada elemento de items contiene una ruta geográfica path. Añade o quita flechas y ajusta su tamaño.')
            if name == 'street-assault':
                e['params'].pop('data.flags', None)
                e['params'].pop('data.beats[].items[].aspect', None)
                e['params']['data.labels'] = P('array', '["APRIL BERLIN"]', 'Texto de la calle. También puedes cambiar at, height, color y orientación en el beat label.')
                e['params']['data.texts'] = P('array', '[{"text":"ADVANCE","sub":"THROUGH BERLIN"}]', 'Rótulo de pantalla y subtítulo. Las fichas intermedias se cambian en beats tags.')
                e['params']['data.beats[beat=city].spec'] = P('object', '', 'Ciudad generada: size, block, street, heights, density, ruin, banners, seed, color y ground. La misma seed repite la distribución.')
                e['params']['data.beats[beat=layers]'] = P('object', '', 'Capas finales en pantalla: emblema y flecha con path, colores, tamaño y animación local al beat.')
            if name == 'reichstag-model':
                e['params'].pop('data.flags', None)
                e['params'].pop('data.beats[].items[].aspect', None)
                e['params']['data.texts'] = P('array', '["BERLIN", "OFFENSIVE"]', 'Los dos títulos 3D en orden. Cambia sus posiciones, colores, tamaño y tiempo en los beats title.')
                e['params']['data.beats[beat=city].spec'] = P('object', '', 'Ciudad generada: size, block, street, heights, density, ruin, banners, seed, color y ground. La misma seed repite la distribución.')
                e['params']['data.beats[beat=sprites].items'] = P('array', '', 'Imágenes recortadas colocadas en la ciudad: image, at [x,y,z], w, pivot y t. El edificio del ejemplo es una imagen 2D, no un modelo 3D.')
                e['params']['data.beats[beat=tags].items'] = P('array', '', 'Ficha del edificio: edita rows[].text, at, height y pointer para cambiar nombre y fecha.')
                e['params']['data.beats[beat=smoke / emblem]'] = P('object', '', 'Cambia posiciones de humo y el emblema, su color, tamaño y posición; puedes retirar estos beats.')
            if name == 'bombers':
                e['params'].pop('data.flags', None)
                e['params']['data.texts'] = P('array', '', 'Los dos rótulos de pantalla en orden; acepta cadenas u objetos {text,sub}. La ficha de foto se edita en beats.')
                e['params']['data.formationOffset'] = P('array', '[0,0,0]', 'Desplaza juntos todos los sprites de aviones y bombas en unidades 3D [x,y,z], manteniendo sus trayectorias relativas. Ajusta la cámara si es necesario.')
                e['params']['data.beats[beat=sprites].items'] = P('array', '', 'El primer grupo contiene tres aviones; el segundo contiene treinta bombas en descargas. Cada item tiene image, w, t/until y claves at/roll con tiempos locales.')
                e['params']['data.images'] = P('object', '', 'Sustituye recursos por ID, por ejemplo {"cut-bomber":"https://...", "cut-bomb":"https://..."}. Los dos pueden cambiarse de forma independiente.')
                e['params']['data.beats[beat=panels]'] = P('object', '', 'Foto opcional: edita items con image, at, w y t o retira el beat.')
            if name == 'banner':
                e['params']['data.kicker / big / small'] = P('string', '', 'Texto superior, cifra principal y texto inferior, respectivamente.')
                e['params']['data.train / ground'] = P('string', '', 'URL de la imagen principal y del fondo. La imagen principal se recorta como una franja horizontal.')
                e['params']['data.trainW / trainH / trainAt / trainExtendUp / trainY'] = P('number|array', '', 'Tamaño, posición [x,y,z], extensión hacia arriba y recorte vertical de la imagen principal, en píxeles de diseño.')
                e['params']['data.trainAspect'] = P('number', 'proporción conocida o 16/9', 'Para una imagen nueva, indica ancho dividido por alto para conservar correctamente su recorte.')
                e['params']['data.showBanner / emblem / statColor / bg'] = P('bool|string|color', '', 'Activa el estandarte, selecciona su emblema del catálogo y cambia el color de la cifra y el fondo.')
            if name == 'push':
                e['params']['data.words'] = P('array', '', 'Lista de {text,size,color,bg,at,dx,y}. at es el inicio local en segundos; edita, agrega o quita palabras.')
                e['params']['data.paper / cutout'] = P('string', '', 'URL del papel y del recorte transparente principal.')
                e['params']['data.roll / x / y'] = P('number', '14 / -300 / 170', 'Inclinación y posición base de las palabras en píxeles de diseño. Cada palabra puede sobrescribir dx e y.')
            if name == 'stamp-1945':
                e['params']['data.year / caption'] = P('string', '1945 / NAZI GERMANY', 'Año de cuatro caracteres y texto inferior. El año se divide en dos a ambos lados de la insignia.')
                e['params']['data.emblem / paper'] = P('string', '', 'URL de la imagen del emblema superior y de la textura de fondo.')
                e['params']['data.mark / color'] = P('string|color', 'iron-cross / #6b1214', 'ID de la insignia central en presets/emblems.json y color del sello.')
            if name == 'old-young-weak':
                e['params']['data.parts'] = P('array', '', 'Recortes en orden: {t,image,word,w?}; t es local y creciente. Se recomiendan hasta tres: las posiciones iniciales se repiten a partir del cuarto.')
                e['params']['data.prefix / stamp / stampSub'] = P('string', 'THE / 1945 / NAZI GERMANY', 'Texto pequeño antes de cada palabra y textos del marco. Usa prefix: "" para ocultar el prefijo.')
                e['params']['data.slots'] = P('array', '', 'Posiciones finales [x,y,escala] de los recortes en el marco, en píxeles de diseño.')
                e['params']['data.frameAt / bloodAt / splats'] = P('number', '3.8 / 5.6 / 7', 'Inicio local del marco, inicio de las manchas y su cantidad. Usa splats: 0 para ocultarlas; frameAt debe ir después de la última parte.')
                e['params']['data.paper / bloodW / bloodScale'] = P('string|number', '', 'URL del fondo y tamaño y escala de las manchas.')
            if name in ('photo-cards', 'paper-reichstag'):
                e['params']['data.cards'] = P('array', '', 'Tarjetas {image,coords,t,w,y,dx,roll,aspect}. image es URL, coords es texto visible, t es local; w/y/dx son tamaño, altura y separación en píxeles. Añade o quita tarjetas.')
                e['params']['data.cards[].aspect'] = P('number', 'proporción conocida o 16/9', 'Ancho dividido por alto de una foto nueva: asegura que el marco y su texto queden alineados.')
                e['params']['data.x0 / fromX / toX'] = P('number', '', 'Posición horizontal de la primera tarjeta y paneo inicial/final de la cámara. Ajústalos al cambiar la cantidad de fotos.')
                e['params']['data.arrows'] = P('array', '[]', 'Flechas de contorno [{path:[[x,y],...],t,width}]. t es local al escenario; usa [] para ocultarlas.')
                e['params']['data.paper / cutout'] = P('string', '', 'URL del fondo de papel y, opcionalmente, del recorte transparente detrás de las tarjetas.')
                e['params']['data.cutoutW / cutoutAt'] = P('number|array', '', 'Ancho y posición [x,y,z] del recorte opcional, en píxeles de diseño.')
            if name == 'diary':
                e['params']['data.title / years'] = P('string', 'Field Diary / \'42–45', 'Título y texto de fecha que aparecen en la página.')
                e['params']['data.cutout / badge'] = P('string', '', 'URL de los dos recortes transparentes: imagen de fondo y emblema sobre la página.')
                e['params']['data.flyAt'] = P('number', 0.55, 'Momento en que las hojas empiezan a volar, como fracción de la duración entre 0 y 1.')
                e['params']['data.pages'] = P('integer', 5, 'Cantidad de hojas voladoras, de 0 a 30; usa 0 para ocultarlas.')
            if name in ('bars-seelow', 'bars-through'):
                e['params']['data.image / word / kicker'] = P('string', '', 'URL de fondo, título y subtítulo opcional.')
                e['params']['data.count / thickness / angle / colors'] = P('number|array', '', 'Cantidad, grosor, inclinación en grados y colores de las barras.')
                e['params']['data.x / size / font / color'] = P('number|string|color', '', 'Posición horizontal, tamaño, fuente y color del título.')
            if name == 'insignia':
                e['params']['data.cloth / badge'] = P('string', '', 'URL del fondo de tela y de la insignia transparente.')
                e['params']['data.name / nameSize / badgeW'] = P('string|number', '', 'Nombre, tamaño del texto y ancho de la insignia en píxeles de diseño.')
                e['params']['data.punch'] = P('number', 2.4, 'Zoom final de la cámara. Los movimientos de cámara y sus posiciones completas están en camara_avanzada.')
            if name == 'bomber-close':
                e['params']['data.layers'] = P('array', 'capas originales', 'El ejemplo ya contiene las capas: diez bombas, dos tramos del avión, nubes y fondo. Cada sprite puede editarse o eliminarse; sus tiempos son locales al plano.')
                e['params']['data.images'] = P('object', '', 'Cambia todas las imágenes por ID, por ejemplo {"cut-bomber":"https://...", "cut-bomb":"https://..."}.')
                e['params']['data.formationOffset'] = P('array', '[0,0,0]', 'Desplaza juntos todos los sprites de aviones y bombas en píxeles de pantalla [x,y,z], preservando sus trayectorias relativas.')
            if name == 'street-plan':
                e['params']['data.label'] = P('string', '', 'Rótulo pequeño que aparece sobre el plano.')
                e['params']['data.blocks / line / seed / res'] = P('number', '64 / 3.5 / 8 / 4096', 'Cantidad de manzanas, grosor de calles, semilla y resolución de la textura. La misma seed reproduce el mismo plano sintético.')
                e['params']['data.mapBg / streetColor / riverColor'] = P('color', '', 'Colores del fondo, las calles y el río.')
            if name in ('enter-berlin', 'hitler-dead'):
                e['params']['data.lines'] = P('array', '', 'Lista de líneas {text,font,size,color,dx}. Edita, añade o quita líneas; aparecen escalonadas.')
                e['params']['data.image / cutout'] = P('string', '', 'URL de la foto de fondo y del recorte transparente opcional.')
                e['params']['data.rays / rayColor / duty / center / inner'] = P('number|color|array', '', 'Cantidad, color, anchura relativa, centro [x,y,z] y radio interior de los rayos.')
                e['params']['data.x / y / cutoutW / cutoutAt / brightness'] = P('number|array', '', 'Posición base de las líneas, tamaño y posición del recorte y brillo del fondo.')
            if name == 'run-to':
                e['params']['data.kicker / word'] = P('string', '', 'Texto superior y título principal.')
                e['params']['data.paper / cutout'] = P('string', '', 'URL del fondo de papel y del recorte transparente.')
                e['params']['data.arrowPath / arrowWidth / arrowColor / railColor'] = P('array|number|color', '', 'Ruta [[x,y],...], grosor, color y borde de la flecha.')
                e['params']['data.fromX / toX'] = P('number', '160 / -60', 'Posiciones inicial y final de la cámara en píxeles de diseño.')
            if name == 'victory':
                e['params']['data.image'] = P('string', '', 'URL de la imagen de cierre.')
                e['params']['data.texts'] = P('array', '', 'Atajo: lista de listas de líneas para los dos rótulos, por ejemplo [["PRIMERA", "SEGUNDA"], ["GRACIAS", "CANAL"]]. Conserva el estilo y los tiempos.')
                e['params']['data.closingLayers'] = P('array', '', 'Rótulos completos con lines, at, estilos, t0/t1 e in.at locales al plano. Edita o elimina capas para controlar textos, posición y animación.')
                e['params']['data.holdImage / fadeAt / fadeDur'] = P('bool|number', 'true', 'Mantiene la imagen; usa holdImage:false para desvanecerla y ajusta fadeAt y fadeDur en segundos locales.')
            e['data'] = {
                'uso': 'Copia el ejemplo completo como story.json o copia scenes[0] a tu guion. También puedes usar solo recipe, t0, t1 y data vacío para los valores originales.',
                'tiempos': 't0 y t1 del plano son absolutos. Los tiempos dentro de data son relativos al inicio del plano. Con camera, beats o backdrops explícitos, edita sus tiempos al cambiar la duración.',
                'imagenes': {key: item['file'] for key, item in preset['assets'].items()},
                'camara': camera_help,
                'elementos': 'Cada beat define sus textos, posiciones, animación y tiempos. Los items de panels se pueden añadir o quitar. images y texts permiten cambios rápidos.',
                'escena': deepcopy(shot),
            }
            if name == 'seelow':
                e['data']['rotulos'] = ('data.texts cambia el título 3D. data.labels cambia los dos rótulos de soldados en orden. '
                                         'Para elegir las dos líneas de móvil pasa portraitLines en el segundo rótulo. '
                                         'También puedes editar el texto y portraitLines dentro de beats.')
            if preset['world'] == 'footage':
                e['data']['tiempos'] = ('t0 y t1 del escenario son absolutos. clips[].t0 y los tiempos de sus capas son relativos al inicio del montaje; '
                                       'shake.at es relativo al clip. Los cortes y efectos originales se escalan con la duración si no pasas clips.')
                e['data']['elementos'] = ('Cambia image, t0, zoom, pan y estilo de cada clip. Puedes añadir o quitar clips; '
                                         'en explosions las capas de destellos están en el segundo clip. No es un efecto de explosión generado: necesita imágenes apropiadas.')
                if name in ('archive-1', 'street-war', 'archive-2', 'fast-cuts', 'statue-bridge', 'archive-3', 'tank',
                            'archive-dark', 'archive-4', 'archive-5', 'interior', 'arrow-down', 'archive-6'):
                    e['data']['elementos'] = ('Cambia las URL y tiempos en clips. Cada clip termina cuando empieza el siguiente; '
                                             'ajusta zoom, pan, brillo o sacudidas, y añade o elimina clips según el relato.')
                if name == 'arrow-down':
                    e['data']['elementos'] += ' La flecha se edita en clips[0].layers: path, width, fill, rail y progress.'
            if preset['world'] == 'screen':
                raw_shot = next(item for item in main['shots'] if item['id'] == name)
                layers = deepcopy(raw_shot['layers'])
                image_urls(layers)
                e['data']['tiempos'] = ('t0 y t1 son absolutos; los tiempos de words, parts, frameAt y bloodAt son locales al plano. '
                                       'Los tiempos predeterminados se adaptan a la duración; los que escribas explícitamente se respetan.')
                e['data']['elementos'] = ('El ejemplo usa opciones simples y conserva las posiciones originales. '
                                         'Para cambiar cualquier posición o animación, copia capas_avanzadas a data.layers; '
                                         'al hacerlo, edita el texto y las imágenes dentro de esas capas. '
                                         'Para modificar la cámara, copia camara_avanzada a data.camera.')
                e['data']['capas_avanzadas'] = layers
                e['data']['camara_avanzada'] = deepcopy(raw_shot.get('camera', {}))
                if name in ('photo-cards', 'paper-reichstag'):
                    e['data']['tiempos'] = ('t0 y t1 del plano son absolutos; cards[].t y arrows[].t son relativos al comienzo del plano. '
                                           'Al cambiar la duración, las entradas predeterminadas se ajustan; los tiempos escritos explícitamente se respetan.')
                if name == 'diary':
                    e['data']['tiempos'] = ('t0 y t1 son absolutos. flyAt es la fracción de la duración en la que comienzan a volar las hojas; '
                                           'las animaciones predeterminadas se adaptan a la duración del plano.')
                if name in ('bars-seelow', 'bars-through'):
                    e['data']['tiempos'] = ('t0 y t1 son absolutos. Las barras y el título se animan con el ritmo original adaptado a la duración del plano.')
                if name == 'bomber-close':
                    e['data']['tiempos'] = ('t0 y t1 del plano son absolutos; las claves, t0/t1 e in.at de data.layers son locales. '
                                           'Si pasas layers explícitamente, ajusta sus tiempos al cambiar la duración.')
                    e['data']['elementos'] = ('El ejemplo incluye aviones y bombas como sprites con trayectorias ya calculadas. '
                                             'formationOffset mueve todos juntos; si editas el recorrido de un avión individual, '
                                             'ajusta manualmente las rutas de sus bombas: no se recalculan automáticamente.')
                if name == 'victory':
                    e['data']['tiempos'] = ('t0 y t1 son absolutos; closingLayers[].t0/t1/in.at y fadeAt son locales al plano. '
                                           'Los valores predeterminados se escalan con la duración; los que pases explícitamente se respetan.')
                    e['data']['elementos'] = ('Cambia image y texts para conservar estilos y posiciones. Para más control edita closingLayers; '
                                             'data.layers sustituye todas las capas, incluida la imagen.')
            if name == 'bombers':
                e['data']['formacion'] = ('Los aviones y bombas son sprites con rutas y descargas precalculadas, no una simulación física aleatoria. '
                                        'formationOffset los desplaza juntos. Si cambias la ruta de un avión individual, '
                                        'ajusta manualmente las rutas y tiempos de sus bombas para conservar la coordinación.')
            if name == 'offensive':
                e['data']['elementos'] = ('Edita los textos de cada beat tag con rows, front o pointer. '
                                         'Cambia posiciones y rutas, insignias, fotos y nubes dentro de beats; '
                                         'puedes añadir o quitar elementos o fotos.')
            if preset['world'] == 'globe':
                e['data']['ubicacion'] = ('target traslada la cámara y los elementos. Al cambiarlo, los territorios originales se retiran; '
                                          'usa territory para definir los países o polígonos del nuevo lugar. Si usas relocate: false, '
                                          'tus coordenadas ya deben pertenecer al destino.')
        e.update(extra_sets.catalog_override(e['id'], set_presets))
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
        _write_replace(defs_dir / 'catalog.json', json.dumps(catalog, ensure_ascii=False, indent=1))
        _write_replace(defs_dir / 'design.json', json.dumps(design, ensure_ascii=False, indent=1))
        (ENGINE / 'catalog.json').write_text(json.dumps({**catalog, 'entries': [dict(e) for e in catalog['entries']]}, ensure_ascii=False, indent=1))
        print('definiciones →', defs_dir, revision[:12])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default=str(ENGINE.parent))
    ap.add_argument('--public-prefix', default='/api/v1/explainer/files/bundled/node_visual/frontline-briefing')
    ap.add_argument('--definitions')
    a = ap.parse_args()
    build(Path(a.project), a.public_prefix.rstrip('/'), a.definitions)

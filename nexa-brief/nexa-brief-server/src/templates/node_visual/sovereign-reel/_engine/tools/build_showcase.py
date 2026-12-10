#!/usr/bin/env python3
# Sovereign · genera showcase/components.json y showcase/demos/*.json (cada componente aislado, sin mapa ni botón).
# Uso: python3 tools/build_showcase.py <ruta a sovereign-reel/assets/scene.json> [<otro proyecto>/assets/scene.json ...]
#   (en el servidor: ~/.local/share/nexa-brief/profiles/profesional/sandbox/nodepolitics/<proyecto>/assets/scene.json)
# Las demos piden sus láminas a ../<proyecto>/assets/ (proyectos del perfil). El primero es el molde (sovereign-reel);
# cada proyecto extra suma sus planos como sets.<proyecto>.<plano> para reutilizarlos en videos nuevos.
import json, os, re, sys
from pathlib import Path
E = str(Path(__file__).resolve().parents[1])
if len(sys.argv) < 2: raise SystemExit('Falta la ruta a sovereign-reel/assets/scene.json')
REEL = sys.argv[1]
EXTRA = sys.argv[2:]
D = E + '/showcase/demos'
os.makedirs(D, exist_ok=True)
# Filas y demos que no genera este script (títulos de entrada y salida): se conservan tal cual.
KEEP_PREFIX = ('titles.',)
_prev = json.load(open(E + '/showcase/components.json')) if os.path.isfile(E + '/showcase/components.json') else {'components': []}
KEPT = [r for r in _prev.get('components', []) if r.get('name', '').startswith(KEEP_PREFIX)]
KEPT_DEMOS = {os.path.basename(r.get('demo', {}).get('scene', '')) for r in KEPT}
for f in os.listdir(D):
    if f.endswith('.json') and f not in KEPT_DEMOS: os.remove(os.path.join(D, f))
cat = json.load(open(E + '/catalog.json'))
reel = json.load(open(REEL))
A = '../../../assets/'  # demos en _engine/showcase/demos: ../../../ es la carpeta del diseño
def art(*names): return {n: A + ('media/leader-1942.webp' if n == 'leader' else f'art/{n}.webp') for n in names}
# Las producciones viven en el perfil (no junto al motor): se piden por su URL de producciones.
PROD = '/api/v1/explainer/files/productions/node_visual/'
AU = PROD + 'sovereign-usa/assets/'
AO = PROD + 'sovereign-oriente/assets/'
def art_or(*names): return {n: AO + f'art/{n}.webp' for n in names}
def art_usa(*names): return {n: AU + f'art/{n}.webp' for n in names}
LIGHT, PAPER, DARK = '#f4efe4', '#e9dcc0', '#0d0b0a'

def scene(dur, layers, assets=None, bg=LIGHT, cam=None, look='clean', textures=None, shots_extra=None, palette='soviet', finish=None):
    shot = {'id': 'demo', 'label': 'demo', 't0': 0, 't1': dur, 'bg': bg, 'camera': {'keys': cam or [{'t': 0, 'x': 0, 'y': 0, 'zoom': 1, 'rot': 0}]}, 'layers': layers}
    return {'engine': 'sovereign', 'version': 1, 'duration': dur, 'fps': 30, 'palette': palette, 'finish': {'look': look, **(finish or {})},
            'assets': assets or {}, 'textures': textures or {}, 'shots': (shots_extra or []) + [shot], 'transitions': []}

def params_of(kind, key):
    src = cat[kind][key]['params'] if kind in ('layers', 'transitions') else cat[kind]
    out = {}
    for k, v in src.items():
        d, _, doc = v.partition(' — ')
        num = re.fullmatch(r'-?\d+(\.\d+)?', d.strip())
        out[k] = {'type': 'number' if num else 'string', 'default': float(d) if num else d.strip(), 'summary': doc or d}
    return out

rows = []
def row(name, label, summary, tags, demo_scene=None, params=None, loop=None, section='components', ref=None, scene_ref=None, shot=None):
    demo = {}
    if demo_scene is not None:
        fn = name.replace('.', '-') + '.json'
        json.dump(demo_scene, open(f'{D}/{fn}', 'w'), ensure_ascii=False, indent=1)
        demo['scene'] = f'showcase/demos/{fn}'
    if scene_ref: demo['scene'] = scene_ref
    if shot: demo['shot'] = shot
    if loop: demo['loop'] = loop
    r = {'name': name, 'label': label, 'summary': summary, 'tags': tags, 'params': params or {}, 'demo': demo,
         'preview': {'section': section, 'id': ref or name.split('.', 1)[1], 'url': f'showcase.html?only={name}'}}
    rows.append(r)

POSTER_TEX = reel['textures']['poster-main']
SOVIET = {'field': '@red', 'ratio': 2, 'emblems': [{'id': 'star-outline', 'x': 0.17, 'y': 0.14, 'size': 0.15, 'color': '@gold'}, {'id': 'hammer-sickle', 'x': 0.165, 'y': 0.37, 'size': 0.36, 'color': '@gold'}]}
P = lambda k: params_of('layers', k)

# ---------------------------------------------------------------- capas
row('layers.image', 'Imagen recortada', 'Figura con alfa sobre fondo liso, con empuje lento de cámara (paralaje por profundidad).', ['base', 'imagen'],
    scene(4, [{'type': 'image', 'asset': 'eagle-soldier', 'fit': 'cover', 'overscan': 1.1, 'depth': 0.15}], art('eagle-soldier'),
          cam=[{'t': 0, 'x': 0.3, 'y': 0.1, 'zoom': 1.0}, {'t': 4, 'x': -0.3, 'y': 0, 'zoom': 1.08}]), P('image'))
row('layers.image-ink', 'Imagen en tinta roja', 'Siluetas que se revelan como tinta roja plana (modo ink + anim.reveal), como el combate en ruinas.', ['imagen', 'tinta', 'rojo'],
    scene(3, [{'type': 'image', 'asset': 'ink-soldiers-a', 'fit': 'cover', 'ink': {'color': '@red', 'rough': 5, 'dir': [1, 0.2]},
               'anim': [{'t': 0, 'x': -0.6, 'reveal': 0}, {'t': 0.8, 'reveal': 1}, {'t': 2.4, 'x': 0.4, 'reveal': 1}, {'t': 3, 'reveal': 0}]}], art('ink-soldiers-a'), bg=PAPER), P('image'))
row('layers.image-portrait', 'Retrato con máscara oval', 'Foto de archivo en blanco y negro con máscara ovalada suave y virado a papel.', ['imagen', 'retrato'],
    scene(4, [{'type': 'image', 'asset': 'leader', 'fit': 'rect', 'x': 0, 'y': 0.6, 'h': 9.6, 'sat': 0, 'contrast': 1.18, 'tint': '#f1e2c8',
               'mask': {'cx': 0.5, 'cy': 0.48, 'rx': 0.55, 'ry': 0.56, 'soft': 0.45}, 'anim': [{'t': 0, 's': 1}, {'t': 4, 's': 1.05}]}], art('leader'), bg=PAPER), P('image'))
row('layers.solid', 'Fondo liso o degradado', 'Color plano o degradado vertical a pantalla completa.', ['base'],
    scene(2, [{'type': 'solid', 'top': '#2d6a8a', 'bottom': '#04101a'}]), P('solid'))
row('layers.quad', 'Cartel en perspectiva', 'Textura de cartel (generada desde JSON) que se levanta de la mesa con perspectiva real y sombra.', ['perspectiva', 'cartel'],
    scene(4, [{'type': 'solid', 'top': '#5a4330', 'bottom': '#2a1d14'},
              {'type': 'quad', 'texture': 'poster-main', 'shadow': {'opacity': 0.55, 'offset': [0.18, 0.12], 'soft': 0.08},
               'cornerKeys': [{'t': 0, 'c': [[-2.6, 0.6], [1.6, 0.9], [3.2, 4.2], [-3.0, 4.0]]}, {'t': 0.6, 'c': [[-2.6, 0.6], [1.6, 0.9], [3.2, 4.2], [-3.0, 4.0]]},
                              {'t': 2.0, 'c': [[-2.7, -3.9], [2.7, -3.9], [2.9, 3.9], [-2.9, 3.9]], 'ease': 'inOutCubic'}, {'t': 3.2, 'c': [[-2.7, -3.9], [2.7, -3.9], [2.9, 3.9], [-2.9, 3.9]]},
                              {'t': 4.0, 'c': [[-2.6, 0.6], [1.6, 0.9], [3.2, 4.2], [-3.0, 4.0]], 'ease': 'inOutCubic'}]}],
          art('workers-bg', 'workers-fg'), textures={'poster-main': POSTER_TEX}), P('quad'))
row('layers.quad-frame', 'Foto dentro de un marco', 'Quad con parent + rel: la foto se ajusta al hueco del marco aunque el marco se mueva.', ['perspectiva', 'utilería'],
    scene(4, [{'type': 'quad', 'parent': 'frame', 'asset': 'family-photo', 'rel': [[0.18, 0.16], [0.83, 0.18], [0.88, 0.8], [0.22, 0.84]], 'sat': 0.15},
              {'type': 'image', 'id': 'frame', 'asset': 'prop-frame', 'fit': 'rect', 'x': 0, 'y': 0.2, 'w': 7.5, 'flipX': True}],
          art('family-photo', 'prop-frame'), cam=[{'t': 0, 'x': -0.4, 'y': 0, 'zoom': 1}, {'t': 4, 'x': 0.4, 'y': 0.1, 'zoom': 1.08}]), P('quad'))
outside = {'id': 'outside', 'label': 'exterior', 't0': 0, 't1': 4, 'camera': {'keys': [{'t': 0, 'x': 0, 'y': 0, 'zoom': 1.05}]},
           'layers': [{'type': 'image', 'asset': 'skyline-sky', 'fit': 'cover', 'overscan': 1.1, 'sat': 0.5},
                      {'type': 'image', 'asset': 'skyline-city', 'fit': 'cover', 'overscan': 1.1, 'sat': 0.6},
                      {'type': 'flag', 'x': -5.6, 'y': -0.6, 'w': 6, 'rot': -14, 'cloth': SOVIET, 'pole': {'width': 0.12, 'length': 9, 'color': '#1d1511'}, 'wind': {'amp': 0.42, 'freq': 1.55, 'speed': 1.05, 'droop': 0.14, 'curl': 0.35}, 'light': 1.6}]}
row('layers.portal', 'Portal: un plano dentro de otro', 'La vista exterior (otro plano completo) se ve a través de un rectángulo con perspectiva y su propio reloj.', ['composición', 'ventana'],
    scene(4, [{'type': 'solid', 'top': '#20160f', 'bottom': '#0b0806'},
              {'type': 'portal', 'shot': 'outside', 'x': 0, 'y': -0.2, 'w': 11, 'rot': -2, 'anim': [{'t': 0, 's': 0.92}, {'t': 4, 's': 1.0}]}],
          art('skyline-sky', 'skyline-city'), shots_extra=[outside]), P('portal'))
row('layers.text', 'Titular', 'Titular con la fuente del motor (cirílico incluido), entrada con escala.', ['texto'],
    scene(3, [{'type': 'text', 'text': 'НИ ШАГУ НАЗАД!', 'h': 1.9, 'color': '@red', 'rot': -2.5, 'letterSpacing': 0.02,
               'anim': [{'t': 0, 's': 1.25, 'o': 0}, {'t': 0.35, 's': 1.0, 'o': 1, 'ease': 'outCubic'}, {'t': 2.6, 's': 1.04, 'o': 1}, {'t': 3, 'o': 0}]}], bg=PAPER), P('text'))
row('layers.pillar', 'Pilar / telón oscuro', 'Losa oscura de primer plano; cruzando la pantalla sirve de telón entre planos.', ['base', 'telón'],
    scene(2, [{'type': 'pillar', 'x': 0, 'y': 0, 'w': 5, 'h': 12, 'fixed': True, 'anim': [{'t': 0, 'x': 12}, {'t': 2, 'x': -12, 'ease': 'inOutSine'}]}]), P('pillar'))
row('layers.flag', 'Bandera con mástil', 'Bandera de tela con onda real, pliegues sombreados y emblemas desde JSON (hoz y martillo, estrella).', ['tela', 'bandera'],
    scene(4, [{'type': 'flag', 'x': -3.6, 'y': -2.2, 'w': 7.2, 'rot': -10, 'cloth': SOVIET, 'pole': {'width': 0.12, 'length': 9, 'color': '#1d1511'},
               'wind': {'amp': 0.42, 'freq': 1.55, 'speed': 1.05, 'droop': 0.14, 'curl': 0.35}, 'light': 1.6, 'gloss': 0.08}]), P('flag'))
row('layers.flag-plain', 'Bandera lisa sin mástil', 'Paño rojo liso ondeando: banderas de fondo o el telón de tela roja.', ['tela', 'bandera'],
    scene(4, [{'type': 'flag', 'x': -4.0, 'y': -2.6, 'w': 8, 'rot': 4, 'cloth': {'field': '@red', 'ratio': 1.5}, 'pole': {'length': 0},
               'wind': {'amp': 0.24, 'freq': 1.0, 'speed': 0.7, 'droop': 0.1}, 'seed': 7}]), P('flag'))
USA = {'ratio': 1.9, 'stripes': ['@red', '#ffffff'] * 6 + ['@red'], 'canton': {'color': '@blue', 'w': 0.4, 'h': 7 / 13, 'stars': {'rows': 9, 'cols': 6, 'stagger': True, 'size': 0.055, 'color': '#ffffff'}}}
row('layers.flag-canton', 'Bandera con cantón y estrellas', 'Extensión para otras naciones: franjas + cantón con grilla de estrellas (ejemplo con la paleta usa).', ['tela', 'bandera', 'extensión'],
    scene(4, [{'type': 'flag', 'x': -3.6, 'y': -2.2, 'w': 7.2, 'rot': -10, 'cloth': USA, 'pole': {'width': 0.12, 'length': 9, 'color': '#1d1511'},
               'wind': {'amp': 0.42, 'freq': 1.55, 'speed': 1.05, 'droop': 0.14, 'curl': 0.35}, 'light': 1.6, 'gloss': 0.08}], palette='usa'), P('flag'))
row('layers.sunburst', 'Rayos de cartel', 'Fondo de rayos alternos con núcleo luminoso y giro lento.', ['cartel', 'fondo'],
    scene(4, [{'type': 'sunburst', 'x': 0, 'y': 1.5, 'size': 40, 'count': 34, 'colorA': '#f1e1c0', 'colorB': '#d9b98a', 'core': '#fff7e6', 'coreAlpha': 0.85, 'glow': 0.25, 'spin': 0.02}]), P('sunburst'))
row('layers.rays', 'Haces de luz', 'Haces volumétricos aditivos (ventana, fábrica, bajo el agua).', ['luz'],
    scene(4, [{'type': 'rays', 'x': 0, 'y': -5.6, 'w': 30, 'h': 18, 'rot': 8, 'color': '#ffc27a', 'intensity': 0.45, 'count': 14, 'speed': 0.2, 'spread': 1.0, 'sharp': 1.0}], bg=DARK), P('rays'))
row('layers.smoke', 'Humo de chimeneas', 'Columnas de humo con viento, deterministas por tiempo.', ['atmósfera'],
    scene(4, [{'type': 'smoke', 'sources': [[-4.5, 3.6], [-1.0, 3.8], [2.6, 3.5], [5.6, 3.9]], 'color': '#3b3029', 'alpha': 0.85, 'height': 6, 'width': 0.45, 'drift': 0.7, 'density': 1.6}], bg=PAPER), P('smoke'))
for preset, label, bg, extra in [
    ('dust', 'Polvo en suspensión', DARK, {'count': 140, 'size': 0.08, 'alpha': 0.85, 'color': '#ffd59a', 'region': [-8, -4.5, 16, 9]}),
    ('embers', 'Brasas', DARK, {'count': 130, 'size': 0.1, 'color': '#ffb060', 'color2': '#ff5a20', 'alpha': 0.9, 'speed': 1.4, 'blend': 'add', 'region': [-8, -2, 16, 7]}),
    ('bubbles', 'Burbujas', '#0d2c40', {'count': 80, 'size': 0.14, 'alpha': 0.75, 'color': '#e6f6ff', 'speed': 1.2, 'region': [-4, -3.5, 8, 7]}),
    ('debris', 'Esquirlas de estallido', PAPER, {'at': 0.3, 'origin': [0, 0.5], 'angle': -90, 'cone': 2.4, 'speed': 4, 'gravity': 6, 'life': 1.6, 'count': 90, 'size': 0.2, 'color': '#5a4d42', 'color2': '#2b241f', 'alpha': 0.9})]:
    row(f'layers.particles-{preset}', label, f'Partículas, preset {preset}: calculadas por tiempo, sin azar entre cuadros.', ['partículas'],
        scene(2.2 if preset == 'debris' else 4, [{'type': 'particles', 'preset': preset, 'seed': 5, **extra}], bg=bg), P('particles'))
row('layers.flash', 'Fogonazo', 'Destello de disparo en estrella, aditivo, en instantes dados.', ['disparo', 'luz'],
    scene(2, [{'type': 'flash', 'x': 0, 'y': 0, 'at': [0.25, 0.92], 'size': 4, 'dur': 0.3, 'rot': -25}], bg=DARK), P('flash'))
row('layers.star', 'Estrella biselada', 'Estrella roja de cinco puntas con facetas de luz y sombra.', ['emblema'],
    scene(3, [{'type': 'star', 'x': 0, 'y': 0, 'size': 6.2, 'light': '@red', 'dark': '@redDark', 'anim': [{'t': 0, 's': 0.94}, {'t': 3, 's': 1.0}]}]), P('star'))
row('layers.squadron', 'Escuadrillas', 'Formaciones en V de siluetas procedurales y bombarderos (sprite) cruzando el cielo.', ['aviones'],
    scene(3, [{'type': 'solid', 'top': '#e9dcc4', 'bottom': '#cdb894'},
              {'type': 'squadron', 'color': '#2a1d16', 'size': 0.32, 'groups': [{'shape': 'v', 'count': 9, 'spacing': 0.45, 'from': [9, -1.0], 'to': [-3, -3.0], 'dur': 3, 'rot': -8, 'flipX': True}]},
              {'type': 'squadron', 'asset': 'sprite-bomber', 'groups': [{'shape': 'v', 'count': 3, 'spacing': 2.2, 'from': [9, 3.0], 'to': [-6, -1.5], 'dur': 3, 'size': 2.4, 'rot': -14, 'flipX': True}]}],
          art('sprite-bomber')), P('squadron'))
mb = next(L for s in reel['shots'] if s['id'] == 's17-map-board' for L in s['layers'] if L['type'] == 'mapboard')
row('layers.mapboard', 'Tablero de mapa', 'Mapa de estrategia en mesa inclinada: territorios con relieve, cuadrícula enemiga, flechas que avanzan y fichas que se rompen.', ['mapa', 'estrategia'],
    scene(3.6, [{'type': 'solid', 'top': '#0a0d16', 'bottom': '#020203'}, mb], art('token-red', 'token-eagle'), bg=DARK,
          cam=[{'t': 0, 'x': 0.6, 'y': 0.6, 'zoom': 1.12, 'rot': -2.5}, {'t': 3.6, 'x': -0.2, 'y': 0.1, 'zoom': 1.2, 'rot': 0}]), P('mapboard'))

# ---------------------------------------------------------------- piezas agregadas con sovereign-usa (2026-12-03)
STRIPES = ['@red', '#f4efe4'] * 6 + ['@red']
US48 = {'ratio': 1.9, 'stripes': STRIPES, 'canton': {'color': '@blue', 'w': 0.4, 'h': 7 / 13, 'stars': {'rows': 6, 'cols': 8, 'size': 0.05, 'color': '#f4efe4'}}}
row('layers.roundel', 'Escarapela / insignia', 'Insignia redonda desde JSON: anillo, estrella, barras laterales con contorno y desgaste (aviación de EE. UU. 1943). Sirve para fichas, sellos y emblemas de cualquier nación.', ['emblema', 'insignia', 'extensión'],
    scene(3, [{'type': 'sunburst', 'x': 0, 'y': 1.5, 'size': 40, 'count': 34, 'colorA': '#f1e1c0', 'colorB': '#d9b98a', 'core': '#fff7e6', 'coreAlpha': 0.85, 'glow': 0.25, 'spin': 0.01},
              {'type': 'roundel', 'x': 0, 'y': 0, 'size': 5, 'rings': [{'r': 1.0, 'color': '@blue'}], 'star': {'r': 0.95, 'color': '#f4efe4'},
               'bars': {'w': 0.5, 'h': 0.42, 'color': '#f4efe4', 'outline': '@red', 'outlineWidth': 0.07}, 'outline': {'color': '@red', 'width': 0.05}, 'wear': 0.25,
               'anim': [{'t': 0, 's': 0.9, 'r': -6}, {'t': 3, 's': 1.0, 'r': 0}]}], palette='usa', look='poster-rwb'), P('roundel'))
row('layers.searchlight', 'Reflectores', 'Haces de reflectores que barren el cielo nocturno (celebración de victoria, defensa antiaérea).', ['luz', 'noche'],
    scene(4, [{'type': 'image', 'asset': 'night-bg', 'fit': 'cover', 'overscan': 1.08},
              {'type': 'searchlight', 'intensity': 0.45, 'beams': [{'x': -5.5, 'y': 1.6, 'angle': -18, 'sweep': {'amp': 12, 'freq': 0.25}}, {'x': -1.5, 'y': 1.8, 'angle': 6, 'sweep': {'amp': 14, 'freq': 0.2, 'phase': 1.7}},
                                                        {'x': 2.5, 'y': 1.7, 'angle': -8, 'sweep': {'amp': 12, 'freq': 0.22, 'phase': 3.1}}, {'x': 6.0, 'y': 1.5, 'angle': 18, 'sweep': {'amp': 10, 'freq': 0.26, 'phase': 4.4}}]}],
          art_usa('night-bg'), bg=DARK, palette='usa', look='clean'), P('searchlight'))
row('layers.particles-fireworks', 'Fuegos artificiales', 'Preset fireworks de particles: cohete que sube, destello y esfera de chispas con estela y gravedad; lista de estallidos con hora, lugar y colores.', ['partículas', 'noche', 'celebración'],
    scene(4, [{'type': 'solid', 'top': '#0b1230', 'bottom': '#02030a'},
              {'type': 'particles', 'preset': 'fireworks', 'seed': 7, 'speed': 4.2, 'size': 0.07, 'count': 170, 'life': 2.4, 'bursts': [
                  {'at': 0.9, 'x': -3.2, 'y': -1.6, 'color': '#ff5a5a', 'color2': '#fff2d0'}, {'at': 1.4, 'x': 3.4, 'y': -2.2, 'color': '#f4efe4', 'color2': '#9fb4ff'},
                  {'at': 2.0, 'x': 0.2, 'y': -2.8, 'color': '#7f95ff', 'color2': '#ffffff'}]}], bg=DARK, palette='usa'), P('particles'))
row('layers.flag-raise', 'Izado de bandera', 'Bandera con mástil que gira desde su base (anim.r + pivot en el pie del mástil) hasta quedar vertical: el momento del izado en la cima.', ['tela', 'bandera', 'clímax'],
    scene(3.2, [{'type': 'image', 'asset': 'flagraise-bg', 'fit': 'cover', 'overscan': 1.1},
                {'type': 'flag', 'x': 0.2, 'y': -5.0, 'w': 4.6, 'cloth': US48, 'pole': {'width': 0.11, 'length': 7.65, 'above': 0.15, 'color': '#2a1d15'},
                 'wind': {'amp': 0.32, 'freq': 1.4, 'speed': 1.0, 'droop': 0.12, 'curl': 0.35}, 'light': 1.5, 'pivot': [0.2, 2.5],
                 'anim': [{'t': 0, 'r': -62}, {'t': 0.3, 'r': -58}, {'t': 1.9, 'r': -4, 'ease': 'outCubic'}, {'t': 3.2, 'r': -2}]},
                {'type': 'image', 'asset': 'flagraise-men', 'fit': 'cover', 'overscan': 1.1}],
          art_usa('flagraise-bg', 'flagraise-men'), palette='usa', look='poster-rwb'), P('flag'))
row('layers.text-title', 'Rótulo final de varias líneas', 'Título de cierre en tres capas text que suben y aparecen escalonadas (nombre de la nación, subtítulo en color, años).', ['texto', 'cierre'],
    scene(3.4, [{'type': 'image', 'asset': 'liberty-bg', 'fit': 'cover', 'overscan': 1.08},
                {'type': 'text', 'text': 'UNITED STATES', 'x': 0, 'y': -1.3, 'h': 1.25, 'color': '#f4efe4', 'stroke': '@ink', 'strokeWidth': 0.04, 'shadow': '#00000088', 'letterSpacing': 0.06,
                 't0': 0.3, 'fadeIn': 0.6, 'anim': [{'t': 0.3, 'y': 0.25}, {'t': 1.0, 'y': 0, 'ease': 'outCubic'}]},
                {'type': 'text', 'text': 'OF AMERICA', 'x': 0, 'y': 0.0, 'h': 0.95, 'color': '@red', 'stroke': '@ink', 'strokeWidth': 0.04, 'shadow': '#00000088', 'letterSpacing': 0.12,
                 't0': 0.6, 'fadeIn': 0.6, 'anim': [{'t': 0.6, 'y': 0.25}, {'t': 1.3, 'y': 0, 'ease': 'outCubic'}]},
                {'type': 'text', 'text': '1941 · 1945', 'x': 0, 'y': 1.1, 'h': 0.55, 'color': '#f4efe4', 'stroke': '@ink', 'strokeWidth': 0.04, 'letterSpacing': 0.3, 't0': 1.2, 'fadeIn': 0.7}],
          art_usa('liberty-bg'), palette='usa', look='poster-rwb'), P('text'))

# ---------------------------------------------------------------- piezas del frente (sovereign-oriente, 2026-12-10)
CJK = {'font': 'SovereignCJK', 'weight': '900'}
row('layers.extrude', 'Titular 3D extruido', 'Lema en letras de bloque con volumen, degradado y desgaste, que cae sobre el plano con sacudida. Chino y japonés con SovereignCJK; latín y cirílico con SovereignDisplay.', ['texto', 'titular', 'relieve'],
    scene(3, [{'type': 'sunburst', 'x': 0, 'y': -1.2, 'size': 40, 'count': 30, 'colorA': '#8c8a7a', 'colorB': '#6e6c60', 'core': '#c9c4b0', 'coreAlpha': 0.4, 'glow': 0.1, 'spin': 0.005},
              {'type': 'image', 'asset': 'parade-ground', 'fit': 'cover', 'overscan': 1.08, 'sat': 0.35, 'tint': '#e6dccb', 'mask': {'cx': 0.5, 'cy': 0.8, 'rx': 0.9, 'ry': 0.55, 'soft': 0.3}},
              {'type': 'extrude', 'text': '大東亞新秩序', **CJK, 'x': 0, 'y': -2.0, 'h': 2.3, 'color': '#efe3c8', 'colorTop': '#fff6e2', 'side': '#6b1712', 'sideDark': '#2a0805', 'depth': 0.2, 'dir': [0.35, 0.9], 'seed': 7,
               'anim': [{'t': 0, 's': 1.25, 'o': 0}, {'t': 0.35, 's': 1.0, 'o': 1, 'ease': 'outCubic'}, {'t': 3, 's': 0.94, 'o': 1}], 'portrait': {'h': 1.3}}],
          art_or('parade-ground'), look='cortometraje'), P('extrude'))
row('layers.extrude-cyrillic', 'Titular 3D en cirílico', 'El mismo titular en relieve en dos líneas con SovereignDisplay (latín y cirílico), sobre rayos de cartel.', ['texto', 'titular', 'relieve'],
    scene(3, [{'type': 'sunburst', 'x': 0, 'y': 3.6, 'size': 42, 'count': 32, 'colorA': '#efd8a8', 'colorB': '#c9473a', 'core': '#fff4dc', 'coreAlpha': 0.6, 'glow': 0.2, 'spin': -0.005},
              {'type': 'extrude', 'text': 'СОЛИДАРНОСТЬ С НАШИМИ\nКИТАЙСКИМИ ТОВАРИЩАМИ', 'x': 0, 'y': -2.6, 'h': 2.5, 'color': '#f6ecd2', 'side': '#7e110c', 'sideDark': '#300605', 'depth': 0.14, 'dir': [0.4, 0.9], 'letterSpacing': 0.02, 'seed': 11,
               'anim': [{'t': 0, 'y': -1.0, 'o': 0}, {'t': 0.4, 'y': 0, 'o': 1, 'ease': 'outBack'}], 'portrait': {'h': 0.85}},
              {'type': 'image', 'asset': 'solid-front', 'fit': 'rect', 'x': 0, 'y': 2.3, 'h': 6.6}],
          art_or('solid-front'), look='cortometraje'), P('extrude'))
row('layers.flames', 'Llamas de cartel', 'Fuego en tres tintas planas que sube en lenguas sobre la pieza que arde; hasta 8 focos [x, y, ancho, alto].', ['fuego', 'acción'],
    scene(3, [{'type': 'image', 'asset': 'tankfire-bg', 'fit': 'cover', 'overscan': 1.08},
              {'type': 'image', 'asset': 'tankfire-tank', 'fit': 'rect', 'x': 1.4, 'y': 1.1, 'h': 7.4},
              {'type': 'flames', 'sources': [[-2.4, 0.4, 2.2, 2.6], [-0.5, -0.5, 2.8, 3.6], [1.5, -0.1, 2.2, 3.0], [3.3, 0.5, 2.6, 2.8], [5.2, 1.1, 2.0, 2.2]], 'speed': 1.6, 'lick': 0.6},
              {'type': 'particles', 'preset': 'embers', 'count': 80, 'size': 0.05, 'color': '#ffc070', 'color2': '#ff5a20', 'alpha': 0.9, 'speed': 1.6, 'blend': 'add', 'region': [-3, -4, 9, 5], 'seed': 13}],
          art_or('tankfire-bg', 'tankfire-tank'), look='cortometraje'), P('flames'))
BOMBER = {'from': [8.6, -1.4], 'to': [-4.4, -2.4], 'dur': 2.6}
row('layers.bombs', 'Bombas en caída', 'Un bombardero cruza sobre las nubes y suelta un rosario de bombas que caen con gravedad; el emisor sigue el mismo recorrido que el avión.', ['acción', 'aviación'],
    scene(3, [{'type': 'image', 'asset': 'clouds-bg', 'fit': 'cover', 'overscan': 1.1},
              {'type': 'bombs', 'emitters': [{**BOMBER, 'at': 0.45, 'count': 9, 'interval': 0.11, 'offset': [0.3, 0.8]}], 'size': 0.55, 'gravity': 5.5, 'inherit': 0.5},
              {'type': 'squadron', 'asset': 'sprite-bomber', 'groups': [{'planes': [[0, 0, 1]], **BOMBER, 'size': 9.0, 'rot': 3}]}],
          art_or('clouds-bg', 'sprite-bomber'), look='cortometraje'), P('bombs'))
row('layers.water', 'Agua con reflejos', 'Mar nocturno en perspectiva con oleaje y brillos, bajo una flota que avanza en travelling lateral.', ['mar', 'noche'],
    scene(4, [{'type': 'image', 'asset': 'fleet-bg', 'fit': 'cover', 'overscan': 1.2},
              {'type': 'water', 'x': 0, 'y': 3.0, 'w': 24, 'h': 3.2, 'color': '#06080b', 'far': '#2b3440', 'glint': '#d8e4ff', 'glints': 0.9, 'band': 0.3, 'bandX': 0.4, 'anim': [{'t': 0, 'o': 0.6}]},
              {'type': 'image', 'asset': 'ship-a', 'fit': 'rect', 'x': -1.0, 'y': 1.9, 'h': 4.4, 'tint': '#a8b2c6', 'bright': -0.2, 'anim': [{'t': 0, 'x': 1.4}, {'t': 4, 'x': -1.4}]}],
          art_or('fleet-bg', 'ship-a'), bg=DARK, cam=[{'t': 0, 'x': -1.5, 'y': 0, 'zoom': 1.1}, {'t': 4, 'x': 1.5, 'y': -0.1, 'zoom': 1.1}], look='cortometraje'), P('water'))
LENS = [-2.57, -1.06]
row('layers.lens', 'Lente con vista (prismáticos)', 'Cristales que muestran otro plano o imagen con distorsión, aberración y brillo; la cámara empieza dentro del cristal y se abre a la cara.', ['óptica', 'cámara'],
    scene(3.5, [{'type': 'image', 'asset': 'binoc-officer', 'fit': 'cover'},
                {'type': 'lens', 'asset': 'coast-full', 'zoom': 1.05, 'distort': 0.28, 'glare': 0.55, 'rim': 0.1,
                 'lenses': [{'x': LENS[0], 'y': LENS[1], 'r': 1.46, 'center': [0.42, 0.5]}, {'x': 2.59, 'y': -1.06, 'r': 1.46, 'center': [0.58, 0.5]}]}],
          art_or('binoc-officer', 'coast-full'), cam=[{'t': 0, 'x': LENS[0], 'y': LENS[1], 'zoom': 4.2}, {'t': 0.8, 'x': LENS[0], 'y': LENS[1], 'zoom': 3.8}, {'t': 2.6, 'x': 0, 'y': 0, 'zoom': 1.08, 'ease': 'inOutCubic'}], look='cortometraje'), P('lens'))
row('layers.crumble', 'Derrumbe en trozos', 'La estatua se parte en una rejilla de trozos que se sueltan en una dirección, giran y caen; el pedestal queda firme.', ['acción', 'símbolo'],
    scene(3.4, [{'type': 'sunburst', 'x': 3.0, 'y': 2.0, 'size': 42, 'count': 28, 'colorA': '#d9e4d6', 'colorB': '#6f9c95', 'core': '#f4f2e6', 'coreAlpha': 0.5, 'glow': 0.14, 'spin': 0.004},
                {'type': 'crumble', 'asset': 'statue-pair', 'fit': 'rect', 'x': 0, 'y': 0.4, 'h': 8.8, 'region': [0.0, 0.0, 1.0, 0.86], 'grid': [22, 26], 'at': 0.6, 'dur': 1.8, 'dir': [1, -0.35], 'speed': 2.4, 'seed': 5}],
          art_or('statue-pair'), look='cortometraje'), P('crumble'))

# ---------------------------------------------------------------- cámara
ART = [{'type': 'image', 'asset': 'art-bg', 'fit': 'cover', 'overscan': 1.12, 'depth': -0.12}, {'type': 'image', 'asset': 'art-crew', 'fit': 'cover', 'overscan': 1.12, 'depth': 0.12},
       {'type': 'image', 'asset': 'art-sandbags', 'fit': 'cover', 'overscan': 1.12, 'depth': 0.32}]
row('camera.parallax', 'Cámara con paralaje', 'Láminas en capas (fondo, figuras, primer plano) con profundidades distintas: la cámara crea volumen 2.5D.', ['cámara'],
    scene(4, ART, art('art-bg', 'art-crew', 'art-sandbags'), cam=[{'t': 0, 'x': 0.8, 'y': 0.3, 'zoom': 1.04}, {'t': 4, 'x': -0.8, 'y': -0.1, 'zoom': 1.16, 'ease': 'inOutSine'}], look='poster'),
    params_of('scene', 'shots') if False else {'camera.keys': {'type': 'string', 'default': '[]', 'summary': '[{t, x, y, zoom, rot, ease}]'}, 'depth': {'type': 'number', 'default': 0, 'summary': 'paralaje por capa'}})
row('camera.shake', 'Sacudida de disparo', 'Cámara con sacudida determinista en el instante del disparo, con fogonazo.', ['cámara', 'disparo'],
    {**scene(2, ART + [{'type': 'flash', 'x': -7.1, 'y': -4.0, 'at': [0.3, 1.2], 'size': 4.2, 'dur': 0.3, 'rot': -35, 'depth': 0.12}], art('art-bg', 'art-crew', 'art-sandbags'), look='poster'),
     'shots': [{'id': 'demo', 'label': 'demo', 't0': 0, 't1': 2, 'camera': {'keys': [{'t': 0, 'x': -1.0, 'y': -0.5, 'zoom': 1.18}], 'shake': [{'at': 0.3, 'amp': 0.16, 'dur': 0.6}, {'at': 1.2, 'amp': 0.12, 'dur': 0.5}]}, 'layers': ART + [{'type': 'flash', 'x': -7.1, 'y': -4.0, 'at': [0.3, 1.2], 'size': 4.2, 'dur': 0.3, 'rot': -35, 'depth': 0.12}]}]},
    {'camera.shake': {'type': 'string', 'default': '[]', 'summary': '[{at, amp, dur}]'}})

row('layers.forge-workers', 'Forja secuencial', cat["layers"]["forge-workers"]["summary"], ['acción', 'forja', 'paralaje'],
    params=P("forge-workers"), scene_ref='showcase/examples/forge-workers.json')

# ---------------------------------------------------------------- transiciones
def tr_scene(tr):
    A_ = {'id': 'a', 'label': 'A', 't0': 0, 't1': 1.6, 'camera': {'keys': [{'t': 0, 'x': 0.2, 'y': 0, 'zoom': 1.04}, {'t': 1.6, 'x': -0.2, 'y': 0, 'zoom': 1.08}]},
          'layers': [{'type': 'image', 'asset': 'workers-bg', 'fit': 'cover', 'overscan': 1.1}, {'type': 'image', 'asset': 'workers-fg', 'fit': 'cover', 'overscan': 1.1}]}
    B_ = {'id': 'b', 'label': 'B', 't0': 0.8, 't1': 2.6, 'camera': {'keys': [{'t': 0, 'x': -0.2, 'y': 0, 'zoom': 1.04}, {'t': 1.8, 'x': 0.2, 'y': 0, 'zoom': 1.08}]},
          'layers': [{'type': 'image', 'asset': 'eagle-bg', 'fit': 'cover', 'overscan': 1.1}, {'type': 'image', 'asset': 'eagle-bird', 'fit': 'cover', 'overscan': 1.1}, {'type': 'image', 'asset': 'eagle-soldier', 'fit': 'cover', 'overscan': 1.1}]}
    s = scene(2.6, [], art('workers-bg', 'workers-fg', 'eagle-bg', 'eagle-bird', 'eagle-soldier', 'ocean-waves'), look='poster')
    s['shots'] = [A_, B_]; s['transitions'] = [{'t0': 0.8, 't1': 1.6, 'from': 'a', 'to': 'b', **tr}]
    return s
cloth = {'type': 'flag', 'x': 0, 'y': -7.5, 'w': 30, 'h': 16, 'rot': -8, 'cloth': {'field': '@red', 'ratio': 1.875}, 'pole': {'length': 0}, 'wind': {'amp': 0.12, 'freq': 0.8, 'speed': 1.2, 'droop': 0.0}, 'fixed': True, 'light': 1.4,
         'anim': [{'t': 0, 'x': 15}, {'t': 0.8, 'x': -30, 'ease': 'inOutCubic'}]}
TRS = [('crossfade', 'Fundido', {'type': 'crossfade'}), ('fade', 'Fundido a negro', {'type': 'fade', 'color': '#000000'}),
       ('ink', 'Mancha de tinta roja', {'type': 'ink', 'ink': '@red', 'dir': [0.9, 0.3]}), ('whip', 'Barrido', {'type': 'whip', 'angle': 0, 'length': 0.45}),
       ('zoomflash', 'Zoom con destello', {'type': 'zoomflash', 'flash': 0.8, 'length': 0.6}), ('startear', 'Desgarro en estrella', {'type': 'startear', 'center': [0.45, 0.5], 'rotation': 0.25}),
       ('blinds', 'Franjas de bandera', {'type': 'blinds', 'count': 13, 'stagger': 0.5, 'ease': 'linear'}),
       ('iris', 'Iris de noticiero', {'type': 'iris', 'ease': 'inOutCubic'}),
       ('glitch', 'Fallo de señal', {'type': 'glitch', 'ease': 'linear', 'seed': 2}),
       ('cut', 'Corte seco', {'type': 'cut', 'switch': 0.5}),
       ('cover-cloth', 'Telón de tela roja', {'type': 'cover', 'switch': 0.5, 'layers': [cloth]}),
       ('cover-flag', 'Telón de bandera nacional', {'type': 'cover', 'switch': 0.5, 'layers': [{**cloth, 'cloth': US48}]}),
       ('cover-pillar', 'Telón de pilar', {'type': 'cover', 'switch': 0.5, 'layers': [{'type': 'pillar', 'x': 0, 'y': 0, 'w': 9, 'h': 13, 'fixed': True, 'soft': 0.1, 'anim': [{'t': 0, 'x': 14}, {'t': 0.8, 'x': -14, 'ease': 'inOutSine'}]}]}),
       ('cover-waves', 'Telón de olas', {'type': 'cover', 'switch': 0.55, 'layers': [{'type': 'image', 'asset': 'ocean-waves', 'fit': 'cover', 'overscan': 1.6, 'fixed': True, 'anim': [{'t': 0, 'y': 14}, {'t': 0.8, 'y': -14, 'ease': 'inOutSine'}]}]})]
for key, label, tr in TRS:
    base = tr['type']
    row(f'transitions.{key}', label, cat['transitions'][base]['summary'], ['transición'], tr_scene(tr), params_of('transitions', base))

# ---------------------------------------------------------------- acabados
looks = json.load(open(E + '/presets/looks.json'))
for look in [k for k in looks if not k.startswith('_')]:
    row(f'finish.{look}', f'Acabado {look}', f'Gradación y película «{look}» (presets/looks.json) sobre la misma lámina.', ['acabado', 'color'],
        scene(3, [{'type': 'image', 'asset': 'workers-bg', 'fit': 'cover', 'overscan': 1.08}, {'type': 'image', 'asset': 'workers-fg', 'fit': 'cover', 'overscan': 1.08}],
              art('workers-bg', 'workers-fg'), cam=[{'t': 0, 'x': 0.2, 'y': 0, 'zoom': 1.02}, {'t': 3, 'x': -0.2, 'y': 0, 'zoom': 1.06}], look=look),
        {k: v for k, v in params_of('finish', None).items()} if False else {k: {'type': 'string', 'default': str(v), 'summary': ''} for k, v in looks[look].items()})

# ---------------------------------------------------------------- planos del video (sets)
for s in reel['shots']:
    row(f"sets.{s['id']}", s['label'], f"Plano del video de referencia ({s['t1'] - s['t0']:.2f} s): {', '.join(sorted({L['type'] for L in s['layers']}))}.", ['plano', 'sovereign-reel'],
        None, {}, section='sets', ref=s['id'], scene_ref='../sovereign-reel/assets/scene.json', shot=s['id'])

for path in EXTRA:
    proj = json.load(open(path)); pid = proj.get('id') or Path(path).resolve().parents[1].name
    for s in proj['shots']:
        row(f"sets.{pid}.{s['id']}", s['label'], f"Plano de {pid} ({s['t1'] - s['t0']:.2f} s): {', '.join(sorted({L['type'] for L in s['layers']}))}.", ['plano', pid],
            None, {}, section='sets', ref=f"{pid}/{s['id']}", scene_ref=f'{PROD}{pid}/assets/scene.json', shot=s['id'])

rows += [r for r in KEPT if r['name'] not in {x['name'] for x in rows}]
out = {'engine': 'sovereign', 'version': 1, 'components': rows}
json.dump(out, open(E + '/showcase/components.json', 'w'), ensure_ascii=False, indent=1)
print(len(rows), 'filas;', len(os.listdir(D)), 'demos')

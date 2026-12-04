#!/usr/bin/env python3
# MOLDE de 23 planos / 81 s (copia de sovereign-usa/work/build_scene.py).
# Para una nación nueva: copiar a <proyecto>/work/build_scene.py, cambiar nombres de láminas, bandera (US_FLAG),
# grupos del mapa, textos del cartel y del rótulo final, y mover los cortes a los golpes de la música nueva
# (tools/beats.py). t0/t1 de cada plano salen solos de las transiciones. Ver SKILL.md.
# Genera assets/scene.json (la fuente para editar a mano después es el JSON resultante).
# Uso: python3 work/build_scene.py   (desde cualquier carpeta)
#
# Música: «The Star-Spangled Banner», US Navy Band (dominio público). offset -3.0 → la música entra en t = 3 s
# (antes suena el redoble). Tiempo de video = tiempo de música + 3. Cortes en sus golpes (ver work/results/entrega-produccion.md).
import json, os
from pathlib import Path
P = str(Path(__file__).resolve().parents[1] / 'assets')
arts = sorted(f[:-5] for f in os.listdir(P + '/art') if f.endswith('.webp'))
assets = {a: f'art/{a}.webp' for a in arts if not a.endswith('-full')}
assets['leader'] = 'media/leader-1933.webp'


def img(a, **k): return {'type': 'image', 'asset': a, 'fit': 'cover', **k}
def cam(*keys, **extra): return {'keys': [dict(zip(('t', 'x', 'y', 'zoom', 'rot'), k[:5]), **({'ease': k[5]} if len(k) > 5 else {})) for k in keys], **extra}
def dust(seed, n=40, depth=0.4, **k): return {'type': 'particles', 'preset': 'dust', 'count': n, 'size': 0.035, 'alpha': 0.3, 'color': '#fff0d0', 'seed': seed, 'depth': depth, **k}


# Bandera de EE. UU. (48 estrellas, la de la guerra): 13 franjas + cantón 6 x 8.
STRIPES = ['@red', '#f4efe4'] * 6 + ['@red']
US_FLAG = {'ratio': 1.9, 'stripes': STRIPES, 'canton': {'color': '@blue', 'w': 0.4, 'h': 7 / 13, 'stars': {'rows': 6, 'cols': 8, 'stagger': False, 'size': 0.05, 'color': '#f4efe4'}}}
US_FLAG_SMALL = {**US_FLAG, 'canton': {**US_FLAG['canton'], 'stars': {'rows': 6, 'cols': 8, 'size': 0.05, 'color': '#f4efe4'}}}
WIND = {'amp': 0.42, 'freq': 1.55, 'speed': 1.05, 'droop': 0.14, 'curl': 0.35}

S = {}  # id -> plano (t0/t1 se calculan desde las transiciones)
ORDER = []
def shot(id, label, layers, camera, **k): S[id] = {'id': id, 'label': label, 'camera': camera, 'layers': layers, **k}; ORDER.append(id)

# ------------------------------------------------------------------ 1 · apertura (redoble + medallas)
shot('s01-medals', 'Medallas sobre seda azul', [
    img('medals-usa', overscan=1.14, sat=0.85, bright=-0.05, sway={'x': 0.05, 'y': 0.04, 'r': 0.3, 'freq': 0.3},
        anim=[{'t': 0, 'bias': 3.0}, {'t': 0.8, 'bias': 2.6}, {'t': 2.0, 'bias': 0.0, 'ease': 'inOutSine'}, {'t': 2.9, 'bias': 0.0}, {'t': 3.6, 'bias': 2.4, 'ease': 'inOutSine'}, {'t': 4.06, 'bias': 3.0}]),
    dust(3, 40, 0.3, alpha=0.35, color='#ffe2b0'),
], cam((0, 0.5, 0.25, 1.0, -2.2), (4.06, -0.35, -0.1, 1.14, 0.6, 'inOutSine')), portrait={'x': -1.6},
     finish={'grade': 'none', 'saturation': 0.9, 'warmth': 0.2, 'contrast': 1.08})

shot('s02-flag-skyline', 'Bandera sobre la ciudad al atardecer', [
    img('skyline-usa-sky', overscan=1.18, depth=-0.35, sat=0.5, contrast=1.06, bright=0.04, tint='#fff1e2'),
    {'type': 'squadron', 'color': '#2a1d16', 'size': 0.3, 'depth': -0.2, 'groups': [
        {'shape': 'v', 'count': 9, 'spacing': 0.42, 'from': [8.5, -3.0], 'to': [2.0, -4.0], 'dur': 5.5, 'rot': -6, 'flipX': True},
        {'shape': 'v', 'count': 7, 'spacing': 0.32, 'from': [10.5, -2.2], 'to': [4.5, -3.2], 'dur': 5.5, 'size': 0.22, 'rot': -6, 'flipX': True, 'delay': 0.3},
        {'shape': 'v', 'count': 5, 'spacing': 0.26, 'from': [7.0, -1.6], 'to': [1.8, -2.4], 'dur': 5.5, 'size': 0.17, 'rot': -5, 'flipX': True, 'delay': 0.6}]},
    img('skyline-usa-city', overscan=1.18, depth=0.05, sat=0.65),
    {'type': 'smoke', 'sources': [[-6.4, 1.1], [-1.6, 1.4], [3.2, 1.0]], 'color': '#4a3b30', 'alpha': 0.2, 'height': 3.5, 'width': 0.3, 'drift': 0.5, 'depth': 0.05},
    {'type': 'flag', 'x': -6.9, 'y': -0.4, 'w': 6.6, 'rot': -14, 'cloth': US_FLAG, 'pole': {'width': 0.12, 'length': 9, 'color': '#1d1511'}, 'wind': WIND, 'depth': 0.3, 'light': 1.6, 'gloss': 0.08},
    dust(5, 50, 0.5, size=0.03, color='#ffd9a0'),
], cam((0, 0.35, 0.25, 1.03, 0), (5.2, -0.25, -0.05, 1.12, 0)), portrait={'x': -3.0}, drift={'x': 0.05, 'y': 0.03, 'rot': 0.1}, finish={'saturation': 0.7})

# ------------------------------------------------------------------ 2 · la habitación (mismo molde que sovereign-reel)
shot('s03-room', 'Habitación: ventana, radio, foto, retrato y cartel', [
    {'type': 'solid', 'color': '#0b0806'},
    {'type': 'portal', 'shot': 's02-flag-skyline', 'fixed': True, 'fill': 'screen', 't1': 5.6, 'bias': 0.0, 'anim': [{'t': 0, 'bright': 0}, {'t': 2.3, 'bright': 0.05}]},
    img('room-bg', flipX=True, id='room', anim=[{'t': 0, 'bright': -0.45}, {'t': 1.45, 'bright': -0.36}, {'t': 2.85, 'bright': -0.1}, {'t': 3.4, 'bright': 0}]),
    {'type': 'rays', 'x': 5.0, 'y': -4.6, 'w': 18, 'h': 12, 'rot': 38, 'color': '#ffc27a', 'intensity': 0.12, 'count': 6, 'speed': 0.1, 'spread': 0.5},
    {'type': 'quad', 'parent': 'medallion', 'asset': 'leader', 'rel': [[0.22, 0.25], [0.78, 0.25], [0.78, 0.8], [0.22, 0.8]], 'sat': 0.0, 'tint': '#efdcc0', 'contrast': 1.1, 'crop': [0.1, 0.0, 0.9, 0.72]},
    img('prop-medallion', id='medallion', fit='rect', x=-6.3, y=-2.2, h=2.8),
    {'type': 'quad', 'parent': 'frame', 'asset': 'family-photo', 'rel': [[0.18, 0.16], [0.83, 0.18], [0.88, 0.8], [0.22, 0.84]], 'sat': 0.15, 'contrast': 1.05, 'depth': 0.1},
    img('prop-frame', id='frame', fit='rect', x=-3.9, y=1.55, w=4.7, depth=0.1, flipX=True),
    img('prop-radio', fit='rect', x=1.0, y=1.62, w=4.3, depth=0.06),
    img('prop-lamp', fit='rect', x=-10.9, y=1.0, h=3.2, depth=0.16),
    {'type': 'quad', 'texture': 'poster-main', 'depth': 0.12, 'shadow': {'opacity': 0.55, 'offset': [0.18, 0.12], 'soft': 0.08},
     'cornerKeys': [{'t': 0, 'c': [[-8.7, 1.95], [-6.2, 2.2], [-4.9, 4.75], [-8.8, 4.45]]},
                    {'t': 11.55, 'c': [[-8.7, 1.95], [-6.2, 2.2], [-4.9, 4.75], [-8.8, 4.45]]},
                    {'t': 12.4, 'c': [[-9.4, 0.2], [-4.6, 0.6], [-4.4, 5.6], [-9.6, 5.3]], 'ease': 'inCubic'}]},
    {'type': 'particles', 'preset': 'dust', 'count': 70, 'size': 0.03, 'alpha': 0.45, 'color': '#ffd59a', 'seed': 8, 'depth': 0.25, 'region': [-10, -4.5, 20, 9]},
], cam((0, 5.06, -0.95, 3.6, 0), (0.25, 5.08, -0.93, 3.45, 0), (0.45, 5.07, -0.9, 3.3, 0), (0.65, 4.96, -0.85, 2.9, 0), (0.85, 4.6, -0.55, 2.5, 0),
       (1.05, 4.3, -0.4, 2.3, 0), (1.25, 3.85, -0.15, 1.98, 0), (1.45, 3.55, 0.0, 1.82, 0), (1.85, 3.0, 0.1, 1.65, 0), (2.25, 2.7, 0.35, 1.55, 0),
       (2.85, 2.1, 0.7, 1.7, 0), (3.25, 1.4, 1.1, 2.0, 0), (4.15, 0.9, 1.45, 2.5, 0), (5.05, -0.4, 1.35, 2.35, 0), (5.95, -2.0, 1.1, 2.1, 0), (6.95, -3.0, 0.9, 2.0, 0),
       (8.05, -4.0, 0.4, 1.8, 0), (9.05, -5.2, 1.2, 1.75, 0), (9.85, -6.2, 1.9, 1.8, 0), (10.75, -6.9, 2.6, 2.1, 0), (11.45, -7.0, 2.9, 2.3, 0), (12.4, -7.0, 2.9, 2.7, 0, 'inCubic')),
     portrait={'zoom': 1.0}, finish={'grade': 'none', 'saturation': 0.82, 'warmth': 0.4, 'contrast': 1.08, 'vignette': 0.7})

# ------------------------------------------------------------------ 3 · el pueblo y el enemigo
shot('s04-rally', 'Cartel: el pueblo ante el Capitolio', [
    img('rally-bg', overscan=1.14, depth=-0.18),
    img('rally-fg', overscan=1.14, depth=0.16, sway={'x': 0.04, 'y': 0.03, 'r': 0.15, 'freq': 0.35}),
    dust(11),
], cam((0, 0.45, 0.3, 1.04, 0), (4.3, -0.35, -0.12, 1.15, 0)), portrait={'x': 2.6}, drift={'x': 0.04, 'y': 0.03, 'rot': 0.08})

shot('s05-gi-eagle', 'Cartel: soldado contra el águila', [
    img('gi-bg', overscan=1.12, depth=-0.12),
    {'type': 'smoke', 'sources': [[-5.6, 0.2], [-3.9, 0.4], [-2.2, 0.5]], 'color': '#3e332b', 'alpha': 0.45, 'height': 3.0, 'width': 0.25, 'drift': 0.8, 'depth': -0.12},
    img('eagle-bird', overscan=1.12, depth=0.3, tint='#8a8590', sat=0.4, anim=[{'t': 0, 'x': -0.7, 'y': -0.45, 's': 0.96}, {'t': 2.15, 'x': 0.25, 'y': 0.15, 's': 1.05}], pivot=[-3, -3]),
    img('gi-soldier', overscan=1.12, depth=0.16),
    {'type': 'flash', 'x': 0.75, 'y': -3.7, 'at': [0.45, 1.15], 'size': 1.6, 'dur': 0.18, 'rot': -25, 'depth': 0.16},
], cam((0, 0.4, 0.2, 1.03, 0), (2.15, -0.2, -0.1, 1.12, 0), shake=[{'at': 0.45, 'amp': 0.05, 'dur': 0.25}, {'at': 1.15, 'amp': 0.05, 'dur': 0.25}]), portrait={'x': 2.4})

shot('s06-riveter-serpent', 'Cartel: obrera del astillero contra la serpiente', [
    img('riveter-bg', overscan=1.12, depth=-0.12),
    {'type': 'smoke', 'sources': [[5.6, -0.6], [6.5, -0.9]], 'color': '#3e332b', 'alpha': 0.4, 'height': 2.6, 'width': 0.25, 'drift': -0.6, 'depth': -0.12},
    img('riveter-worker', overscan=1.12, depth=0.14, anim=[{'t': 0, 's': 1.0}, {'t': 2.4, 's': 1.03}], pivot=[0, 2]),
], cam((0, -0.3, 0.2, 1.03, 0), (2.4, 0.25, -0.1, 1.12, 0)), portrait={'x': -0.6})

shot('s07-ink-beach', 'Tinta roja y azul: asalto en la playa', [
    img('beach-bg', overscan=1.12, sat=0.25, bright=-0.06, contrast=1.1, depth=-0.1),
    img('ink-gi-a', overscan=1.0, depth=0.18, ink={'color': '@red', 'rough': 5, 'dir': [1, 0.2]}, anim=[{'t': 0.0, 'x': -1.2, 'reveal': 0}, {'t': 0.6, 'reveal': 1}, {'t': 3.0, 'x': 0.9, 'reveal': 1}]),
    img('ink-gi-b', overscan=1.1, depth=0.35, ink={'color': '@blue', 'rough': 6, 'dir': [-1, 0.1]}, t0=0.8, anim=[{'t': 0.8, 'x': 0.8, 'reveal': 0}, {'t': 1.4, 'reveal': 1}, {'t': 3.0, 'x': -0.3, 'reveal': 1}]),
    {'type': 'particles', 'preset': 'embers', 'count': 90, 'size': 0.05, 'color': '#ffb060', 'color2': '#ff5a20', 'alpha': 0.9, 'speed': 1.4, 'blend': 'add', 'region': [-8, -2, 16, 7], 'seed': 4},
    {'type': 'flash', 'x': 0.6, 'y': 2.6, 'at': [2.2], 'size': 4.5, 'dur': 0.35, 'stretch': 1.1},
], cam((0, -0.4, 0.2, 1.05, 0), (3.0, 0.4, -0.1, 1.14, 0)), portrait={'x': -3.2}, finish={'contrast': 1.12})

# ------------------------------------------------------------------ 4 · el líder (sección lenta del himno)
FLAGS_UP = [{'type': 'flag', 'x': x, 'y': y, 'w': w, 'rot': r, 'cloth': US_FLAG_SMALL, 'pole': {'width': 0.07, 'length': 12, 'color': '#2a1a12'},
             'wind': {'amp': 0.2, 'freq': 1.1, 'speed': 0.8, 'droop': 0.07}, 'seed': s, 'phase': s * 0.37, 'depth': d,
             'anim': [{'t': 0, 'x': -3.5, 'y': 8.0}, {'t': ti, 'x': -3.5, 'y': 8.0}, {'t': ti + 0.9, 'x': 0, 'y': 0, 'ease': 'outCubic'}], 'pivot': [x, y]}
            for (x, y, w, r, s, d, ti) in [(-9.4, -0.6, 4.2, -14, 1, 0.2, 0.2), (-8.0, 0.4, 4.6, -12, 2, 0.24, 0.4), (-6.4, 1.4, 4.8, -10, 3, 0.28, 0.6), (-4.6, 2.5, 5.0, -8, 4, 0.32, 0.8)]]
shot('s08-leader', 'Retrato del presidente con banderas', [
    {'type': 'sunburst', 'x': 1.6, 'y': 0.5, 'size': 40, 'count': 30, 'colorA': '#f1e1c0', 'colorB': '#d9b98a', 'core': '#fff7e6', 'coreAlpha': 0.6, 'glow': 0.2, 'spin': 0.004},
    {'type': 'image', 'asset': 'leader', 'fit': 'rect', 'x': 1.8, 'y': 0.9, 'h': 9.6, 'sat': 0.0, 'contrast': 1.15, 'tint': '#f1e2c8', 'mask': {'cx': 0.5, 'cy': 0.45, 'rx': 0.5, 'ry': 0.52, 'soft': 0.42}, 'depth': 0.06},
    *FLAGS_UP,
    {'type': 'flag', 'x': 4.4, 'y': -4.4, 'w': 7.0, 'rot': 8, 'cloth': US_FLAG, 'pole': {'length': 0}, 'wind': {'amp': 0.24, 'freq': 1.0, 'speed': 0.7, 'droop': 0.1}, 'seed': 7, 'depth': 0.25,
     'anim': [{'t': 0, 'x': 9, 'y': -2}, {'t': 1.5, 'x': 9, 'y': -2}, {'t': 2.4, 'x': 0, 'y': 0, 'ease': 'outCubic'}], 'portrait': {'x': 4.3, 'y': -6.2, 'w': 5.5}},
    dust(13, 30),
], cam((0, 0.2, 0.15, 1.02, 0), (5.9, -0.2, -0.05, 1.12, 0)), portrait={'x': 2.0}, drift={'x': 0.03, 'y': 0.02, 'rot': 0.06})

# ------------------------------------------------------------------ 5 · mar (sección lenta)
shot('s09-carrier', 'Portaaviones al atardecer', [
    img('carrier-bg', overscan=1.14, depth=-0.2, sat=0.8),
    {'type': 'squadron', 'asset': 'sprite-fighter', 'tint': '#3b2f27', 'bias': 0.6, 'depth': -0.1, 'groups': [
        {'shape': 'v', 'count': 5, 'spacing': 0.8, 'from': [-9.0, -3.2], 'to': [3.0, -3.9], 'dur': 4.0, 'size': 0.75, 'rot': 4, 'flipX': True}]},
    img('carrier-ship', overscan=1.14, depth=0.12, anim=[{'t': 0, 'x': 0.5, 'y': 0.05}, {'t': 2.0, 'y': -0.05}, {'t': 4.0, 'x': -0.4, 'y': 0.05}]),
    {'type': 'particles', 'preset': 'sparks', 'count': 60, 'size': 0.05, 'alpha': 0.5, 'color': '#fff4e0', 'speed': 0.6, 'region': [-2, 1.5, 8, 2.5], 'seed': 51, 'depth': 0.2},
    dust(53, 30),
], cam((0, -0.6, 0.1, 1.05, 0), (4.0, 0.5, -0.1, 1.13, 0)), portrait={'x': 0.8}, drift={'x': 0.05, 'y': 0.04, 'rot': 0.12}, finish={'saturation': 0.6})

shot('s10-submarine', 'Submarino bajo el agua', [
    {'type': 'solid', 'top': '#2d6a8a', 'bottom': '#04101a'},
    {'type': 'rays', 'x': -1.5, 'y': -5.6, 'w': 30, 'h': 18, 'rot': 12, 'color': '#b9e4ff', 'intensity': 0.26, 'count': 16, 'speed': 0.2, 'spread': 1.0, 'sharp': 1.0},
    {'type': 'particles', 'preset': 'dust', 'count': 120, 'size': 0.025, 'alpha': 0.4, 'color': '#cde9ff', 'seed': 23, 'depth': -0.1},
    img('sub-usa-fg', overscan=1.12, depth=0.14, anim=[{'t': 0, 'x': 0.7, 'y': -0.35}, {'t': 3.45, 'x': -0.5, 'y': 0.3}]),
    {'type': 'particles', 'preset': 'bubbles', 'count': 70, 'size': 0.12, 'alpha': 0.7, 'color': '#e6f6ff', 'speed': 1.2, 'region': [-7.5, -1.5, 4.0, 7.0], 'seed': 29, 'depth': 0.3},
], cam((0, 0.3, -0.2, 1.05, 2), (3.45, -0.2, 0.15, 1.12, 0)), portrait={'x': 0.5}, finish={'grade': 'none', 'saturation': 0.9, 'warmth': -0.2})

shot('s11-hands-torch', 'Manos con la antorcha y el pergamino', [
    {'type': 'sunburst', 'x': -0.5, 'y': 5.5, 'size': 42, 'count': 30, 'colorA': '#efd8a8', 'colorB': '#c99a5c', 'core': '#fff4dc', 'coreAlpha': 0.6, 'glow': 0.16, 'spin': -0.004},
    dust(31, 30),
    {'type': 'image', 'asset': 'hands-usa', 'fit': 'rect', 'x': 0, 'y': 0.4, 'h': 9.4, 'depth': 0.15,
     'anim': [{'t': 0, 'y': 0.9}, {'t': 1.2, 'y': 0.0, 'ease': 'outCubic'}], 'sway': {'x': 0.05, 'y': 0.04, 'r': 0.25, 'freq': 0.4}},
    {'type': 'particles', 'preset': 'embers', 'count': 60, 'size': 0.05, 'color': '#ffc070', 'color2': '#ff6a20', 'alpha': 0.9, 'speed': 1.1, 'blend': 'add', 'region': [-3.6, -5.5, 3.2, 3.0], 'seed': 33, 'depth': 0.15},
], cam((0, 0, 0.2, 1.02, 0), (4.0, -0.2, 0.0, 1.1, 0), (4.85, -2.6, -3.0, 2.6, -3, 'inCubic')), portrait={'x': -1.6})

# ------------------------------------------------------------------ 6 · el arsenal de la democracia (crescendo)
shot('s12-assembly', 'Línea de montaje de bombarderos', [
    img('assembly-bg', overscan=1.14, depth=-0.12),
    {'type': 'rays', 'x': -2.0, 'y': -4.8, 'w': 18, 'h': 12, 'rot': -18, 'color': '#ffcf8a', 'intensity': 0.2, 'count': 8, 'speed': 0.12, 'spread': 0.7},
    {'type': 'particles', 'preset': 'dust', 'count': 90, 'size': 0.03, 'alpha': 0.5, 'color': '#ffe0a8', 'seed': 37, 'depth': 0.1},
    {'type': 'particles', 'preset': 'sparks', 'count': 40, 'size': 0.04, 'alpha': 0.9, 'color': '#fff2c0', 'color2': '#ffa040', 'speed': 2.2, 'blend': 'add', 'region': [5.8, -2.8, 1.2, 1.6], 'seed': 39, 'depth': 0.14},
    img('assembly-workers', overscan=1.14, depth=0.14, anim=[{'t': 0, 'x': -0.25}, {'t': 4.15, 'x': 0.35}]),
    {'type': 'pillar', 'x': -6.9, 'y': 0, 'w': 1.6, 'h': 12, 'depth': 0.7, 'color': '#100c09', 'edge': '#4a3220'},
], cam((0, -0.9, 0.15, 1.06, 0), (4.15, 0.7, 0.0, 1.1, 0)), portrait={'x': 2.4})

shot('s13-battleship', 'Acorazado: andanada', [
    img('battleship-bg', overscan=1.14, depth=-0.18),
    img('battleship-ship', overscan=1.14, depth=0.12, anim=[{'t': 0, 'x': 0.3, 'y': 0.05}, {'t': 1.0, 'y': -0.06}, {'t': 2.75, 'x': -0.25, 'y': 0.05}]),
    {'type': 'smoke', 'sources': [[3.6, -2.4], [5.4, -2.9], [6.8, -3.0]], 'color': '#2e2824', 'alpha': 0.4, 'height': 2.6, 'width': 0.4, 'drift': 1.0, 'depth': 0.12},
    {'type': 'flash', 'x': 6.0, 'y': -2.3, 'at': [0.75, 1.75], 'size': 4.4, 'dur': 0.3, 'rot': -15, 'depth': 0.12},
    {'type': 'particles', 'preset': 'sparks', 'count': 50, 'size': 0.05, 'alpha': 0.6, 'color': '#fff4e0', 'speed': 0.7, 'region': [-6, 2.4, 12, 2.0], 'seed': 43, 'depth': 0.2},
], cam((0, 0.6, 0.2, 1.2, 4.0), (0.55, 0.15, 0.05, 1.1, 0.5, 'outCubic'), (2.75, -0.2, 0.0, 1.07, 0), shake=[{'at': 0.75, 'amp': 0.14, 'dur': 0.5}, {'at': 1.75, 'amp': 0.1, 'dur': 0.4}]), portrait={'x': 2.2})

shot('s14-airfield', 'Aeródromo y formaciones de bombarderos', [
    img('airfield-bg', overscan=1.14, depth=-0.2),
    {'type': 'squadron', 'asset': 'sprite-b17', 'tint': '#d8d2c6', 'bias': 0.6, 'depth': -0.05, 'groups': [
        {'shape': 'rows', 'count': 12, 'cols': 4, 'spacing': 1.25, 'from': [7.0, -1.2], 'to': [-1.5, -4.2], 'dur': 2.6, 'size': 1.0, 'rot': 8},
        {'shape': 'v', 'count': 7, 'spacing': 0.95, 'from': [10.0, -2.8], 'to': [2.0, -5.0], 'dur': 2.6, 'size': 0.7, 'rot': 8}]},
    img('airfield-fg', overscan=1.14, depth=0.18),
    {'type': 'squadron', 'asset': 'sprite-b17', 'depth': 0.35, 'groups': [{'shape': 'v', 'count': 3, 'spacing': 2.6, 'from': [9.0, -0.8], 'to': [-2.5, -5.0], 'dur': 2.5, 'size': 3.2, 'rot': 12}]},
], cam((0, 0.6, 0.6, 1.08, -2), (2.6, -0.6, -0.4, 1.15, 0)), portrait={'x': -2.2})

ROUNDEL = {'rings': [{'r': 1.0, 'color': '@blue'}], 'star': {'r': 0.95, 'color': '#f4efe4'}, 'bars': {'w': 0.5, 'h': 0.42, 'color': '#f4efe4', 'outline': '@red', 'outlineWidth': 0.07},
           'outline': {'color': '@red', 'width': 0.05}, 'wear': 0.25}
shot('s15-roundel-tanks', 'Insignia de la estrella y tanques', [
    {'type': 'sunburst', 'x': 0, 'y': -1.6, 'size': 40, 'count': 34, 'colorA': '#f1e1c0', 'colorB': '#d9b98a', 'core': '#fff7e6', 'coreAlpha': 0.85, 'glow': 0.25, 'spin': 0.006},
    {'type': 'roundel', 'x': 0, 'y': -2.0, 'size': 5.0, **ROUNDEL, 'depth': 0.02, 'anim': [{'t': 0, 's': 0.9, 'r': -6}, {'t': 2.65, 's': 1.0, 'r': 0}]},
    img('star-skyline', overscan=1.1, depth=0.05),
    img('tanks-usa', overscan=1.1, depth=0.16, anim=[{'t': 0, 'y': 0.2, 'x': 0.3}, {'t': 2.65, 'y': 0.0, 'x': -0.2}]),
    {'type': 'particles', 'preset': 'debris', 'at': 0.0, 'origin': [0, 4.4], 'angle': -90, 'cone': 2.6, 'speed': 1.6, 'gravity': -0.2, 'life': 2.8, 'count': 50, 'size': 0.6, 'color': '#b49a76', 'color2': '#7a6650', 'alpha': 0.35, 'seed': 45, 'depth': 0.2},
], cam((0, 0, 0.2, 1.03, 0), (2.65, 0, -0.05, 1.1, 0)), portrait={'x': 0})

shot('s16-landing', 'Lancha de desembarco: la rampa', [
    img('landing-bg', overscan=1.14, depth=-0.12, anim=[{'t': 0, 's': 1.0}, {'t': 2.7, 's': 1.06}]),
    {'type': 'flash', 'x': -3.0, 'y': -1.2, 'at': [0.5, 1.6], 'size': 1.4, 'dur': 0.25, 'depth': -0.12},
    {'type': 'flash', 'x': 3.6, 'y': -1.3, 'at': [1.05, 2.1], 'size': 1.2, 'dur': 0.25, 'depth': -0.12},
    img('landing-troops', overscan=1.14, depth=0.2, anim=[{'t': 0, 'y': 0.15, 's': 1.0}, {'t': 2.7, 'y': -0.1, 's': 1.04}]),
    {'type': 'particles', 'preset': 'debris', 'at': 0.25, 'origin': [-5.5, 0.6], 'angle': -80, 'cone': 0.9, 'speed': 5, 'gravity': 7, 'life': 1.4, 'count': 70, 'size': 0.14, 'color': '#e8eef0', 'color2': '#a9b8be', 'alpha': 0.6, 'seed': 47, 'depth': 0.25},
    {'type': 'particles', 'preset': 'debris', 'at': 1.2, 'origin': [5.6, 0.5], 'angle': -100, 'cone': 0.9, 'speed': 5, 'gravity': 7, 'life': 1.4, 'count': 70, 'size': 0.14, 'color': '#e8eef0', 'color2': '#a9b8be', 'alpha': 0.6, 'seed': 49, 'depth': 0.25},
], cam((0, 0, 0.3, 1.04, 0), (2.7, 0, 0.1, 1.14, 0), shake=[{'at': 0.5, 'amp': 0.06, 'dur': 0.4}, {'at': 1.6, 'amp': 0.06, 'dur': 0.4}], drift={'x': 0.06, 'y': 0.05, 'rot': 0.3}), portrait={'x': 0})

# ------------------------------------------------------------------ 7 · clímax
ART = [img('artillery-usa-bg', overscan=1.12, depth=-0.12), img('artillery-usa-crew', overscan=1.12, depth=0.12), img('artillery-usa-sandbags', overscan=1.12, depth=0.32)]
shot('s17-artillery', 'Dotación de artillería', ART + [dust(55)], cam((0, 0.3, 0.2, 1.04, 0), (1.9, -0.1, 0.0, 1.12, 0)), portrait={'x': 0.8})
shot('s18-artillery-fire', 'Disparo del obús', [dict(L) for L in ART] + [
    {'type': 'particles', 'preset': 'debris', 'at': 0.82, 'origin': [-7.5, -3.4], 'angle': -150, 'cone': 1.4, 'speed': 3, 'gravity': -0.5, 'life': 1.4, 'count': 60, 'size': 0.5, 'color': '#5a4d42', 'color2': '#2b241f', 'alpha': 0.55, 'seed': 57, 'depth': 0.12},
    {'type': 'flash', 'x': -7.6, 'y': -3.6, 'at': [0.75, 1.3], 'size': 4.2, 'dur': 0.3, 'rot': -35, 'depth': 0.12},
], cam((0, -1.2, -0.6, 1.2, -1), (1.75, -0.6, -0.3, 1.14, 0), shake=[{'at': 0.75, 'amp': 0.16, 'dur': 0.6}, {'at': 1.3, 'amp': 0.1, 'dur': 0.4}]), portrait={'x': -5.0})

# Izado de bandera: el mástil gira desde su base (pivot) y queda casi vertical.
BASE = [0.2, 2.5]
shot('s19-flag-raise', 'Izado de la bandera en la cima', [
    img('flagraise-bg', overscan=1.12, depth=-0.12),
    {'type': 'smoke', 'sources': [[4.4, 1.2], [5.9, 0.9], [-6.0, 1.4]], 'color': '#3a302a', 'alpha': 0.35, 'height': 3.2, 'width': 0.3, 'drift': 0.4, 'depth': -0.12},
    {'type': 'flag', 'x': BASE[0], 'y': BASE[1] - 7.5, 'w': 4.6, 'rot': 0, 'cloth': US_FLAG, 'pole': {'width': 0.11, 'length': 7.65, 'above': 0.15, 'color': '#2a1d15'},
     'wind': {'amp': 0.32, 'freq': 1.4, 'speed': 1.0, 'droop': 0.12, 'curl': 0.35}, 'light': 1.5, 'depth': 0.05, 'pivot': BASE,
     'anim': [{'t': 0, 'r': -62}, {'t': 0.3, 'r': -58}, {'t': 1.9, 'r': -4, 'ease': 'outCubic'}, {'t': 3.1, 'r': -2}]},
    img('flagraise-men', overscan=1.12, depth=0.14),
    dust(59, 40, 0.4, color='#ffe0b0'),
], cam((0, 0.0, 0.6, 1.12, 0), (3.1, 0.0, -0.2, 1.05, 0)), portrait={'x': 0.1}, drift={'x': 0.03, 'y': 0.02, 'rot': 0.05})

ALLIES = ['United Kingdom']
AXIS = ['Germany', 'France', 'Belgium', 'Netherlands', 'Luxembourg', 'Denmark', 'Austria', 'Czechia', 'Poland', 'Italy', 'Norway', 'Slovenia', 'Croatia', 'Hungary', 'Slovakia']
shot('s20-map-board', 'Tablero: del desembarco al Rin', [
    {'type': 'solid', 'top': '#0a0d16', 'bottom': '#020203'},
    {'type': 'particles', 'preset': 'dust', 'count': 120, 'size': 0.02, 'alpha': 0.7, 'color': '#dfe8ff', 'region': [-12, -6, 24, 3.5], 'drift': 0.0, 'fall': 0.0, 'seed': 61},
    {'type': 'mapboard', 'bbox': [[-9, 41], [21, 57]], 'angle': 0, 'sea': '#121318', 'land': '#3b3833', 'border': '#0b0a09',
     'groups': [{'id': 'allies', 'countries': ALLIES, 'color': '@blue', 'side': '#14132a', 'highlight': '#8c9be0'},
                {'id': 'axis', 'countries': AXIS, 'color': '#2b2927', 'side': '#0d0c0b', 'grid': {'color': '#e6e0d4', 'alpha': 0.55, 'size': 0.03, 'width': 2}}],
     'arrows': [{'path': [[-1.0, 49.3], [1.5, 48.9], [4.5, 49.6], [7.4, 50.3], [11.5, 51.6]], 't0': 0.5, 't1': 2.6, 'width': 0.032, 'color': '#e2343f', 'side': '#6a0f18'},
                {'path': [[5.9, 43.3], [5.0, 45.5], [6.0, 47.6], [8.0, 48.8]], 't0': 0.8, 't1': 2.7, 'width': 0.028, 'color': '#4f5fc4', 'side': '#1a1d4a'},
                {'path': [[-1.4, 50.8], [2.0, 51.2], [5.8, 51.8], [9.5, 52.6]], 't0': 1.1, 't1': 2.8, 'width': 0.024, 'color': '#e2343f', 'side': '#6a0f18'}],
     'tokens': [{'asset': 'token-usa', 'at': [-0.9, 48.6], 'height': 2.5, 'rise': {'at': 0.0, 'dur': 0.5}},
                {'asset': 'token-eagle', 'at': [12.8, 51.8], 'height': 2.1, 'break': {'at': 2.75, 'dur': 0.6, 'color': '#b8904c'}}],
     'corners': [[-10.5, -2.6], [10.5, -2.6], [17.5, 6.8], [-17.5, 6.8]], 'bias': 0.2},
], cam((0, 0.6, 0.6, 1.12, -2.5), (3.65, -0.2, 0.1, 1.2, 0)), portrait={'x': -1.2, 'zoom': 0.55}, finish={'warmth': 0.1, 'vignette': 0.75})

# Victoria: fuegos artificiales en el acorde final de la música (video 71,89 s).
NIGHT_T0 = 70.2
FW = [(71.89, -3.2, -2.6, '#ff5a5a', '#fff2d0'), (72.30, 3.4, -3.0, '#f4efe4', '#9fb4ff'), (72.90, 0.2, -3.4, '#7f95ff', '#ffffff'),
      (73.30, -5.6, -1.8, '#ffd27a', '#ff6a4a'), (73.55, 5.8, -2.2, '#ff6a6a', '#ffffff')]
shot('s21-victory-night', 'Noche de la victoria: reflectores y fuegos', [
    img('night-bg', overscan=1.12, depth=-0.1),
    {'type': 'searchlight', 'depth': -0.1, 'intensity': 0.4, 'beams': [
        {'x': -6.5, 'y': 1.6, 'angle': -22, 'sweep': {'amp': 10, 'freq': 0.22, 'phase': 0.0}}, {'x': -2.4, 'y': 1.8, 'angle': 8, 'sweep': {'amp': 12, 'freq': 0.18, 'phase': 1.7}},
        {'x': 2.2, 'y': 1.7, 'angle': -6, 'sweep': {'amp': 12, 'freq': 0.2, 'phase': 3.1}}, {'x': 6.4, 'y': 1.5, 'angle': 20, 'sweep': {'amp': 9, 'freq': 0.24, 'phase': 4.4}}],
     'portrait': {'beams': [{'x': -2.0, 'y': 1.7, 'angle': -14, 'sweep': {'amp': 9, 'freq': 0.22, 'phase': 0.0}}, {'x': 0.2, 'y': 1.8, 'angle': 4, 'sweep': {'amp': 10, 'freq': 0.18, 'phase': 1.7}},
                           {'x': 2.1, 'y': 1.6, 'angle': 14, 'sweep': {'amp': 9, 'freq': 0.24, 'phase': 3.1}}]}},
    {'type': 'particles', 'preset': 'fireworks', 'depth': -0.05, 'seed': 7, 'speed': 4.2, 'size': 0.07, 'count': 170, 'life': 2.4, 'bursts': [{'at': round(at - NIGHT_T0, 2), 'x': x, 'y': y, 'color': c1, 'color2': c2} for at, x, y, c1, c2 in FW],
     'portrait': {'speed': 2.8, 'bursts': [{'at': round(at - NIGHT_T0, 2), 'x': round(x * 0.32, 2), 'y': y - 0.6, 'color': c1, 'color2': c2} for at, x, y, c1, c2 in FW]}},
    dust(63, 50, 0.3, color='#d8e2ff', alpha=0.25),
], cam((0, 0, 0.3, 1.04, 0), (3.75, 0, -0.1, 1.12, 0)), portrait={'x': 0}, finish={'grade': 'none', 'saturation': 0.85, 'warmth': 0.05, 'contrast': 1.1})

shot('s22-finale', 'Obrero y soldado señalan el horizonte', [
    img('fin-usa-bg', overscan=1.12, depth=-0.18),
    {'type': 'squadron', 'asset': 'sprite-b17', 'tint': '#3b2f27', 'bias': 0.8, 'depth': -0.15, 'groups': [{'shape': 'v', 'count': 5, 'spacing': 0.7, 'from': [-2.5, -3.6], 'to': [-6.5, -4.3], 'dur': 3.4, 'size': 0.55, 'rot': -2}]},
    img('fin-usa-troops', overscan=1.12, depth=0.1),
    img('fin-usa-hero', overscan=1.12, depth=0.24),
    dust(65),
], cam((0, 4.2, -1.7, 2.0, 3), (0.75, 0.4, -0.2, 1.08, 0, 'outCubic'), (3.35, 0.1, 0.0, 1.03, 0)), portrait={'x': 2.6})

TITLE = [
    {'type': 'text', 'text': 'UNITED STATES', 'x': -3.6, 'y': -1.45, 'h': 1.25, 'color': '#f4efe4', 'stroke': '@ink', 'strokeWidth': 0.04, 'shadow': '#00000088', 'letterSpacing': 0.06,
     't0': 1.0, 'fadeIn': 0.6, 'anim': [{'t': 1.0, 'y': 0.25, 'o': 0}, {'t': 1.7, 'y': 0, 'o': 1, 'ease': 'outCubic'}], 'portrait': {'x': 2.9, 'y': -3.4, 'h': 0.72}},
    {'type': 'text', 'text': 'OF AMERICA', 'x': -3.6, 'y': -0.15, 'h': 0.95, 'color': '@red', 'stroke': '@ink', 'strokeWidth': 0.04, 'shadow': '#00000088', 'letterSpacing': 0.12,
     't0': 1.3, 'fadeIn': 0.6, 'anim': [{'t': 1.3, 'y': 0.25, 'o': 0}, {'t': 2.0, 'y': 0, 'o': 1, 'ease': 'outCubic'}], 'portrait': {'x': 2.9, 'y': -2.55, 'h': 0.55}},
    {'type': 'text', 'text': '1941 · 1945', 'x': -3.6, 'y': 0.95, 'h': 0.55, 'color': '#f4efe4', 'stroke': '@ink', 'strokeWidth': 0.04, 'letterSpacing': 0.3,
     't0': 1.9, 'fadeIn': 0.7, 'portrait': {'x': 2.9, 'y': -1.9, 'h': 0.36}},
]
shot('s23-liberty-title', 'Estatua de la Libertad y título', [
    img('liberty-bg', overscan=1.12, depth=-0.15),
    {'type': 'rays', 'x': 4.0, 'y': -4.8, 'w': 22, 'h': 14, 'rot': -24, 'color': '#ffd59a', 'intensity': 0.22, 'count': 9, 'speed': 0.1, 'spread': 0.8},
    img('liberty-statue', overscan=1.12, depth=0.1),
    {'type': 'particles', 'preset': 'embers', 'count': 30, 'size': 0.045, 'color': '#ffd080', 'color2': '#ff8a30', 'alpha': 0.8, 'speed': 0.6, 'blend': 'add', 'region': [3.4, -4.8, 1.6, 1.6], 'seed': 67, 'depth': 0.1},
    *TITLE,
    dust(69, 40, 0.4, color='#ffe8c0'),
], cam((0, 0.6, 0.2, 1.12, 0), (4.8, -0.2, 0.0, 1.03, 0)), portrait={'x': 3.0})

# ------------------------------------------------------------------ transiciones (cortes en golpes de la música; video = música + 3)
cloth = lambda x0, x1, rot, spec: {'type': 'flag', 'x': 0, 'y': -7.5, 'w': 30, 'h': 16, 'rot': rot, 'cloth': spec, 'pole': {'length': 0}, 'wind': {'amp': 0.12, 'freq': 0.8, 'speed': 1.2, 'droop': 0.0}, 'fixed': True, 'light': 1.4,
                                    'anim': [{'t': 0, 'x': x0}, {'t': 0.5, 'x': x1, 'ease': 'inOutCubic'}]}
pillar = lambda w, rot, dur: {'type': 'pillar', 'x': 0, 'y': 0, 'w': w, 'h': 13, 'fixed': True, 'soft': 0.1, 'rot': rot, 'anim': [{'t': 0, 'x': 14}, {'t': dur, 'x': -14, 'ease': 'inOutSine'}]}
transitions = [
    {'type': 'crossfade', 't0': 0.0, 't1': 0.8, 'from': None, 'to': 's01-medals', 'color': '#000000'},
    {'type': 'crossfade', 't0': 3.45, 't1': 4.06, 'from': 's01-medals', 'to': None, 'color': '#000000'},
    {'type': 'crossfade', 't0': 4.06, 't1': 4.7, 'from': None, 'to': 's02-flag-skyline', 'color': '#000000'},
    {'type': 'crossfade', 't0': 8.89, 't1': 9.26, 'from': 's02-flag-skyline', 'to': 's03-room'},
    {'type': 'zoomflash', 't0': 20.95, 't1': 21.29, 'from': 's03-room', 'to': 's04-rally', 'flash': 0.55, 'length': 0.6},
    {'type': 'blinds', 't0': 24.85, 't1': 25.45, 'from': 's04-rally', 'to': 's05-gi-eagle', 'count': 13, 'stagger': 0.5, 'ease': 'linear'},
    {'type': 'whip', 't0': 27.02, 't1': 27.32, 'from': 's05-gi-eagle', 'to': 's06-riveter-serpent', 'angle': 0, 'length': 0.4},
    {'type': 'ink', 't0': 28.95, 't1': 29.6, 'from': 's06-riveter-serpent', 'to': 's07-ink-beach', 'ink': '@blue', 'dir': [0.9, 0.3]},
    {'type': 'zoomflash', 't0': 31.6, 't1': 31.95, 'from': 's07-ink-beach', 'to': 's08-leader', 'flash': 1.0, 'length': 0.5},
    {'type': 'cover', 't0': 37.08, 't1': 37.58, 'from': 's08-leader', 'to': 's09-carrier', 'switch': 0.5, 'layers': [cloth(15, -30, -8, US_FLAG)]},
    {'type': 'cover', 't0': 40.65, 't1': 41.07, 'from': 's09-carrier', 'to': 's10-submarine', 'switch': 0.55,
     'layers': [{'type': 'image', 'asset': 'ocean-waves', 'fit': 'cover', 'overscan': 1.6, 'fixed': True, 'anim': [{'t': 0, 'y': 14}, {'t': 0.42, 'y': -14, 'ease': 'inOutSine'}]}]},
    {'type': 'startear', 't0': 43.5, 't1': 44.1, 'from': 's10-submarine', 'to': 's11-hands-torch', 'center': [0.45, 0.5], 'rotation': 0.25},
    {'type': 'whip', 't0': 48.05, 't1': 48.35, 'from': 's11-hands-torch', 'to': 's12-assembly', 'angle': 0, 'length': 0.5},
    {'type': 'cover', 't0': 51.78, 't1': 52.2, 'from': 's12-assembly', 'to': 's13-battleship', 'switch': 0.5, 'layers': [pillar(9, 0, 0.42)]},
    {'type': 'whip', 't0': 54.25, 't1': 54.55, 'from': 's13-battleship', 'to': 's14-airfield', 'angle': -20, 'length': 0.45},
    {'type': 'iris', 't0': 56.3, 't1': 56.9, 'from': 's14-airfield', 'to': 's15-roundel-tanks', 'ease': 'inOutCubic'},
    {'type': 'whip', 't0': 58.71, 't1': 59.0, 'from': 's15-roundel-tanks', 'to': 's16-landing', 'angle': 60, 'length': 0.45},
    {'type': 'zoomflash', 't0': 61.1, 't1': 61.4, 'from': 's16-landing', 'to': 's17-artillery', 'flash': 1.0, 'length': 0.5},
    {'type': 'zoomflash', 't0': 62.75, 't1': 63.0, 'from': 's17-artillery', 'to': 's18-artillery-fire', 'flash': 1.0, 'length': 0.6},
    {'type': 'whip', 't0': 64.22, 't1': 64.5, 'from': 's18-artillery-fire', 'to': 's19-flag-raise', 'angle': 0, 'length': 0.45},
    {'type': 'cover', 't0': 66.88, 't1': 67.3, 'from': 's19-flag-raise', 'to': 's20-map-board', 'switch': 0.5, 'layers': [cloth(15, -30, 8, {'field': '@red', 'ratio': 1.875})]},
    {'type': 'zoomflash', 't0': 70.2, 't1': 70.55, 'from': 's20-map-board', 'to': 's21-victory-night', 'flash': 0.7, 'length': 0.5},
    {'type': 'crossfade', 't0': 73.55, 't1': 73.95, 'from': 's21-victory-night', 'to': 's22-finale'},
    {'type': 'fade', 't0': 76.25, 't1': 76.95, 'from': 's22-finale', 'to': 's23-liberty-title', 'color': '#fff8ea', 'hold': 0.15},
    {'type': 'crossfade', 't0': 80.3, 't1': 81.0, 'from': 's23-liberty-title', 'to': None, 'color': '#000000'},
]
# t0/t1 de cada plano = entrada y salida de sus transiciones
for T in transitions:
    if T['to']: S[T['to']].setdefault('t0', T['t0'])
    if T['from']: S[T['from']]['t1'] = T['t1']
shots = []
for id in ORDER:
    s = S[id]; shots.append({'id': s['id'], 'label': s['label'], 't0': s['t0'], 't1': s['t1'], **{k: v for k, v in s.items() if k not in ('id', 'label', 't0', 't1')}})

scene = {
    'engine': 'sovereign', 'version': 1, 'id': 'sovereign-usa', 'title': 'Tierra de los libres — Estados Unidos',
    'reference': 'Fórmula de sovereign-reel (HOI4 «No Step Back») ampliada a 23 planos y 81 s',
    'duration': 81.0, 'fps': 30, 'palette': 'usa', 'finish': {'look': 'poster-rwb'},
    'audio': {'out': 'assets/song.mp3', 'music': {'src': 'audio/music.wav', 'offset': -3.0, 'gain_db': -1.0, 'fade_in': 0.0, 'fade_out': 1.2},
              'sfx': [
                  {'id': 'snare', 'at': 0.0, 'dur': 3.6, 'gain_db': -11}, {'id': 'timpani', 'at': 0.6, 'roll': 2.8, 'dur': 4.4, 'gain_db': -11},
                  {'id': 'cymbal', 'at': 1.95, 'swell': 1.45, 'gain_db': -18},
                  {'id': 'riser', 'at': 7.8, 'gain_db': -21}, {'id': 'whoosh', 'at': 20.9, 'gain_db': -16}, {'id': 'cloth', 'at': 24.85, 'gain_db': -15},
                  {'id': 'shot', 'at': 25.5, 'gain_db': -18}, {'id': 'shot', 'at': 26.2, 'gain_db': -20}, {'id': 'whoosh', 'at': 26.97, 'gain_db': -17},
                  {'id': 'whoosh', 'at': 28.9, 'gain_db': -19}, {'id': 'impact', 'at': 31.55, 'gain_db': -15}, {'id': 'cloth', 'at': 37.08, 'gain_db': -14},
                  {'id': 'drone', 'at': 37.6, 'dur': 3.2, 'hz': 82, 'gain_db': -25}, {'id': 'splash', 'at': 40.6, 'gain_db': -16}, {'id': 'tear', 'at': 43.5, 'gain_db': -15},
                  {'id': 'whoosh', 'at': 48.0, 'gain_db': -17}, {'id': 'whoosh', 'at': 51.75, 'gain_db': -17},
                  {'id': 'boom', 'at': 52.73, 'gain_db': -11}, {'id': 'boom', 'at': 53.73, 'gain_db': -14}, {'id': 'whoosh', 'at': 54.2, 'gain_db': -17},
                  {'id': 'drone', 'at': 54.45, 'gain_db': -21}, {'id': 'whoosh', 'at': 58.66, 'gain_db': -17}, {'id': 'splash', 'at': 59.2, 'gain_db': -17},
                  {'id': 'impact', 'at': 61.05, 'gain_db': -15}, {'id': 'boom', 'at': 63.5, 'gain_db': -9}, {'id': 'boom', 'at': 64.05, 'gain_db': -14},
                  {'id': 'whoosh', 'at': 64.18, 'gain_db': -17}, {'id': 'cloth', 'at': 64.75, 'gain_db': -14}, {'id': 'cloth', 'at': 66.88, 'gain_db': -14},
                  {'id': 'shatter', 'at': 69.65, 'gain_db': -15}, {'id': 'whoosh', 'at': 70.15, 'gain_db': -17},
                  *[{'id': 'firework', 'at': round(at - 0.7, 2), 'seed': 15 + i, 'gain_db': -13 if i == 0 else -17} for i, (at, *_r) in enumerate(FW)],
                  {'id': 'timpani', 'at': 76.25, 'roll': 0.0, 'dur': 3.0, 'gain_db': -12}, {'id': 'bell', 'at': 76.5, 'gain_db': -13}, {'id': 'bell', 'at': 78.6, 'gain_db': -17}]},
    'assets': assets,
    'textures': {'poster-main': {'type': 'poster', 'width': 1100, 'height': 1500, 'frame': [0.07, 0.05, 0.86, 0.73], 'paper': '@paperLight', 'age': 0.6,
                                 'layers': [{'image': 'rally-bg', 'ax': 0.62}, {'image': 'rally-fg', 'ax': 0.62}],
                                 'emblems': [{'id': 'star', 'x': 0.14, 'y': 0.12, 'size': 0.14, 'color': '@blue'}],
                                 'headline': {'text': 'UNITED WE STAND', 'size': 0.092, 'y': 0.885, 'rot': -2.5, 'color': '@red', 'letterSpacing': 0.02}}},
    'shots': shots, 'transitions': transitions,
}
json.dump(scene, open(P + '/scene.json', 'w'), ensure_ascii=False, indent=1)
print(len(shots), 'planos', len(transitions), 'transiciones', len(assets), 'medios', 'duración', scene['duration'])

#!/usr/bin/env python3
# Genera assets/scene.json del demo sovereign-reel (script de trabajo; la fuente para editar es el JSON resultante).
# Uso: python3 work/build_scene.py   (desde cualquier carpeta)
import json, os
from pathlib import Path
P = str(Path(__file__).resolve().parents[1] / 'assets')
arts = sorted(f[:-5] for f in os.listdir(P + '/art') if f.endswith('.webp'))
assets = {a: f'art/{a}.webp' for a in arts if not a.endswith('-full')}
assets['leader'] = 'media/leader-1942.webp'

def img(a, **k): return {'type': 'image', 'asset': a, 'fit': 'cover', **k}
def cam(*keys, **extra): return {'keys': [dict(zip(('t', 'x', 'y', 'zoom', 'rot'), k[:5]), **({'ease': k[5]} if len(k) > 5 else {})) for k in keys], **extra}
RED = '@red'
SOVIET_FLAG = {'field': '@red', 'ratio': 2, 'emblems': [{'id': 'star-outline', 'x': 0.17, 'y': 0.14, 'size': 0.15, 'color': '@gold'}, {'id': 'hammer-sickle', 'x': 0.165, 'y': 0.37, 'size': 0.36, 'color': '@gold'}]}
PLAIN = {'field': '@red', 'ratio': 1.5}
shots = []
def shot(id, label, t0, t1, layers, camera, **k): shots.append({'id': id, 'label': label, 't0': t0, 't1': t1, 'camera': camera, 'layers': layers, **k})

shot('s01-medals', 'Medallas sobre tela roja', 0.0, 3.45, [
    img('medals', overscan=1.14, sat=0.8, bright=-0.06, sway={'x': 0.05, 'y': 0.04, 'r': 0.3, 'freq': 0.3},
        anim=[{'t': 0, 'bias': 3.0}, {'t': 0.5, 'bias': 2.6}, {'t': 1.25, 'bias': 0.0, 'ease': 'inOutSine'}, {'t': 2.0, 'bias': 0.0}, {'t': 2.7, 'bias': 2.6, 'ease': 'inOutSine'}, {'t': 3.45, 'bias': 3.0}]),
    {'type': 'particles', 'preset': 'dust', 'count': 40, 'size': 0.035, 'alpha': 0.35, 'color': '#ffe2b0', 'seed': 3, 'depth': 0.3},
], cam((0, 0.5, 0.25, 1.0, -2.2), (3.45, -0.35, -0.1, 1.13, 0.6, 'inOutSine')), focus=0, portrait={'x': -1.2}, finish={'grade': 'none', 'saturation': 0.85, 'warmth': 0.25, 'contrast': 1.08})

shot('s02-flag-skyline', 'Bandera sobre la ciudad', 3.45, 8.0, [
    img('skyline-sky', overscan=1.18, depth=-0.35, sat=0.42, contrast=1.06, bright=0.05, tint='#fff1e2'),
    {'type': 'squadron', 'color': '#2a1d16', 'size': 0.3, 'groups': [
        {'shape': 'v', 'count': 9, 'spacing': 0.42, 'from': [8.5, -3.0], 'to': [2.0, -4.0], 'dur': 5.5, 'rot': -6, 'flipX': True},
        {'shape': 'v', 'count': 7, 'spacing': 0.32, 'from': [10.5, -2.2], 'to': [4.5, -3.2], 'dur': 5.5, 'size': 0.22, 'rot': -6, 'flipX': True, 'delay': 0.3},
        {'shape': 'v', 'count': 5, 'spacing': 0.26, 'from': [7.0, -1.6], 'to': [1.8, -2.4], 'dur': 5.5, 'size': 0.17, 'rot': -5, 'flipX': True, 'delay': 0.6}], 'depth': -0.2},
    img('skyline-city', overscan=1.18, depth=0.05, sat=0.6),
    {'type': 'smoke', 'sources': [[2.6, 1.4], [5.8, 1.6], [-4.8, 1.8]], 'color': '#4a3b30', 'alpha': 0.22, 'height': 3.5, 'width': 0.3, 'drift': 0.5, 'depth': 0.05},
    {'type': 'flag', 'x': -6.9, 'y': -0.4, 'w': 6.6, 'rot': -14, 'cloth': SOVIET_FLAG, 'pole': {'width': 0.12, 'length': 9, 'color': '#1d1511'}, 'wind': {'amp': 0.42, 'freq': 1.55, 'speed': 1.05, 'droop': 0.14, 'curl': 0.35}, 'depth': 0.3, 'light': 1.6, 'gloss': 0.08},
    {'type': 'particles', 'preset': 'dust', 'count': 50, 'size': 0.03, 'alpha': 0.3, 'color': '#ffd9a0', 'seed': 5, 'depth': 0.5},
], cam((0, 0.35, 0.25, 1.03, 0), (4.55, -0.25, -0.05, 1.12, 0)), portrait={'x': -3.0}, drift={'x': 0.05, 'y': 0.03, 'rot': 0.1}, finish={'saturation': 0.7})

# Habitación (imagen espejada: ventana a la derecha, se recorre hacia la izquierda como en la referencia)
ROOM = 7.55
shot('s03-room', 'Habitación: ventana, radio, foto y cartel', ROOM, 19.95, [
    {'type': 'solid', 'color': '#0b0806'},
    {'type': 'portal', 'shot': 's02-flag-skyline', 'fixed': True, 'fill': 'screen', 't1': 5.6, 'bias': 0.0, 'anim': [{'t': 0, 'bright': 0}, {'t': 2.3, 'bright': 0.05}]},
    img('room-bg', flipX=True, id='room', anim=[{'t': 0, 'bright': -0.45}, {'t': 1.45, 'bright': -0.36}, {'t': 2.85, 'bright': -0.1}, {'t': 3.4, 'bright': 0}]),
    {'type': 'rays', 'x': 5.0, 'y': -4.6, 'w': 18, 'h': 12, 'rot': 38, 'color': '#ffc27a', 'intensity': 0.12, 'count': 6, 'speed': 0.1, 'spread': 0.5},
    {'type': 'quad', 'parent': 'medallion', 'asset': 'leader', 'rel': [[0.22, 0.25], [0.78, 0.25], [0.78, 0.8], [0.22, 0.8]], 'sat': 0.0, 'tint': '#efdcc0', 'contrast': 1.1, 'crop': [0.05, 0.02, 0.95, 0.72]},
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

shot('s04-workers', 'Cartel: obreros y catedral', 19.77, 23.95, [
    img('workers-bg', overscan=1.14, depth=-0.18),
    img('workers-fg', overscan=1.14, depth=0.16, sway={'x': 0.04, 'y': 0.03, 'r': 0.15, 'freq': 0.35}),
    {'type': 'particles', 'preset': 'dust', 'count': 40, 'size': 0.03, 'alpha': 0.3, 'color': '#fff0d0', 'seed': 11, 'depth': 0.4},
], cam((0, 0.45, 0.3, 1.04, 0), (4.2, -0.35, -0.12, 1.15, 0)), portrait={'x': 2.2}, drift={'x': 0.04, 'y': 0.03, 'rot': 0.08})

shot('s05-soldier-eagle', 'Cartel: soldado contra el águila', 23.7, 25.8, [
    img('eagle-bg', overscan=1.12, depth=-0.12),
    {'type': 'smoke', 'sources': [[-6.6, -1.6], [-5.5, -1.9]], 'color': '#3e332b', 'alpha': 0.5, 'height': 3.0, 'width': 0.25, 'drift': 0.8, 'depth': -0.12},
    img('eagle-bird', overscan=1.12, depth=0.3, anim=[{'t': 0, 'x': -0.7, 'y': -0.45, 's': 0.96}, {'t': 2.1, 'x': 0.25, 'y': 0.15, 's': 1.05}], pivot=[-3, -3]),
    img('eagle-soldier', overscan=1.12, depth=0.16),
    {'type': 'flash', 'x': 1.45, 'y': -1.5, 'at': [0.55, 1.35], 'size': 1.6, 'dur': 0.18, 'rot': -25, 'depth': 0.16},
], cam((0, 0.4, 0.2, 1.03, 0), (2.1, -0.2, -0.1, 1.12, 0)), portrait={'x': 2.5}, shake=None)

shot('s06-worker-serpent', 'Cartel: obrero y serpiente', 25.6, 27.75, [
    img('serpent-bg', overscan=1.12, depth=-0.12),
    {'type': 'smoke', 'sources': [[-7.1, -2.6], [-6.0, -2.9], [-4.9, -2.4]], 'color': '#3e332b', 'alpha': 0.45, 'height': 2.8, 'width': 0.25, 'drift': 0.9, 'depth': -0.12},
    img('serpent-worker', overscan=1.12, depth=0.14, anim=[{'t': 0, 's': 1.0}, {'t': 2.1, 's': 1.025}], pivot=[0, 2]),
], cam((0, -0.3, 0.2, 1.03, 0), (2.15, 0.25, -0.1, 1.12, 0)), portrait={'x': -0.4})

shot('s07-ink-battle', 'Tinta roja: combate en ruinas', 27.3, 29.9, [
    img('ruins-bg', overscan=1.12, sat=0.25, bright=-0.08, contrast=1.1, depth=-0.1),
    img('ink-soldiers-a', overscan=1.0, depth=0.18, ink={'color': '@red', 'rough': 5, 'dir': [1, 0.2]}, anim=[{'t': 0.0, 'x': -1.2, 'reveal': 0}, {'t': 0.6, 'reveal': 1}, {'t': 2.6, 'x': 0.8, 'reveal': 1}]),
    img('ink-soldiers-b', overscan=1.1, depth=0.35, ink={'color': '@red', 'rough': 6, 'dir': [-1, 0.1]}, t0=0.7, anim=[{'t': 0.7, 'x': 0.8, 'reveal': 0}, {'t': 1.3, 'reveal': 1}, {'t': 2.6, 'x': -0.3, 'reveal': 1}]),
    {'type': 'particles', 'preset': 'embers', 'count': 90, 'size': 0.05, 'color': '#ffb060', 'color2': '#ff5a20', 'alpha': 0.9, 'speed': 1.4, 'blend': 'add', 'region': [-8, -2, 16, 7], 'seed': 4},
    {'type': 'flash', 'x': 0.6, 'y': 2.6, 'at': [1.95], 'size': 4.5, 'dur': 0.35, 'stretch': 1.1},
], cam((0, -0.4, 0.2, 1.05, 0), (2.6, 0.4, -0.1, 1.14, 0)), portrait={'x': 0.0}, finish={'contrast': 1.12})

shot('s08-leader', 'Retrato del líder con banderas', 29.75, 34.5, [
    img('leader-bg', overscan=1.1, depth=-0.1),
    {'type': 'image', 'asset': 'leader', 'fit': 'rect', 'x': 1.6, 'y': 1.0, 'h': 10.2, 'sat': 0.0, 'contrast': 1.18, 'tint': '#f1e2c8', 'mask': {'cx': 0.5, 'cy': 0.48, 'rx': 0.55, 'ry': 0.56, 'soft': 0.45}, 'depth': 0.06},
    *[{'type': 'flag', 'x': x, 'y': y, 'w': w, 'rot': r, 'cloth': PLAIN, 'pole': {'width': 0.07, 'length': 12, 'color': '#2a1a12'}, 'wind': {'amp': 0.2, 'freq': 1.1, 'speed': 0.8, 'droop': 0.07}, 'seed': s, 'phase': s * 0.37, 'depth': d,
       'anim': [{'t': 0, 'x': -3.5, 'y': 8.0}, {'t': ti, 'x': -3.5, 'y': 8.0}, {'t': ti + 0.9, 'x': 0, 'y': 0, 'ease': 'outCubic'}], 'pivot': [x, y]}
      for (x, y, w, r, s, d, ti) in [(-9.4, -0.6, 4.2, -14, 1, 0.2, 0.0), (-8.0, 0.4, 4.6, -12, 2, 0.24, 0.15), (-6.4, 1.4, 4.8, -10, 3, 0.28, 0.3), (-4.6, 2.5, 5.0, -8, 4, 0.32, 0.45)]],
    {'type': 'flag', 'x': 4.2, 'y': -4.2, 'w': 7.0, 'rot': 8, 'cloth': PLAIN, 'pole': {'length': 0}, 'wind': {'amp': 0.24, 'freq': 1.0, 'speed': 0.7, 'droop': 0.1}, 'seed': 7, 'depth': 0.25,
     'anim': [{'t': 0, 'x': 9, 'y': -2}, {'t': 1.15, 'x': 9, 'y': -2}, {'t': 1.9, 'x': 0, 'y': 0, 'ease': 'outCubic'}], 'portrait': {'x': 4.0, 'y': -6.0, 'w': 5.5}},
], cam((0, 0.2, 0.15, 1.02, 0), (4.75, -0.2, -0.05, 1.1, 0)), portrait={'x': 3.6}, drift={'x': 0.03, 'y': 0.02, 'rot': 0.06})

shot('s09-factory', 'Fábrica de proyectiles', 34.35, 38.2, [
    img('factory-bg', overscan=1.14, depth=-0.12),
    {'type': 'rays', 'x': -6.5, 'y': -4.8, 'w': 16, 'h': 12, 'rot': -30, 'color': '#ffcf8a', 'intensity': 0.18, 'count': 7, 'speed': 0.12, 'spread': 0.6},
    {'type': 'particles', 'preset': 'dust', 'count': 90, 'size': 0.03, 'alpha': 0.5, 'color': '#ffe0a8', 'seed': 13, 'depth': 0.1},
    img('factory-workers', overscan=1.14, depth=0.14, anim=[{'t': 0, 'x': -0.25}, {'t': 3.8, 'x': 0.35}]),
    {'type': 'pillar', 'x': -6.9, 'y': 0, 'w': 1.6, 'h': 12, 'depth': 0.7, 'color': '#100c09', 'edge': '#4a3220'},
], cam((0, -0.9, 0.15, 1.06, 0), (3.85, 0.7, 0.0, 1.1, 0)), portrait={'x': 1.0})

shot('s10-railway-gun', 'Cañón ferroviario', 37.95, 40.95, [
    img('rail-bg', overscan=1.14, depth=-0.15),
    {'type': 'smoke', 'sources': [[-5.2, -0.4], [-3.0, -0.5], [-0.6, -0.45], [1.8, -0.5], [4.2, -0.55], [6.4, -0.4], [7.6, -0.6]], 'color': '#3b3029', 'alpha': 0.5, 'height': 3.6, 'width': 0.22, 'drift': 0.7, 'depth': -0.15},
    img('rail-gun', overscan=1.14, depth=0.16, anim=[{'t': 0, 'x': 0.3}, {'t': 3.0, 'x': -0.2}]),
    {'type': 'particles', 'preset': 'dust', 'count': 40, 'size': 0.035, 'alpha': 0.35, 'color': '#ffe0a8', 'seed': 17, 'depth': 0.35},
], cam((0, 0.6, 0.2, 1.22, 5.0), (0.55, 0.15, 0.05, 1.1, 0.5, 'outCubic'), (3.0, -0.2, 0.0, 1.07, 0)), portrait={'x': -2.5})

shot('s11-aircraft-crane', 'Escuadrillas y grúa', 40.75, 42.98, [
    img('crane-bg', overscan=1.14, depth=-0.2),
    {'type': 'squadron', 'asset': 'sprite-bomber', 'tint': '#d8d2c6', 'bias': 0.6, 'depth': -0.05, 'groups': [
        {'shape': 'rows', 'count': 12, 'cols': 4, 'spacing': 1.25, 'from': [6.0, 0.6], 'to': [0.2, -2.8], 'dur': 2.4, 'size': 1.05, 'rot': -14, 'flipX': True},
        {'shape': 'v', 'count': 7, 'spacing': 0.95, 'from': [8.5, -1.6], 'to': [3.0, -4.6], 'dur': 2.4, 'size': 0.75, 'rot': -14, 'flipX': True},
        {'shape': 'v', 'count': 5, 'spacing': 0.7, 'from': [2.5, 1.8], 'to': [-3.0, -1.6], 'dur': 2.4, 'size': 0.6, 'rot': -14, 'flipX': True}]},
    img('crane-fg', overscan=1.14, depth=0.18),
    {'type': 'squadron', 'asset': 'sprite-bomber', 'depth': 0.35, 'groups': [
        {'shape': 'v', 'count': 3, 'spacing': 2.6, 'from': [8.0, 2.4], 'to': [-1.5, -2.6], 'dur': 2.3, 'size': 3.0, 'rot': -18, 'flipX': True}]},
], cam((0, 0.6, 0.6, 1.08, -2), (2.23, -0.6, -0.4, 1.15, 0)), portrait={'x': 1.5})

shot('s12-star-tanks', 'Estrella roja y tanques', 42.8, 44.62, [
    {'type': 'sunburst', 'x': 0, 'y': -1.6, 'size': 40, 'count': 34, 'colorA': '#f1e1c0', 'colorB': '#d9b98a', 'core': '#fff7e6', 'coreAlpha': 0.85, 'glow': 0.25, 'spin': 0.006},
    {'type': 'star', 'x': 0, 'y': -1.9, 'size': 6.2, 'light': '@red', 'dark': '@redDark', 'depth': 0.02, 'anim': [{'t': 0, 's': 0.94}, {'t': 1.8, 's': 1.0}]},
    img('star-skyline', overscan=1.1, depth=0.05),
    img('star-tanks', overscan=1.1, depth=0.16, anim=[{'t': 0, 'y': 0.15}, {'t': 1.8, 'y': 0.0}]),
    {'type': 'particles', 'preset': 'dust', 'count': 30, 'size': 0.035, 'alpha': 0.3, 'color': '#fff2d8', 'seed': 19, 'depth': 0.4},
], cam((0, 0, 0.2, 1.03, 0), (1.82, 0, -0.05, 1.1, 0)), portrait={'x': 0})

shot('s13-submarine', 'Submarino bajo el agua', 44.4, 46.5, [
    {'type': 'solid', 'top': '#2d6a8a', 'bottom': '#04101a'},
    {'type': 'rays', 'x': -1.5, 'y': -5.6, 'w': 30, 'h': 18, 'rot': 12, 'color': '#b9e4ff', 'intensity': 0.26, 'count': 16, 'speed': 0.2, 'spread': 1.0, 'sharp': 1.0},
    {'type': 'particles', 'preset': 'dust', 'count': 120, 'size': 0.025, 'alpha': 0.4, 'color': '#cde9ff', 'seed': 23, 'depth': -0.1},
    img('sub-fg', overscan=1.12, depth=0.14, anim=[{'t': 0, 'x': 0.6, 'y': -0.35}, {'t': 2.1, 'x': -0.4, 'y': 0.3}]),
    {'type': 'particles', 'preset': 'bubbles', 'count': 70, 'size': 0.12, 'alpha': 0.7, 'color': '#e6f6ff', 'speed': 1.2, 'region': [3.0, -3.5, 4.0, 7.0], 'seed': 29, 'depth': 0.3},
], cam((0, 0.3, -0.2, 1.05, 2), (2.1, -0.2, 0.15, 1.12, 0)), portrait={'x': 0.5}, finish={'grade': 'none', 'saturation': 0.9, 'warmth': -0.2})

shot('s14-hands-book', 'Manos con martillo y libro', 46.2, 50.4, [
    {'type': 'sunburst', 'x': -0.5, 'y': 5.5, 'size': 42, 'count': 30, 'colorA': '#efd8a8', 'colorB': '#c99a5c', 'core': '#fff4dc', 'coreAlpha': 0.6, 'glow': 0.16, 'spin': -0.004},
    {'type': 'particles', 'preset': 'dust', 'count': 30, 'size': 0.035, 'alpha': 0.35, 'color': '#fff2d8', 'seed': 31},
    img('hands-fg', overscan=1.06, depth=0.15, anim=[{'t': 0, 'y': 0.9}, {'t': 1.2, 'y': 0.0, 'ease': 'outCubic'}], sway={'x': 0.05, 'y': 0.04, 'r': 0.25, 'freq': 0.4}),
], cam((0, 0, 0.2, 1.02, 0), (3.4, -0.2, 0.0, 1.1, 0), (4.2, 3.4, -1.7, 2.7, 3, 'inCubic')), portrait={'x': 2.0})

ART = [
    img('art-bg', overscan=1.12, depth=-0.12),
    img('art-crew', overscan=1.12, depth=0.12),
    img('art-sandbags', overscan=1.12, depth=0.32),
]
shot('s15-artillery', 'Dotación de artillería', 50.2, 51.8, ART + [
    {'type': 'particles', 'preset': 'dust', 'count': 40, 'size': 0.035, 'alpha': 0.3, 'color': '#fff0d0', 'seed': 37, 'depth': 0.4},
], cam((0, 0.3, 0.2, 1.04, 0), (1.6, -0.1, 0.0, 1.12, 0)), portrait={'x': 1.0})
shot('s16-artillery-fire', 'Disparo del cañón', 51.65, 53.45, [dict(L) for L in ART] + [
    {'type': 'flash', 'x': -7.1, 'y': -4.0, 'at': [0.32, 0.95], 'size': 4.2, 'dur': 0.3, 'rot': -35, 'depth': 0.12},
    {'type': 'particles', 'preset': 'debris', 'at': 0.32, 'origin': [-7.0, -3.8], 'angle': -150, 'cone': 1.4, 'speed': 3, 'gravity': -0.5, 'life': 1.4, 'count': 60, 'size': 0.5, 'color': '#5a4d42', 'color2': '#2b241f', 'alpha': 0.55, 'seed': 41, 'depth': 0.12},
], cam((0, -1.2, -0.6, 1.2, -1), (1.8, -0.6, -0.3, 1.14, 0), shake=[{'at': 0.32, 'amp': 0.16, 'dur': 0.6}, {'at': 0.95, 'amp': 0.1, 'dur': 0.4}]), portrait={'x': -1.5})

USSR = ['Russia', 'Ukraine', 'Belarus', 'Lithuania', 'Latvia', 'Estonia', 'Moldova', 'Georgia', 'Armenia', 'Azerbaijan', 'Kazakhstan']
AXIS = ['Germany', 'Poland', 'Austria', 'Czechia', 'Slovakia', 'Hungary', 'Romania', 'Bulgaria', 'Netherlands', 'Belgium', 'Luxembourg', 'France', 'Denmark', 'Norway', 'Italy', 'Slovenia', 'Croatia', 'Serbia', 'Bosnia and Herz.', 'Montenegro', 'Albania', 'Greece', 'North Macedonia', 'Finland']
shot('s17-map-board', 'Tablero: contraofensiva', 53.3, 56.85, [
    {'type': 'solid', 'top': '#0a0d16', 'bottom': '#020203'},
    {'type': 'particles', 'preset': 'dust', 'count': 120, 'size': 0.02, 'alpha': 0.7, 'color': '#dfe8ff', 'region': [-12, -6, 24, 3.5], 'drift': 0.0, 'fall': 0.0, 'seed': 43},
    {'type': 'mapboard', 'bbox': [[4, 40], [58, 62]], 'angle': -90, 'sea': '#121318', 'land': '#3b3833', 'border': '#0b0a09',
     'groups': [{'id': 'soviet', 'countries': USSR, 'color': '@red', 'side': '#4a0806', 'highlight': '#ff8a70'},
                {'id': 'axis', 'countries': AXIS, 'color': '#2b2927', 'side': '#0d0c0b', 'grid': {'color': '#e6e0d4', 'alpha': 0.55, 'size': 0.03, 'width': 2}}],
     'arrows': [{'path': [[37.6, 55.7], [32.0, 54.6], [27.5, 53.9], [21.0, 52.2], [14.5, 52.5]], 't0': 0.6, 't1': 2.6, 'width': 0.03},
                {'path': [[44.5, 48.7], [36.2, 49.9], [30.5, 50.4], [24.0, 49.8], [19.0, 47.5]], 't0': 0.9, 't1': 2.8, 'width': 0.026},
                {'path': [[30.3, 59.9], [24.1, 56.9], [19.0, 54.8]], 't0': 1.2, 't1': 2.7, 'width': 0.022}],
     'tokens': [{'asset': 'token-red', 'at': [41.0, 53.5], 'height': 3.1, 'rise': {'at': 0.0, 'dur': 0.5}},
                {'asset': 'token-eagle', 'at': [12.5, 51.5], 'height': 2.4, 'break': {'at': 2.95, 'dur': 0.6, 'color': '#b8904c'}}],
     'corners': [[-10.5, -2.6], [10.5, -2.6], [17.5, 6.8], [-17.5, 6.8]], 'bias': 0.2},
], cam((0, 0.6, 0.6, 1.12, -2.5), (3.55, -0.2, 0.1, 1.2, 0)), portrait={'x': 0, 'zoom': 0.9}, finish={'warmth': 0.1, 'vignette': 0.75})

shot('s18-finale', 'Obrero con el martillo en alto', 56.55, 58.64, [
    img('fin-bg', overscan=1.12, depth=-0.18),
    {'type': 'squadron', 'asset': 'sprite-bomber', 'tint': '#3b2f27', 'bias': 0.8, 'depth': -0.15, 'groups': [{'shape': 'v', 'count': 5, 'spacing': 0.7, 'from': [-2.5, -3.6], 'to': [-6.5, -4.3], 'dur': 2.1, 'size': 0.55, 'rot': -6, 'flipX': True}]},
    img('fin-soldiers', overscan=1.12, depth=0.1),
    img('fin-worker', overscan=1.12, depth=0.24),
    {'type': 'particles', 'preset': 'dust', 'count': 40, 'size': 0.035, 'alpha': 0.3, 'color': '#fff0d0', 'seed': 47, 'depth': 0.4},
], cam((0, -4.2, -1.7, 2.0, -3), (0.75, -0.4, -0.2, 1.08, 0, 'outCubic'), (2.09, -0.1, 0.0, 1.03, 0)), portrait={'x': -2.0})

cloth = lambda x0, x1, rot, field='@red': {'type': 'flag', 'x': 0, 'y': -7.5, 'w': 30, 'h': 16, 'rot': rot, 'cloth': {'field': field, 'ratio': 1.875}, 'pole': {'length': 0}, 'wind': {'amp': 0.12, 'freq': 0.8, 'speed': 1.2, 'droop': 0.0}, 'fixed': True, 'light': 1.4,
                                       'anim': [{'t': 0, 'x': x0}, {'t': 0.5, 'x': x1, 'ease': 'inOutCubic'}]}
transitions = [
    {'type': 'crossfade', 't0': 0.0, 't1': 0.55, 'from': None, 'to': 's01-medals', 'color': '#000000'},
    {'type': 'crossfade', 't0': 2.75, 't1': 3.45, 'from': 's01-medals', 'to': None, 'color': '#000000'},
    {'type': 'crossfade', 't0': 3.45, 't1': 4.15, 'from': None, 'to': 's02-flag-skyline', 'color': '#000000'},
    {'type': 'crossfade', 't0': 7.55, 't1': 7.95, 'from': 's02-flag-skyline', 'to': 's03-room'},
    {'type': 'zoomflash', 't0': 19.6, 't1': 19.95, 'from': 's03-room', 'to': 's04-workers', 'flash': 0.55, 'length': 0.6},
    {'type': 'cover', 't0': 23.45, 't1': 23.95, 'from': 's04-workers', 'to': 's05-soldier-eagle', 'switch': 0.5, 'layers': [cloth(15, -30, -8)]},
    {'type': 'whip', 't0': 25.55, 't1': 25.8, 'from': 's05-soldier-eagle', 'to': 's06-worker-serpent', 'angle': 0, 'length': 0.4},
    {'type': 'ink', 't0': 27.2, 't1': 27.85, 'from': 's06-worker-serpent', 'to': 's07-ink-battle', 'ink': '@red', 'dir': [0.9, 0.3]},
    {'type': 'zoomflash', 't0': 29.6, 't1': 29.9, 'from': 's07-ink-battle', 'to': 's08-leader', 'flash': 1.0, 'length': 0.5},
    {'type': 'cover', 't0': 34.12, 't1': 34.55, 'from': 's08-leader', 'to': 's09-factory', 'switch': 0.5,
     'layers': [{'type': 'pillar', 'x': 0, 'y': 0, 'w': 9, 'h': 13, 'fixed': True, 'soft': 0.1, 'anim': [{'t': 0, 'x': 14}, {'t': 0.43, 'x': -14, 'ease': 'inOutSine'}]}]},
    {'type': 'whip', 't0': 37.85, 't1': 38.2, 'from': 's09-factory', 'to': 's10-railway-gun', 'angle': -20, 'length': 0.45},
    {'type': 'cover', 't0': 40.6, 't1': 40.98, 'from': 's10-railway-gun', 'to': 's11-aircraft-crane', 'switch': 0.5,
     'layers': [{'type': 'pillar', 'x': 0, 'y': 0, 'w': 7, 'h': 13, 'fixed': True, 'rot': 8, 'anim': [{'t': 0, 'x': 13}, {'t': 0.38, 'x': -13}]}]},
    {'type': 'whip', 't0': 42.65, 't1': 42.98, 'from': 's11-aircraft-crane', 'to': 's12-star-tanks', 'angle': 60, 'length': 0.45},
    {'type': 'cover', 't0': 44.2, 't1': 44.62, 'from': 's12-star-tanks', 'to': 's13-submarine', 'switch': 0.55,
     'layers': [{'type': 'image', 'asset': 'ocean-waves', 'fit': 'cover', 'overscan': 1.6, 'fixed': True, 'anim': [{'t': 0, 'y': 14}, {'t': 0.42, 'y': -14, 'ease': 'inOutSine'}]}]},
    {'type': 'startear', 't0': 45.95, 't1': 46.55, 'from': 's13-submarine', 'to': 's14-hands-book', 'center': [0.42, 0.52], 'rotation': 0.25},
    {'type': 'whip', 't0': 50.08, 't1': 50.4, 'from': 's14-hands-book', 'to': 's15-artillery', 'angle': 0, 'length': 0.5},
    {'type': 'zoomflash', 't0': 51.5, 't1': 51.8, 'from': 's15-artillery', 'to': 's16-artillery-fire', 'flash': 1.0, 'length': 0.6},
    {'type': 'whip', 't0': 53.2, 't1': 53.45, 'from': 's16-artillery-fire', 'to': 's17-map-board', 'angle': 0, 'length': 0.45},
    {'type': 'zoomflash', 't0': 56.5, 't1': 56.85, 'from': 's17-map-board', 'to': 's18-finale', 'flash': 0.7, 'length': 0.5},
    {'type': 'crossfade', 't0': 58.3, 't1': 58.64, 'from': 's18-finale', 'to': None, 'color': '#000000'},
]

scene = {
    'engine': 'sovereign', 'version': 1, 'id': 'sovereign-reel', 'title': 'Ni un paso atrás — Unión Soviética',
    'reference': 'HOI4 «No Step Back» trailer (remezcla con Soviet March): 58,64 s, 24 planos',
    'duration': 58.64, 'fps': 30, 'palette': 'soviet', 'finish': {'look': 'poster'},
    'audio': {'out': 'assets/song.mp3', 'music': {'src': 'audio/music.wav', 'offset': 5.35, 'gain_db': -1.0, 'fade_in': 0.0, 'fade_out': 0.6},
              'sfx': [
                  {'id': 'riser', 'at': 7.2, 'gain_db': -20}, {'id': 'whoosh', 'at': 19.55, 'gain_db': -16}, {'id': 'cloth', 'at': 23.45, 'gain_db': -15},
                  {'id': 'shot', 'at': 24.25, 'gain_db': -18}, {'id': 'shot', 'at': 25.05, 'gain_db': -20}, {'id': 'whoosh', 'at': 25.5, 'gain_db': -17},
                  {'id': 'impact', 'at': 29.25, 'gain_db': -14}, {'id': 'whoosh', 'at': 34.1, 'gain_db': -17}, {'id': 'whoosh', 'at': 37.8, 'gain_db': -17},
                  {'id': 'drone', 'at': 40.7, 'gain_db': -22}, {'id': 'whoosh', 'at': 42.6, 'gain_db': -17}, {'id': 'splash', 'at': 44.25, 'gain_db': -16},
                  {'id': 'tear', 'at': 45.95, 'gain_db': -15}, {'id': 'whoosh', 'at': 50.05, 'gain_db': -17}, {'id': 'impact', 'at': 51.5, 'gain_db': -16},
                  {'id': 'boom', 'at': 51.97, 'gain_db': -10}, {'id': 'boom', 'at': 52.6, 'gain_db': -14}, {'id': 'shatter', 'at': 56.25, 'gain_db': -15}]},
    'assets': assets,
    'textures': {'poster-main': {'type': 'poster', 'width': 1100, 'height': 1500, 'frame': [0.07, 0.05, 0.86, 0.73], 'paper': '@paperLight', 'age': 0.6,
                                 'layers': [{'image': 'workers-bg', 'ax': 0.32}, {'image': 'workers-fg', 'ax': 0.32}],
                                 'emblems': [{'id': 'hammer-sickle', 'x': 0.16, 'y': 0.14, 'size': 0.2, 'color': '@red'}],
                                 'headline': {'text': 'НИ ШАГУ НАЗАД!', 'size': 0.1, 'y': 0.885, 'rot': -2.5, 'color': '@red', 'letterSpacing': 0.02}}},
    'shots': shots, 'transitions': transitions,
}
json.dump(scene, open(P + '/scene.json', 'w'), ensure_ascii=False, indent=1)
print(len(shots), 'planos', len(transitions), 'transiciones', len(assets), 'medios')

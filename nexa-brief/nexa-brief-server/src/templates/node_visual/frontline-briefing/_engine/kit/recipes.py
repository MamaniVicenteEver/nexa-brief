"""Frontline · recetas de escena (estilo «parte de campaña»).

Una receta recibe una escena de story.json ({id, recipe, t0, t1, in, data}) y el contexto
(lados, tamaños de arte) y devuelve planos del motor. Los tiempos de story.json son ABSOLUTOS
(segundos de la canción); aquí se pasan a tiempo local del plano.

Las secuencias 3D (globe_sequence, stage_sequence) se componen con «beats»: piezas
reutilizables (territory, roundel, tag, title, panels, arrows, front, smoke, flags, tokens,
clouds, hud, counter, label, rays, layers). Cambiar los datos produce otro video con el mismo estilo.
"""
import json
import math
from pathlib import Path
from copy import deepcopy

RED, GOLD, WHITE, INK = '#a3191b', '#d6b25e', '#f2efe8', '#151515'
PLATE = 'rgba(38,38,38,0.62)'


# ── utilidades ─────────────────────────────────────────────────────────
def keys(*pairs):
    """keys((t, v), (t, v, 'ease')) → claves del motor [[t, v, ease?]]."""
    return [list(p) for p in pairs]


def ll(p, alt=0.0):
    """[lon, lat] o [lon, lat, alt] → {lon, lat, alt}."""
    return {'lon': p[0], 'lat': p[1], 'alt': p[2] if len(p) > 2 else alt}


def is_keys(v):
    return isinstance(v, list) and v and all(isinstance(k, list) and 2 <= len(k) <= 3 and isinstance(k[0], (int, float)) and (len(k) < 3 or isinstance(k[2], str)) for k in v)


def shift_keys(v, dt):
    return [[k[0] + dt, *k[1:]] for k in v] if is_keys(v) else v


KEYED = ('at', 'offset', 'heading', 'tilt', 'roll', 'scale', 'opacity', 'progress', 'kb')


def shift_layer(layer, dt):
    """Desplaza todos los tiempos de una capa del motor (claves, t0/t1, in/out, letters, bursts, texts)."""
    l = deepcopy(layer)
    for k in KEYED:
        if k in l: l[k] = shift_keys(l[k], dt)
    for k in ('t0', 't1', 'from', 'to', 'inAt', 'outAt'):
        if isinstance(l.get(k), (int, float)): l[k] += dt
    for k in ('in', 'out', 'letters'):
        if isinstance(l.get(k), dict) and 'at' in l[k]: l[k]['at'] += dt
    for b in l.get('bursts', []): b['at'] = b.get('at', 0) + dt
    if 'texts' in l: l['texts'] = [[t + dt, x] for t, x in l['texts']]
    return l


# ── etiquetas (filas de tag) ──────────────────────────────────────────
def rows_battle(title, date, year, size=1.0):
    """Cinta roja «BATTLE of X» + fecha + año sobre placa gris, con puntero."""
    parts = title.split(' of ')
    head = [{'text': parts[0], 'size': 26 * size}]
    if len(parts) > 1: head += [{'text': 'of', 'size': 18 * size, 'font': 'condensed'}, {'text': parts[1], 'size': 26 * size}]
    return {'rows': [{'text': head, 'bg': RED, 'pad': [12, 3]},
                     {'text': date, 'size': 30 * size, 'bg': PLATE, 'pad': [10, 1]},
                     {'text': year, 'size': 52 * size, 'bg': PLATE, 'pad': [10, 0]}], 'pointer': {'size': 16 * size}}


def rows_ribbon(text, sub=None, size=1.0, bg=RED, color=WHITE, font='display'):
    r = [{'text': text, 'size': 34 * size, 'bg': bg, 'color': color, 'pad': [14, 4], 'font': font}]
    if sub: r.append({'text': sub, 'size': 26 * size, 'bg': PLATE, 'pad': [12, 2]})
    return {'rows': r}


def rows_date(month, year, size=1.0, pointer=True):
    r = {'rows': [{'text': month, 'size': 28 * size, 'bg': RED, 'pad': [12, 2]}, {'text': year, 'size': 56 * size, 'bg': PLATE, 'pad': [12, 0]}]}
    if pointer: r['pointer'] = {'size': 15 * size}
    return r


def rows_pointer(text, size=1.0):
    return {'rows': [{'text': text, 'size': 32 * size, 'bg': WHITE, 'color': INK, 'pad': [14, 3]}], 'pointer': {'size': 20 * size}}


def rows_stencil(text, sub=None, size=1.0):
    r = {'rows': [{'text': text, 'size': 44 * size, 'font': 'stencil', 'bg': '#ece8e0', 'color': INK, 'pad': [14, 4]}]}
    if sub: r['rows'].append({'text': sub, 'size': 50 * size, 'font': 'display', 'color': WHITE, 'pad': [4, 0], 'shadow': True})
    return r


def rows_front(code, place, size=1.0):
    """«FRONT 02» en cinta roja con el lugar en blanco debajo (líneas del frente)."""
    return {'rows': [{'text': code, 'size': 22 * size, 'bg': RED, 'pad': [10, 2]}, {'text': place, 'size': 30 * size, 'color': WHITE, 'pad': [4, 0], 'shadow': True}]}


def tag_rows(b):
    """Elige la plantilla de etiqueta a partir de la clave presente en el beat."""
    s = b.get('size', 1.0)
    if 'rows' in b: return {k: b[k] for k in ('rows', 'pointer') if k in b}
    if 'battle' in b: return rows_battle(*b['battle'], size=s)
    if 'date' in b: return rows_date(*b['date'], size=s, pointer=b.get('pointer', True))
    if 'pointer' in b: return rows_pointer(b['pointer'], size=s)
    if 'stencil' in b: return rows_stencil(b['stencil'], b.get('sub'), size=s)
    if 'front' in b: return rows_front(*b['front'], size=s)
    return rows_ribbon(b.get('ribbon', b.get('text', '')), b.get('sub'), size=s)


# ── piezas ─────────────────────────────────────────────────────────────
def hud_text(text, t0, t1=None, y=-200, size=96, sub=None, sub_size=46, font='display', color=WHITE, type_dur=None, x=0, fade=0.35, tracking=0.02, distress=0.15, rot=0):
    """Rótulo blanco tecleado en pantalla (OPERATION TYPHOON / OCTOBER 2nd 1941)."""
    td = type_dur if type_dur is not None else max(0.35, 0.055 * len(text))
    sh = {'color': 'rgba(0,0,0,0.75)', 'blur': 10, 'y': 3}
    out = [{'type': 'label', 'space': 'screen', 'text': text, 'font': font, 'size': size, 'color': color, 'at': [x, y, 0], 'roll': rot, 'reveal': 'type',
            'progress': keys((t0, 0), (t0 + td, 1, 'linear')), 't0': t0, 't1': t1, 'fadeOut': fade, 'tracking': tracking, 'distress': distress, 'shadow': sh, 'depthTest': False}]
    if sub:
        sd = max(0.3, 0.045 * len(sub))
        out.append({'type': 'label', 'space': 'screen', 'text': sub, 'font': font, 'size': sub_size, 'color': color, 'at': [x, y - size * 0.55 - sub_size * 0.45, 0], 'roll': rot, 'reveal': 'type',
                    'progress': keys((t0 + td * 0.8, 0), (t0 + td * 0.8 + sd, 1, 'linear')), 't0': t0, 't1': t1, 'fadeOut': fade, 'tracking': 0.08, 'distress': distress, 'shadow': sh, 'depthTest': False})
    return out


def title3d(text, at, size, t0=0.0, heading=0, tilt=0, depth=None, stagger=0.05, rise=True, color=RED, t1=None, font='display', **kw):
    d = {'type': 'title3d', 'text': text, 'font': font, 'size': size, 'depth': depth if depth is not None else size * 0.18, 'at': at, 'heading': heading, 'tilt': tilt, 'color': color, 't0': t0 - 0.01}
    if t1 is not None: d['t1'] = t1
    if rise: d['letters'] = {'at': t0, 'stagger': stagger, 'dur': 0.55, 'ease': 'backOut', 'from': {'tilt': -85, 'y': -size * 0.3}}
    d.update(kw)
    return d


def smoke(at, t, n=8, spread=(1.2, 0.1, 1.2), size=(0.4, 0.9), preset='smoke', seed=None, **style):
    return {'type': 'smoke', 'preset': preset, 'at': at, 'bursts': [{'at': t, 'n': n, 'spread': list(spread), 'window': 0.6}], 'size': list(size),
            'seed': seed if seed is not None else int(t * 100) % 997 + n, **({'style': style} if style else {})}


def pop(t, dur=0.35, ease='backOut'):
    return {'at': t, 'dur': dur, 'ease': ease, 'from': {'scale': 0}}


# ── recetas de pantalla (2D) ──────────────────────────────────────────
def insignia(sc, ctx):
    """Apertura: tela roja ondeando + insignia + nombre; empuje final hacia la insignia."""
    d = sc['data']; dur = sc['t1'] - sc['t0']
    return [{'world': 'screen', 'bg': '#120202', 'finish': {'look': 'color', 'desat': 0.12, 'vignette': 0.75},
             'camera': {'keys': [{'t': 0, 'zoom': 1.0}, {'t': dur - 0.45, 'zoom': 1.07, 'ease': 'linear'}, {'t': dur, 'zoom': d.get('punch', 2.4), 'ease': 'expoIn'}]},
             'layers': [
                 {'type': 'image', 'image': d.get('cloth', 'bg-silk'), 'fit': 'cover', 'kb': keys((0, [1.12, 0, 0]), (dur, [1.22, 0.03, 0.02], 'linear'))},
                 {'type': 'sprite', 'image': d.get('badge', 'cut-badge'), 'w': d.get('badgeW', 440), 'at': [0, 80, 5], 'pivot': 'center'},
                 {'type': 'label', 'text': d.get('name', ''), 'font': 'display', 'size': d.get('nameSize', 50), 'color': '#cbbd9e', 'at': [0, -200, 5], 'tracking': 0.12, 'distress': 0.35,
                  'shadow': {'color': 'rgba(0,0,0,0.6)', 'blur': 8, 'y': 2}}]}]


def footage(sc, ctx):
    """Montaje de archivo: un plano por imagen con cortes secos, Ken Burns y cámara en mano.
    clip: {t0, image, zoom:[a,b], pan:[[x,y],[x,y]], ink, brightness, contrast, in, layers, finish}."""
    d = sc['data']; clips = d['clips']; shots = []
    for i, c in enumerate(clips):
        t0 = c['t0']; t1 = clips[i + 1]['t0'] if i + 1 < len(clips) else sc['t1']; dur = t1 - t0
        z0, z1 = c.get('zoom', d.get('zoom', [1.08, 1.2])); p0, p1 = c.get('pan', [[0, 0], [0.015 * (1 if i % 2 else -1), -0.01]])
        lay = [{'type': 'image', 'image': c['image'], 'fit': 'cover', 'ink': c.get('ink', 0), 'contrast': c.get('contrast', 1.12), 'brightness': c.get('brightness', 1),
                'flicker': c.get('flicker', 0.35), 'kb': keys((0, [z0, *p0]), (dur, [z1, *p1], c.get('ease', 'linear')))}]
        # Clip vid-: segundo de entrada, velocidad y bucle opcional.
        for key in ('videoStart', 'videoRate', 'videoLoop'):
            if key in c:
                lay[0][key] = c[key]
        lay += [shift_layer(l, -t0) for l in c.get('layers', [])]
        sh = {'world': 'screen', 'bg': '#000', 't0': t0, 't1': t1, 'label': c.get('label', c['image']), 'layers': lay,
              'camera': {'keys': [{'t': 0, 'rot': c.get('rot', [0, 0])[0]}, {'t': dur, 'rot': c.get('rot', [0, 0])[1]}], 'shake': c.get('shake', [{'at': 0, 'amp': 0.6, 'dur': dur, 'freq': 3}])},
              'finish': c.get('finish', d.get('finish', {'look': 'archive-heavy'}))}
        if c.get('in'): sh['in'] = c['in']
        shots.append(sh)
    return shots


def stencil_collage(sc, ctx):
    """«PUSH TOWARDS REICHSTAG»: palabras de plantilla a golpes, giradas, con recorte de papel y bloques rojos."""
    d = sc['data']; dur = sc['t1'] - sc['t0']; rot = d.get('roll', 14)
    L = [{'type': 'image', 'image': d.get('paper', 'bg-concrete'), 'fit': 'cover', 'gray': 1, 'brightness': 0.95},
         {'type': 'shape', 'kind': 'rect', 'w': 300, 'h': 260, 'color': RED, 'at': [-760, -60, 1], 'roll': rot, 'distress': 0.45, 'in': {'at': 0.45, 'dur': 0.3, 'ease': 'expoOut', 'from': {'offset': [-500, 0, 0]}}},
         {'type': 'shape', 'kind': 'rect', 'w': 70, 'h': 380, 'color': RED, 'at': [-330, 300, 1], 'roll': rot, 'distress': 0.3, 'in': {'at': 0.3, 'dur': 0.3, 'from': {'offset': [0, 300, 0]}}},
         {'type': 'sprite', 'image': d.get('cutout', 'cut-reichstag'), 'w': 1050, 'at': [380, -420, 3], 'pivot': 'bottom', 'roll': -rot, 'gray': 1,
          'in': {'at': 0.35, 'dur': 0.5, 'ease': 'expoOut', 'from': {'offset': [520, -160, 0], 'opacity': 0}}}]
    x, y = d.get('x', -300), d.get('y', 170)
    for i, w in enumerate(d['words']):
        s = w.get('size', 120)
        L.append({'type': 'label', 'text': w['text'], 'font': w.get('font', 'stencil'), 'size': s, 'color': w.get('color', INK), 'at': [x + w.get('dx', 0), w.get('y', y), 6], 'roll': rot,
                  'distress': 0.45, 'bg': w.get('bg'), 'pad': [16, 4], 'in': {'at': w.get('at', 0.15 + i * 0.22), 'dur': 0.22, 'ease': 'expoOut', 'from': {'scale': 2.4, 'opacity': 0}}})
        y -= s * 0.92
    return [{'world': 'screen', 'bg': '#8e8d89', 'camera': {'keys': [{'t': 0, 'zoom': 1.0, 'x': -40}, {'t': dur, 'zoom': 1.1, 'x': 40, 'ease': 'linear'}], 'shake': [{'at': 0.2, 'amp': 1.2, 'dur': 0.4}]}, 'layers': L}]


def emblem_stamp(sc, ctx):
    """«19 [emblema] 45 / NAZI GERMANY»: sello de año con emblema que se arma por piezas."""
    d = sc['data']; dur = sc['t1'] - sc['t0']; a, b = d['year'][:2], d['year'][2:]; ink = d.get('color', '#6b1214')
    L = [{'type': 'image', 'image': d.get('paper', 'bg-concrete'), 'fit': 'cover', 'gray': 1, 'brightness': 0.97},
         {'type': 'sprite', 'image': d.get('emblem', 'cut-eagle'), 'w': 900, 'at': [0, 250, 1], 'pivot': 'center', 'color': '#2a2a2a', 'in': {'at': 0.75, 'dur': 0.5, 'ease': 'backOut', 'from': {'scale': 0.6, 'opacity': 0}}},
         {'type': 'label', 'text': a, 'font': 'slab', 'size': 170, 'color': ink, 'at': [-260, 20, 2], 'distress': 0.45, 'in': {'at': 0.1, 'dur': 0.35, 'from': {'opacity': 0, 'offset': [-60, 0, 0]}}},
         {'type': 'label', 'text': b, 'font': 'slab', 'size': 170, 'color': ink, 'at': [260, 20, 2], 'distress': 0.45, 'in': {'at': 0.1, 'dur': 0.35, 'from': {'opacity': 0, 'offset': [60, 0, 0]}}},
         {'type': 'roundel', 'at': [0, 20, 3], 'size': 190, 'fill': ink, 'emblem': d.get('mark', 'iron-cross'), 'emblemColor': '#141414', 'emblemSize': 0.62, 'tilt': 0, 'distress': 0.3,
          'in': {'at': 0.45, 'dur': 0.4, 'ease': 'backOut', 'from': {'scale': 0, 'roll': -90}}},
         {'type': 'shape', 'kind': 'rect', 'w': 560, 'h': 10, 'color': ink, 'at': [0, -95, 2], 'reveal': 'wipe', 'progress': keys((0.4, 0), (0.8, 1))},
         {'type': 'label', 'text': d['caption'], 'font': 'slab', 'size': 76, 'color': '#7b1417', 'at': [0, -170, 2], 'distress': 0.5, 'in': {'at': 0.95, 'dur': 0.3, 'from': {'scale': 1.6, 'opacity': 0}}}]
    return [{'world': 'screen', 'bg': '#8e8d89', 'camera': {'keys': [{'t': 0, 'zoom': 0.94}, {'t': dur, 'zoom': 1.06, 'ease': 'linear'}]}, 'layers': L}]


def cutout_collage(sc, ctx):
    """THE OLD / THE YOUNG / THE WEAK: recortes con abanico rojo → marco de cruz → manchas de sangre.
    data: parts [{t, image, word}], frameAt, bloodAt, stamp (tiempos locales)."""
    d = sc['data']; t1 = sc['t1'] - sc['t0']; p = d['parts']; frame_at = d.get('frameAt', 4.2); blood_at = d.get('bloodAt', 5.8)
    L = [{'type': 'image', 'image': d.get('paper', 'bg-concrete'), 'fit': 'cover', 'gray': 1, 'brightness': 0.85},
         smoke([0, -360, 0], 0.0, n=16, spread=(1000, 80, 10), size=(260, 520), seed=17, grow=0.12, life=[9, 12], rise=10, speed=8, opacity=0.5)]
    slots = d.get('slots', [[-470, 150, 0.42], [430, 170, 0.42], [0, -120, 0.55]])
    bigs = [[-300, -80], [300, -60], [-260, 20]]
    for i, part in enumerate(p):
        ta, tb = part['t'], (p[i + 1]['t'] if i + 1 < len(p) else frame_at)
        bx, by = bigs[i % 3]; sx, sy, ss = slots[i % len(slots)]
        L.append({'type': 'shape', 'kind': 'rays', 'w': 1800, 'h': 1800, 'count': 9, 'colors': [RED, 'rgba(0,0,0,0)'], 'duty': 0.22, 'at': [bx + 240, by + 60, 1], 'fade': False,
                  'roll': keys((ta, -12), (tb + 1, 12, 'linear')), 't0': ta, 't1': tb + 0.08, 'opacity': 0.8, 'in': {'at': ta, 'dur': 0.3, 'ease': 'expoOut', 'from': {'scale': 0.3}}})
        L.append({'type': 'sprite', 'image': part['image'], 'w': part.get('w', 900), 'pivot': 'center', 't0': ta, 'gray': 1, 'contrast': 1.15,
                  'at': keys((ta, [bx, by, 4]), (tb, [bx, by, 4]), (tb + 0.35, [sx, sy, 4], 'expoOut')),
                  'scale': keys((ta, 1.0), (tb, 1.05, 'linear'), (tb + 0.35, ss, 'expoOut')),
                  'in': {'at': ta, 'dur': 0.25, 'ease': 'expoOut', 'from': {'offset': [0, -80, 0], 'opacity': 0}}})
        wx = bx + (520 if bx < 0 else -520)
        if d.get('prefix', 'THE'):
            L.append({'type': 'label', 'text': d.get('prefix', 'THE'), 'font': 'heavy', 'size': 70, 'color': WHITE, 'at': [wx - 120, by + 120, 6], 'roll': 10, 'distress': 0.35, 't0': ta, 't1': tb + 0.05,
                      'in': {'at': ta + 0.1, 'dur': 0.2, 'from': {'opacity': 0, 'scale': 1.8}}})
        L.append({'type': 'label', 'text': part['word'], 'font': 'heavy', 'size': 230, 'color': WHITE, 't0': ta, 'distress': 0.35,
                  'at': keys((ta, [wx, by - 20, 6]), (tb, [wx, by - 20, 6]), (tb + 0.35, [sx + 120, sy - 40, 6], 'expoOut')),
                  'scale': keys((tb, 1), (tb + 0.35, 0.3, 'expoOut')), 'roll': keys((tb, 10), (tb + 0.35, 0, 'expoOut')),
                  'in': {'at': ta + 0.18, 'dur': 0.25, 'ease': 'expoOut', 'from': {'opacity': 0, 'scale': 2.2}}})
    L.append({'type': 'shape', 'kind': 'crossframe', 'w': 1040, 'line': 0.026, 'inner': RED, 'at': [0, 20, 2], 't0': frame_at, 'in': {'at': frame_at, 'dur': 0.6, 'ease': 'backOut', 'from': {'scale': 2.6, 'opacity': 0}}})
    L.append({'type': 'label', 'text': d.get('stamp', '1945'), 'font': 'slab', 'size': 64, 'color': '#6b1214', 'at': [0, 390, 3], 'distress': 0.4, 't0': frame_at + 0.3, 'in': {'at': frame_at + 0.3, 'dur': 0.3, 'from': {'opacity': 0}}})
    if d.get('stampSub'): L.append({'type': 'label', 'text': d['stampSub'], 'font': 'slab', 'size': 30, 'color': '#6b1214', 'at': [0, 330, 3], 'distress': 0.4, 't0': frame_at + 0.4})
    for j in range(d.get('splats', 7)):
        ang = j / 7 * 6.283 + 0.4
        L.append({'type': 'shape', 'kind': 'splat', 'w': d.get('bloodW', 620), 'seed': 30 + j, 'color': '#6e0b0e', 'at': [math.cos(ang) * 600, math.sin(ang) * 330, 8], 't0': blood_at + j * 0.09,
                  'scale': keys((blood_at + j * 0.09, 0.05), (blood_at + 1.4 + j * 0.09, d.get('bloodScale', 0.75), 'out')), 'opacity': keys((blood_at, 0.85), (t1 - 1.6, 0.8), (t1 - 0.7, 0.0))})
    return [{'world': 'screen', 'bg': '#7f7e7a', 'camera': {'keys': [{'t': 0, 'zoom': 1.0}, {'t': frame_at, 'zoom': 1.04, 'ease': 'linear'}, {'t': frame_at + 0.6, 'zoom': 1.0, 'ease': 'expoOut'}, {'t': t1, 'zoom': 1.12, 'ease': 'in'}]}, 'layers': L}]


def banner(sc, ctx):
    """Estandarte rojo con rayos y emblema dorados + tren + cifra (SOVIET COMMANDEERED TRAIN / 2.5 MILLION).
    El tren es una franja: trainW x trainH recortada de la imagen sin deformarla (trainY desplaza el recorte).
    trainExtendUp muestra más foto por arriba sin mover el borde inferior ni cambiar la escala."""
    d = sc['data']; dur = sc['t1'] - sc['t0']
    train = d.get('train', 'dio-train'); tw, th = d.get('trainW', 2200), d.get('trainH', 300)
    aspect = d.get('trainAspect', ctx['aspect'](train))
    if not isinstance(aspect, (int, float)) or isinstance(aspect, bool) or not math.isfinite(aspect) or aspect <= 0:
        raise ValueError('banner: trainAspect debe ser una proporción positiva')
    zy = round((tw / th) / aspect, 3)
    extend = d.get('trainExtendUp', 0)
    x, y, z = d.get('trainAt', [0, 40, 4])
    photo_h = th + extend
    source_h = th * zy
    crop_y = d.get('trainY', -0.06)
    # Compensa el desplazamiento del centro en las dos claves de zoom.
    photo_kb = keys((0, [1.0, 0, crop_y + extend / (2 * source_h), source_h / photo_h]),
                    (dur, [1.04, -0.03, crop_y + extend / (2 * source_h * 1.04), source_h * 1.04 / photo_h], 'linear'))
    L = [{'type': 'shape', 'kind': 'rect', 'w': 2300, 'h': 760, 'color': '#8f1114', 'at': [0, 200, 0], 'distress': 0.25},
         {'type': 'shape', 'kind': 'rays', 'w': 2600, 'h': 2600, 'count': 48, 'colors': ['#d9b45f', 'rgba(0,0,0,0)'], 'duty': 0.18, 'at': [-560, 520, 1], 'roll': keys((0, 0), (dur, 5, 'linear')), 'opacity': 0.55},
         {'type': 'shape', 'kind': 'emblem', 'emblem': d.get('emblem', 'hammer-sickle'), 'color': '#d6b25e', 'w': 420, 'at': [330, 250, 2], 'distress': 0.2},
         {'type': 'shape', 'kind': 'emblem', 'emblem': 'soviet-star', 'color': '#d6b25e', 'w': 130, 'at': [620, 470, 2]}] if d.get('showBanner', True) else []
    L += [{'type': 'image', 'image': d.get('ground', 'bg-concrete'), 'w': 2300, 'h': 700, 'at': [0, -390, 3], 'gray': 1, 'brightness': 1.25},
         {'type': 'sprite', 'image': train, 'w': tw, 'h': photo_h, 'at': [x, y + extend / 2, z],
          'pivot': 'center', 'gray': d.get('trainGray', 1), 'feather': 0.08 * th / photo_h, 'kb': photo_kb},
         {'type': 'label', 'text': d.get('kicker', ''), 'font': 'display', 'size': 30, 'color': WHITE, 'at': [-120, -30, 6], 'tracking': 0.08, 'reveal': 'type', 'progress': keys((0.2, 0), (0.9, 1, 'linear'))},
         {'type': 'label', 'lines': [{'text': d.get('big', ''), 'font': 'heavy', 'size': 140, 'color': d.get('statColor', WHITE)}, {'text': d.get('small', ''), 'font': 'display', 'size': 54, 'color': d.get('statColor', WHITE)}], 'align': 'center',
          'at': [520, -300, 6], 'distress': 0.2, 'in': {'at': 0.4, 'dur': 0.3, 'from': {'opacity': 0, 'scale': 1.5}}}]
    return [{'world': 'screen', 'bg': d.get('bg', '#5c0b0c'), 'finish': {'look': 'color', 'desat': 0.35}, 'camera': {'keys': [{'t': 0, 'zoom': 1.0, 'x': -40}, {'t': dur, 'zoom': 1.05, 'x': 60, 'ease': 'linear'}]}, 'layers': L}]


def bars_title(sc, ctx):
    """Barras diagonales rojo/negro con palabra (SEELOW, MOVING THROUGH BERLIN) sobre archivo."""
    d = sc['data']; dur = sc['t1'] - sc['t0']
    L = [{'type': 'image', 'image': d['image'], 'fit': 'cover', 'contrast': 1.15, 'kb': keys((0, [1.15, 0.02, 0]), (dur, [1.25, -0.02, 0], 'linear'))},
         {'type': 'bars', 'count': d.get('count', 6), 'angle': d.get('angle', 24), 'inAt': 0.0, 'dur': 0.35, 'thickness': d.get('thickness', 130), 'colors': d.get('colors', [RED, '#0e0e0e', '#2b2b2b']), 'stagger': 0.12, 'seed': 4}]
    if d.get('kicker'): L.append({'type': 'label', 'text': d['kicker'], 'font': 'display', 'size': 60, 'color': WHITE, 'at': [d.get('x', 300), 150, 9], 'tracking': 0.03, 'in': {'at': 0.25, 'dur': 0.25, 'from': {'opacity': 0, 'offset': [120, 0, 0]}}})
    L.append({'type': 'label', 'text': d['word'], 'font': d.get('font', 'heavy'), 'size': d.get('size', 170), 'color': d.get('color', WHITE), 'at': [d.get('x', 300), 10, 9], 'distress': 0.3,
              'shadow': {'blur': 10, 'y': 4}, 'in': {'at': 0.3, 'dur': 0.3, 'ease': 'expoOut', 'from': {'opacity': 0, 'offset': [200, 0, 0]}}})
    return [{'world': 'screen', 'bg': '#111', 'camera': {'keys': [{'t': 0, 'x': 0}, {'t': dur, 'x': 50, 'ease': 'linear'}], 'shake': [{'at': 0.1, 'amp': 1.5, 'dur': 0.5}]}, 'layers': L}]


def sunburst_title(sc, ctx):
    """«1945 ENTER BERLIN» / «MAY 1st 1945 HITLER DEAD»: abanico de rayos detrás del rótulo sobre archivo."""
    d = sc['data']; dur = sc['t1'] - sc['t0']
    L = [{'type': 'image', 'image': d.get('image', 'bg-concrete'), 'fit': 'cover', 'gray': 1, 'brightness': d.get('brightness', 0.8), 'kb': keys((0, [1.1, 0, 0]), (dur, [1.18, 0, 0], 'linear'))},
         {'type': 'shape', 'kind': 'rays', 'w': 2400, 'h': 2400, 'count': d.get('rays', 14), 'colors': [d.get('rayColor', RED), 'rgba(0,0,0,0)'], 'duty': d.get('duty', 0.5), 'at': d.get('center', [-420, -260, 1]),
          'roll': keys((0, -6), (dur, 6, 'linear')), 'opacity': 0.92, 'innerRadius': d.get('inner', 0), 'in': {'at': 0, 'dur': 0.4, 'ease': 'expoOut', 'from': {'scale': 0.2}}}]
    if d.get('cutout'): L.append({'type': 'sprite', 'image': d['cutout'], 'w': d.get('cutoutW', 760), 'at': d.get('cutoutAt', [-560, -540, 3]), 'pivot': 'bottom', 'gray': 1, 'contrast': 1.2})
    y = d.get('y', 120)
    for i, line in enumerate(d['lines']):
        y = line.get('y', y)  # y por línea (opcional) para pilas de tamaños muy distintos
        L.append({'type': 'label', 'text': line['text'], 'font': line.get('font', 'heavy'), 'size': line.get('size', 140), 'color': line.get('color', WHITE), 'at': [d.get('x', 160) + line.get('dx', 0), y, 6],
                  'distress': 0.3, 'shadow': {'blur': 8, 'y': 3}, 'in': {'at': 0.1 + i * 0.18, 'dur': 0.25, 'ease': 'expoOut', 'from': {'opacity': 0, 'scale': 1.7}}})
        y -= line.get('size', 140) * 0.98 + line.get('gap', 0)
    return [{'world': 'screen', 'bg': '#1a1a1a', 'camera': {'keys': [{'t': 0, 'zoom': 1.0}, {'t': dur, 'zoom': 1.08, 'ease': 'linear'}]}, 'layers': L}]


def run_to(sc, ctx):
    """Flecha roja con riel dorado y rótulo sobre la maqueta de papel (RUN TO REICHSTAG)."""
    d = sc['data']; dur = sc['t1'] - sc['t0']
    L = [{'type': 'image', 'image': d.get('paper', 'bg-concrete'), 'fit': 'cover', 'gray': 1, 'brightness': 0.55},
         {'type': 'shape', 'kind': 'rect', 'w': 2300, 'h': 640, 'color': '#3b0909', 'at': [0, 300, 0], 'opacity': 0.85, 'distress': 0.5},
         {'type': 'sprite', 'image': d.get('cutout', 'cut-reichstag'), 'w': 1800, 'at': [-120, -600, 3], 'pivot': 'bottom', 'gray': 1, 'brightness': 1.05},
         {'type': 'arrow', 'path': d.get('arrowPath', [[1150, 360], [450, 230], [-260, 120]]), 'width': d.get('arrowWidth', 190), 'head': {'len': 260, 'width': 440}, 'fill': d.get('arrowColor', RED), 'rail': d.get('railColor', GOLD), 'railWidth': 0.1, 'at': [0, 0, 8], 'progress': keys((0, 0), (0.6, 1, 'expoOut'))},
         {'type': 'label', 'lines': [{'text': d.get('kicker', 'RUN TO'), 'font': 'display', 'size': 44, 'color': WHITE}, {'text': d['word'], 'font': 'heavy', 'size': 120, 'color': WHITE}], 'align': 'left',
          'at': [420, 250, 9], 'roll': 10, 'distress': 0.25, 'in': {'at': 0.35, 'dur': 0.3, 'from': {'opacity': 0, 'offset': [200, 0, 0]}}}]
    return [{'world': 'screen', 'bg': '#141414', 'camera': {'keys': [{'t': 0, 'x': d.get('fromX', 160), 'zoom': 1.0}, {'t': dur, 'x': d.get('toX', -60), 'zoom': 1.06, 'ease': 'out'}]}, 'layers': L}]


def photo_cards(sc, ctx):
    """Fotos de archivo como tarjetas con coordenadas y flechas de contorno, en paneo lateral (opcional: maqueta de papel)."""
    d = sc['data']; dur = sc['t1'] - sc['t0']
    L = [{'type': 'image', 'image': d.get('paper', 'bg-concrete'), 'fit': 'cover', 'coverPanX': True, 'gray': 1, 'brightness': 0.8}]
    if d.get('cutout'): L.append({'type': 'sprite', 'image': d['cutout'], 'w': d.get('cutoutW', 1500), 'at': d.get('cutoutAt', [-200, -560, 1]), 'pivot': 'bottom', 'gray': 1})
    x = d.get('x0', -650)
    for i, c in enumerate(d['cards']):
        w = c.get('w', 760)
        aspect = c.get('aspect', ctx['aspect'](c['image']))
        if isinstance(aspect, bool) or not isinstance(aspect, (int, float)) or not math.isfinite(aspect) or aspect <= 0:
            raise ValueError('photo_cards: aspect debe ser una proporción positiva')
        h = w / aspect
        L.append({'type': 'shape', 'kind': 'rect', 'w': w + 16, 'h': h + 16, 'color': '#e9e5dc', 'at': [x, c.get('y', 0), 1.5 + i], 'roll': c.get('roll', 0), 't0': c.get('t', 0),
                  'in': {'at': c.get('t', 0), 'dur': 0.4, 'ease': 'expoOut', 'from': {'offset': [0, -120, 0], 'opacity': 0}}})
        L.append({'type': 'sprite', 'image': c['image'], 'w': w, 'at': [x, c.get('y', 0), 2 + i], 'pivot': 'center', 'gray': 1, 'contrast': 1.15, 'flicker': 0.3, 'roll': c.get('roll', 0),
                  'kb': keys((0, [1.05, 0, 0]), (dur, [1.15, 0.02, 0], 'linear')), 't0': c.get('t', 0), 'in': {'at': c.get('t', 0), 'dur': 0.4, 'ease': 'expoOut', 'from': {'offset': [0, -120, 0], 'opacity': 0}}})
        if c.get('coords'):
            L.append({'type': 'label', 'text': c['coords'], 'font': 'type', 'size': 22, 'color': '#e8e4dc', 'at': [x - w * 0.5 + 170, c.get('y', 0) - h * 0.5 - 24, 3 + i], 'bg': 'rgba(20,20,20,0.85)', 'pad': [10, 4], 't0': c.get('t', 0)})
        x += c.get('dx', 900)
    for j, a in enumerate(d.get('arrows', [])):
        ta = a.get('t', 0.3 + j * 0.4)
        L.append({'type': 'arrow', 'path': a['path'], 'width': a.get('width', 90), 'outline': True, 'fill': '#000000', 'rail': '#ece8e0', 'railWidth': 0.14, 'head': {'len': 120, 'width': 210},
                  'at': [0, 0, 20], 'progress': keys((ta, 0), (ta + 0.7, 1, 'out'))})
    return [{'world': 'screen', 'bg': '#555', 'camera': {'keys': [{'t': 0, 'x': d.get('fromX', -200)}, {'t': dur, 'x': d.get('toX', 700), 'ease': 'linear'}]}, 'layers': L}]


def diary(sc, ctx):
    """Cuaderno de campaña con insignia sobre maqueta de papel; al final las hojas salen volando."""
    d = sc['data']; dur = sc['t1'] - sc['t0']; go = dur * d.get('flyAt', 0.55)
    L = [{'type': 'shape', 'kind': 'rect', 'w': 2300, 'h': 1300, 'fit': 'cover', 'color': '#3a0b0c', 'at': [0, 0, 0], 'distress': 0.4},
         {'type': 'sprite', 'image': d.get('cutout', 'cut-reichstag'), 'w': 1300, 'at': [420, -520, 2], 'pivot': 'bottom', 'gray': 1},
         {'type': 'shape', 'kind': 'rect', 'w': 760, 'h': 980, 'color': '#e9e4d8', 'at': keys((0, [-380, 40, 5]), (go, [-360, 30, 5]), (dur, [-280, -900, 5], 'in')), 'roll': keys((0, -8), (dur, -26, 'in')), 'distress': 0.25},
         {'type': 'label', 'lines': [{'text': d.get('title', 'Field Diary'), 'font': 'hand', 'size': 74, 'color': '#2c2a26'}, {'text': d.get('years', "'42–45"), 'font': 'hand', 'size': 60, 'color': '#2c2a26'}],
          'at': keys((0, [-340, 200, 6]), (go, [-320, 190, 6]), (dur, [-240, -690, 6], 'in')), 'roll': keys((0, -8), (dur, -26, 'in'))},
         {'type': 'sprite', 'image': d.get('badge', 'cut-badge'), 'w': 210, 'pivot': 'center', 'roll': -10, 'at': keys((0, [-560, -230, 7]), (go, [-540, -240, 7]), (dur, [-470, -1100, 7], 'in'))}]
    for i in range(d.get('pages', 5)):
        L.append({'type': 'shape', 'kind': 'rect', 'w': 300, 'h': 380, 'color': '#efebe1', 't0': go, 'at': keys((go, [-260 + i * 60, -60, 8]), (dur, [260 + i * 270, 700 - i * 130, 8], 'out')),
                  'roll': keys((go, -10), (dur, 40 + i * 25, 'out'))})
    return [{'world': 'screen', 'bg': '#1c0505', 'finish': {'desat': 0.7}, 'camera': {'keys': [{'t': 0, 'zoom': 1.0}, {'t': dur, 'zoom': 1.05, 'ease': 'linear'}]}, 'layers': L}]


def city_plan(sc, ctx):
    """Plano de calles (papel gris) que se inclina y acerca; antesala del mapa."""
    dur = sc['t1'] - sc['t0']; d = sc['data']
    camera = {'keys': [{'t': 0, 'zoom': 1.0, 'pitch': 0, 'rot': 0},
                       {'t': dur, 'zoom': 1.4, 'pitch': -30, 'rot': 8, 'ease': 'in'}]}
    layer = {'type': 'shape', 'kind': 'streets', 'w': 3200, 'h': 2000, 'res': d.get('res', 4096),
             'blocks': d.get('blocks', 64), 'line': d.get('line', 3.5), 'seed': d.get('seed', 8),
             'bg': d.get('mapBg', '#86847f'), 'color': d.get('streetColor', '#c9c6bf'),
             'river': d.get('riverColor', '#6a6965'), 'at': [0, 0, 0], 'distress': 0.45}
    label_at = [180, -90, 2]
    if 'streetMap' in d:
        street_map = {'creditPlacement': 'credits', **d['streetMap']}
        layer.update(streetMap=street_map, darkness=d.get('darkness', 0.65), distress=0, w=3840, h=2400)
        approach = d.get('approach', {})
        start_x, start_y = approach.get('start', [0, 0])
        target_x, target_y = approach.get('target', [0, 0])
        camera['keys'] = [{'t': 0, 'zoom': 0.82, 'pitch': 0, 'rot': 0, 'x': start_x, 'y': start_y},
                          {'t': dur, 'zoom': 1.75, 'pitch': -23, 'rot': 5, 'x': target_x, 'y': target_y, 'ease': 'sine'}]
        camera['portraitWidth'] = sc.get('portrait', {}).get('width', 1020)
        label_at = [target_x + 100, target_y - 150, 2]
    label = {'type': 'label', 'text': d.get('label', ''), 'font': 'type', 'size': 30,
             'color': '#e8e3d6' if 'streetMap' in d else '#2a2a2a', 'at': label_at, 'tracking': 0.2}
    return [{'world': 'screen', 'bg': '#292a2b' if 'streetMap' in d else '#77756f',
             'camera': camera, 'layers': [layer, label]}]


def finale(sc, ctx):
    """Plano final: archivo con empuje lento, fundido opcional y rótulos de cierre."""
    d = sc['data']; dur = sc['t1'] - sc['t0']
    image = {'type': 'image', 'image': d['image'], 'fit': 'cover', 'contrast': 1.1, 'flicker': 0.4,
             'kb': keys((0, [1.05, 0, 0]), (dur, [1.15, 0.0, 0.02], 'linear'))}
    if not d.get('holdImage'):
        fade = d.get('fadeAt', dur - 2.6)
        image['opacity'] = keys((0, 1), (fade, 1), (fade + d.get('fadeDur', 1.0), 0, 'in'))
    layers = [image, *(shift_layer(layer, -sc['t0']) for layer in d.get('closingLayers', []))]
    return [{'world': 'screen', 'bg': '#000', 'finish': d.get('finish', {'look': 'sepia', 'tintAmount': 0.25}),
             'camera': {'keys': [{'t': 0, 'zoom': 1.0}, {'t': dur, 'zoom': 1.12, 'ease': 'linear'}]},
             'layers': layers}]


def screen(sc, ctx):
    """Composición 2D libre: capas del motor tal cual (tiempos absolutos → locales)."""
    d = sc['data']; T0 = sc['t0']
    return [{'world': 'screen', 'bg': d.get('bg', '#111'), 'camera': d.get('camera', {}), 'layers': [shift_layer(l, -T0) for l in d['layers']], **({'finish': d['finish']} if d.get('finish') else {})}]


# ── secuencias 3D ─────────────────────────────────────────────────────
def _until(b, rel):
    return {'t1': rel(b['until'])} if b.get('until') is not None else {}


def _flag_definition(sides, beat, item):
    for scope in (item, beat):
        if 'flag' in scope:
            result = {'flag': scope['flag']}
            if 'design' in scope:
                result['design'] = deepcopy(scope['design'])
            return result
        if 'design' in scope:
            return {'design': deepcopy(scope['design'])}
    fallback = sides[item.get('side', beat.get('side', 'own'))]['flag']
    return {'flag': fallback} if isinstance(fallback, str) else {'design': deepcopy(fallback)}


def _flag_options(beat, item):
    keys = ('h', 'windMps', 'pole', 'poleColor', 'wave', 'speed', 'phase')
    return {k: item.get(k, beat.get(k)) for k in keys if k in item or k in beat}


def _beats_common(k, b, t, rel, L, world):
    """Beats que funcionan igual en globo y en maqueta. Devuelve True si lo atendió."""
    u = _until(b, rel); t1 = u.get('t1')
    if k == 'hud':
        L += hud_text(b['text'], t, t1, y=b.get('y', -200), size=b.get('size', 96), sub=b.get('sub'), sub_size=b.get('subSize', 46), x=b.get('x', 0), type_dur=b.get('typeDur'),
                      font=b.get('font', 'display'), color=b.get('color', WHITE), rot=b.get('roll', 0),
                      fade=b.get('fade', 0.35), tracking=b.get('tracking', 0.02), distress=b.get('distress', 0.15))
    elif k == 'counter':
        L.append({'type': 'label', 'space': 'screen', 'text': b['texts'][0][1], 'texts': [[rel(tt), tx] for tt, tx in b['texts']], 'font': 'slab', 'size': b.get('size', 80), 'color': WHITE,
                  'bg': '#141414', 'pad': [16, 4], 'at': b.get('pos', [560, -120, 0]), 't0': t, **u, 'distress': 0.3, 'depthTest': False})
    elif k == 'rays':
        L.append({'type': 'shape', 'space': 'screen', 'kind': 'rays', 'w': 2600, 'h': 2600, 'count': b.get('count', 18), 'colors': [b.get('color', RED), 'rgba(0,0,0,0)'], 'duty': b.get('duty', 0.35),
                  'at': b.get('pos', [0, 0, 0]), 'innerRadius': b.get('inner', 0.08), 'opacity': b.get('opacity', 0.7), 't0': t, **u, 'roll': keys((t, 0), (t + 4, 8, 'linear')),
                  'in': {'at': t, 'dur': 0.4, 'ease': 'expoOut', 'from': {'scale': 0.2}}, 'depthTest': False})
    elif k == 'layers':
        # las capas internas usan tiempo relativo al beat: nacen en t (salvo t0 propio) y mueren en until si se da
        for l in b['layers']:
            l = {'t0': 0, **l}
            if t1 is not None and 't1' not in l: l['t1'] = t1 - t
            L.append(shift_layer(l, t))
    elif k == 'streaks':
        # nubes que pasan rápido delante de la cámara (vuelo a través de nubes), en pantalla
        t1s = t1 if t1 is not None else t + 2.5
        L.append({'type': 'smoke', 'space': 'screen', 'preset': 'smoke', 'at': b.get('pos', [500, 120, 0]), 'dir': b.get('dir', [-2600, -700, 0]), 'jitter': 0.25,
                  'rate': b.get('rate', 70), 'from': t - 0.8, 'to': t1s - 0.3, 'seed': b.get('seed', 21), 'order': 90, 'depthTest': False,
                  'style': {'color': b.get('color', '#8a8a86'), 'shade': b.get('shade', '#2e2e2c'), 'size': b.get('size', [160, 380]), 'grow': 0.3, 'life': [0.55, 0.95], 'rise': 0, 'speed': 0,
                            'spread': b.get('spread', [1400, 800, 0]), 'stretch': b.get('stretch', 0.012), 'opacity': b.get('opacity', 0.7)},
                  't0': t, 't1': t1s, 'fadeOut': b.get('fadeOut', 0.5)})
    elif k == 'smoke':
        for i, s in enumerate(b['items']):
            at = ll(s['at'], s.get('alt', 0.08)) if world == 'globe' else s['at']
            dflt = ((0.5, 0.05, 0.5), (0.25, 0.55)) if world == 'globe' else ((0.6, 0.1, 0.6), (0.5, 1.2))
            st = {'rise': s['rise']} if 'rise' in s else ({'rise': 0.12, 'speed': 0.05} if world == 'globe' else {})
            if 'opacity' in s:
                st['opacity'] = s['opacity']
            L.append(smoke(at, t + s.get('delay', i * 0.25), n=s.get('n', 6), spread=s.get('spread', dflt[0]),
                           size=s.get('size', dflt[1]), preset=s.get('preset', 'smoke'), seed=s.get('seed'), **st))
    else:
        return False
    return True


def _tags_after_panels(L):
    """Las fichas (tag) no escriben profundidad: se dibujan después del último panel para que un panel que está detrás no las tape.
    Lo que viene después del último panel (nubes, humo) sigue dibujándose encima."""
    last = max((i for i, l in enumerate(L) if l.get('type') == 'panel'), default=-1)
    if last < 0: return L
    head = L[:last + 1]
    return [l for l in head if l.get('type') != 'tag'] + [l for l in head if l.get('type') == 'tag'] + L[last + 1:]


def globe_sequence(sc, ctx):
    """Un plano continuo sobre el globo: cámara geográfica + beats con tiempos absolutos."""
    T0 = sc['t0']; d = sc['data']; sides = ctx['sides']; rel = lambda t: round(t - T0, 4)
    cam = [dict(k, t=rel(k['t'])) for k in d.get('camera', [])]
    L = []
    for b in d.get('beats', []):
        k = b['beat']; t = rel(b.get('t', T0)); u = _until(b, rel)
        if _beats_common(k, b, t, rel, L, 'globe'): continue
        if k == 'territory':
            side = sides.get(b.get('side', 'enemy'), {})
            L.append({'type': 'territory', 'countries': b.get('countries', []), 'polygons': b.get('polygons', []), 'holes': b.get('holes', []), 'origin': b.get('origin'), 'clip': b.get('clip'),
                      'progress': keys((t, b.get('from', 0)), (t + b.get('dur', 1.6), 1, b.get('ease', 'inOut'))), 'color': b.get('color', side.get('territory', '#8f171a')), 'alpha': b.get('alpha', 0.92),
                      't0': t - 0.01, **u, 'rough': b.get('rough', 0.35)})
        elif k == 'roundel':
            sd = sides[b.get('side', 'enemy')]
            L.append({'type': 'roundel', 'at': ll(b['at'], b.get('alt', 0.1)), 'radius': b.get('radius', 1.6), 'fill': b.get('fill', sd.get('roundelFill', WHITE)), 'emblem': b.get('emblem', sd['emblem']),
                      'emblemColor': b.get('emblemColor', sd.get('emblemColor', INK)), 'ring': b.get('ring', sd.get('ring')), 'heading': b.get('heading', 0), 'tilt': b.get('tilt', -90), 'distress': 0.15,
                      'emblemSize': b.get('emblemSize', 0.68), 't0': t, **u, 'in': pop(t, 0.45), 'face': b.get('face')})
        elif k == 'tag':
            L.append({'type': 'tag', **tag_rows(b), 'at': ll(b['at'], b.get('alt', 0.05)), 'height': b.get('height', 1.6), 'face': b.get('face', 'yaw'), 'heading': b.get('heading', 0), 'tilt': b.get('tilt', 0),
                      'roll': b.get('roll', 0), 't0': t, **u, 'in': pop(t), 'distress': 0.12, 'pivot': b.get('pivot', 'bottom')})
        elif k == 'label':
            L.append({'type': 'label', 'text': b['text'], 'font': b.get('font', 'display'), 'size': 96, 'color': b.get('color', WHITE), 'at': ll(b['at'], b.get('alt', 0.06)), 'height': b.get('height', 0.6),
                      'tilt': b.get('tilt', -90), 'heading': b.get('heading', 0), 'face': b.get('face'), 'distress': b.get('distress', 0.25), 't0': t, **u,
                      'shadow': {'color': 'rgba(0,0,0,0.5)', 'blur': 6, 'y': 2}, 'in': {'at': t, 'dur': 0.4, 'ease': 'expoOut', 'from': {'opacity': 0, 'scale': 1.4}}})
        elif k == 'title':
            L.append(title3d(b['text'], ll(b['at'], b.get('alt', 0)), b.get('size', 1.5), t0=t, heading=b.get('heading', 0), tilt=b.get('tilt', 0), color=b.get('color', RED), stagger=b.get('stagger', 0.05),
                             t1=u.get('t1'), font=b.get('font', 'display'), rise=b.get('rise', True), face=b.get('face'),
                             **{key: b[key] for key in ('order', 'depthTest', 'depth') if key in b}))
        elif k == 'panels':
            for i, p in enumerate(b['items']):
                tp = rel(p.get('t', b.get('t', T0) + i * b.get('every', 1.6)))
                w = p.get('w', b.get('w', 5.2))
                spec = {'type': 'panel', 'image': p['image'], 'w': w, 'at': ll(p['at'], 0.02), 'heading': p.get('heading', b.get('heading', 0)), 'flicker': 0.3,
                        'kb': keys((tp, [1.06, 0, 0]), (tp + 8, [1.2, p.get('pan', 0.03), 0], 'linear')), 't0': tp - 0.01, 'tilt': p.get('tilt', 0), 'lift': p.get('lift', 0),
                        'in': {'at': tp, 'dur': p.get('dur', 0.7), 'ease': 'backOut', 'from': {'tilt': p.get('fromTilt', -90)}}, **_until(p, rel)}
                if p.get('coords'): spec['coords'] = p['coords']
                if p.get('battle'): spec['tag'] = {**rows_battle(*p['battle']), 'pos': p.get('tagPos', [-0.36, -0.12]), 'height': 0.42, 'in': {'at': tp + 0.35, 'dur': 0.3}}
                if p.get('battle') and p.get('tagForeground'):
                    spec['tag']['foreground'] = True
                if p.get('battle') and p.get('tagGrounded'):
                    spec['tag']['grounded'] = True
                    spec['tag']['surfaceAlt'] = p.get('tagGroundAlt', 0)
                L.append(spec)
        elif k == 'arrows':
            for i, a in enumerate(b['items']):
                ta = t + a.get('delay', i * b.get('stagger', 0.15))
                L.append({'type': 'arrow', 'path': a['path'], 'width': a.get('width', b.get('width', 0.8)), 'head': a.get('head', b.get('head')), 'fill': a.get('fill', b.get('fill', RED)),
                          'rail': a.get('rail', b.get('rail', GOLD)), 'railWidth': a.get('railWidth', b.get('railWidth', 0.13)), 'style': a.get('style', b.get('style')), 'dash': a.get('dash', b.get('dash', 0)),
                          'flow': b.get('flow', 0), 'progress': keys((ta, 0), (ta + a.get('dur', b.get('dur', 1.4)), 1, b.get('ease', 'inOut'))), 't0': ta - 0.01,
                          'alt': a.get('alt', b.get('alt', 0.06) + i * 0.002), **u})
        elif k == 'front':
            L.append({'type': 'front', 'path': b['path'], 'spacing': b.get('spacing', 0.55), 'size': b.get('size'), 'color': b.get('color', INK), 'progress': keys((t, 0), (t + b.get('dur', 2), 1, 'linear')), 't0': t, **u})
        elif k == 'flags':
            for i, f in enumerate(b['items']):
                tf = t + f.get('delay', i * 0.12)
                L.append({'type': 'flag', 'at': ll(f['at'], 0), 'w': f.get('w', b.get('w', 0.4)), **_flag_definition(sides, b, f), 'heading': f.get('heading', 0), 'face': 'yaw',
                          'phase': i * 0.7, 't0': tf, 'in': pop(tf, 0.4), 'tilt': f.get('tilt', 0), 'wave': 0.12, **u, **_flag_options(b, f)})
        elif k == 'tokens':
            for i, p in enumerate(b['items']):
                L.append({'type': 'shape', 'kind': 'rect', 'w': b.get('w', 0.3), 'h': b.get('h', 0.18), 'color': b.get('color', '#1b1b1b'), 'at': ll(p, 0.08), 'tilt': -90, 'heading': b.get('heading', 0),
                          't0': t + i * 0.06, 'in': pop(t + i * 0.06, 0.25), **u})
        elif k == 'clouds':
            L.append({'type': 'clouds', 'at': ll(b['at'], b.get('alt', 3.0)), 'count': b.get('count', 70), 'spread': b.get('spread', [9, 1.6, 9]), 'size': b.get('size', [1.8, 4.0]),
                      'style': {'opacity': b.get('opacity', 0.9)}, 't0': t, **u, 'nearFade': b.get('nearFade', 0.25), 'seed': b.get('seed', 5), 'fadeIn': b.get('fadeIn', 0), 'fadeOut': b.get('fadeOut', 0.4)})
        elif k == 'sprite':
            L.append({'type': 'sprite', 'image': b['image'], 'w': b.get('w', 1), 'at': ll(b['at'], b.get('alt', 0)), 'face': b.get('face', 'yaw'), 'heading': b.get('heading', 0), 'gray': b.get('gray', 1),
                      't0': t, 'in': pop(t, 0.4), **u})
        else:
            raise ValueError(f'beat desconocido en globo: {k}')
    shot = {'world': 'globe', 'camera': {'keys': cam, 'spline': d.get('spline', False), 'shake': [dict(s, at=rel(s['at'])) for s in d.get('shake', [])]}, 'layers': _tags_after_panels(L)}
    if d.get('globe'): shot['globe'] = d['globe']
    if d.get('bg'): shot['bg'] = d['bg']  # color del cielo/espacio de este plano (vuelos rasantes con horizonte)
    if d.get('finish'): shot['finish'] = d['finish']
    return [shot]

# ── entrada reutilizable con vuelo alrededor del globo ─────────────────
def _geographic_frame(lon, lat):
    lon, lat = math.radians(lon), math.radians(lat)
    sl, cl = math.sin(lon), math.cos(lon)
    sa, ca = math.sin(lat), math.cos(lat)
    return ((cl, 0, -sl), (-sa * sl, ca, -sa * cl), (ca * sl, sa, ca * cl))


def _globe_rotation(origin, destination):
    source = _geographic_frame(*origin)
    target = _geographic_frame(*destination)

    def rotate(vector):
        local = [sum(vector[i] * axis[i] for i in range(3)) for axis in source]
        return [sum(local[j] * target[j][i] for j in range(3)) for i in range(3)]

    return rotate


def _rotate_geo_position(at, rotate):
    new_position = rotate(_geographic_frame(at[0], at[1])[2])
    lon = math.degrees(math.atan2(new_position[0], new_position[2]))
    lat = math.degrees(math.asin(max(-1, min(1, new_position[1]))))
    return [lon, lat, *at[2:]]


def _rotate_geo_heading(at, heading, rotate):
    east, north, _ = _geographic_frame(at[0], at[1])
    angle = math.radians(heading)
    direction = [north[i] * math.cos(angle) + east[i] * math.sin(angle) for i in range(3)]
    new_direction = rotate(direction)
    lon, lat = _rotate_geo_position(at, rotate)[:2]
    new_east, new_north, _ = _geographic_frame(lon, lat)
    return math.degrees(math.atan2(
        sum(new_direction[i] * new_east[i] for i in range(3)),
        sum(new_direction[i] * new_north[i] for i in range(3)),
    ))


def _rotate_camera(camera, rotate, original_headings=None):
    previous_heading = None
    previous_lon = None
    for i, key in enumerate(camera):
        at = [key['lon'], key['lat']]
        heading = original_headings[i] if original_headings is not None else key.get('heading', 0)
        heading = _rotate_geo_heading(at, heading, rotate)
        if previous_heading is not None:
            heading += 360 * round((previous_heading - heading) / 360)
        lon, lat = _rotate_geo_position(at, rotate)[:2]
        if previous_lon is not None:
            lon += 360 * round((previous_lon - lon) / 360)
        key.update(lon=lon, lat=lat, heading=heading)
        previous_heading, previous_lon = heading, lon


def _relocate_globe_camera(camera, destination):
    """Gira sobre la esfera el vuelo original, conservando el rumbo de cada cámara."""
    k = 1.15 / 2.55
    headings = [0, -4 * (4 * k ** 3), -4, 0, 0]
    _rotate_camera(camera, _globe_rotation([10.5, 51.0], destination), headings)
    return camera



def globe_intro(sc, ctx):
    """Vuelo Three Years reutilizable; tiempos de sus opciones relativos al inicio del plano."""
    d = sc.get('data', {})
    start = sc['t0']
    duration = sc['t1'] - start
    if duration <= 0:
        raise ValueError('sets.three-years necesita t1 mayor que t0')
    caption = d.get('caption', {})
    title = d.get('title', {})
    if caption is not None and not isinstance(caption, dict):
        raise ValueError('sets.three-years: caption debe ser un objeto o null')
    if title is not None and not isinstance(title, dict):
        raise ValueError('sets.three-years: title debe ser un objeto o null')
    title_data = title or {}
    target = d.get('target', title_data.get('at', [10.5, 51.0]))
    if (not isinstance(target, (list, tuple)) or len(target) != 2
            or any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in target)
            or not -180 <= target[0] <= 180 or not -90 <= target[1] <= 90):
        raise ValueError('sets.three-years: target debe ser [longitud, latitud] en grados')

    scale = duration / 4.85
    default_camera = [
        {'t': 0, 'lon': 92, 'lat': 18, 'dist': 82, 'tilt': 0, 'heading': 0, 'dim': 0.45},
        {'t': 1.15, 'lon': 62, 'lat': 24, 'dist': 76, 'tilt': 10, 'dim': 0, 'ease': 'inOut'},
        {'t': 2.55, 'lon': 22, 'lat': 33, 'dist': 66, 'tilt': 42, 'heading': -4, 'ease': 'inOut'},
        {'t': 3.75, 'lon': 11.5, 'lat': 44.5, 'dist': 20, 'tilt': 72, 'heading': 0, 'ease': 'inOut'},
        {'t': 4.85, 'lon': 10.5, 'lat': 54.2, 'dist': 3.0, 'tilt': 80, 'heading': 0, 'ease': 'in'},
    ]
    if 'camera' in d:
        if not isinstance(d['camera'], list) or not d['camera']:
            raise ValueError('sets.three-years: camera debe ser una lista no vacía de claves')
        camera = deepcopy(d['camera'])
    else:
        camera = default_camera
        if list(target) != [10.5, 51.0]:
            _relocate_globe_camera(camera, target)
        for key in camera:
            key['t'] *= scale
    camera = [{**key, 't': start + key['t']} for key in camera]
    beats = []
    if caption is not None and caption.get('text', '3 YEARS LATER'):
        beats.append({
            'beat': 'hud', 't': start + caption.get('start', 0.85 * scale),
            'until': start + caption.get('end', 3.55 * scale),
            'text': caption.get('text', '3 YEARS LATER'),
            'x': caption.get('x', 0), 'y': caption.get('y', -90), 'size': caption.get('size', 92),
            'font': caption.get('font', 'display'), 'color': caption.get('color', WHITE),
            'typeDur': caption.get('typeDur', 1.0 * scale),
            **{key: caption[key] for key in ('sub', 'subSize', 'roll', 'fade', 'tracking', 'distress') if key in caption},
        })
    if title is not None and title.get('text', 'GERMANY'):
        beats.append({
            'beat': 'title', 't': start + title.get('start', 2.15 * scale),
            'text': title.get('text', 'GERMANY'), 'at': title.get('at', target),
            'size': title.get('size', 6.5), 'stagger': title.get('stagger', 0.06 * scale),
            'font': title.get('font', 'display'), 'color': title.get('color', RED),
            'heading': title.get('heading', 0), 'tilt': title.get('tilt', 0),
            'rise': title.get('rise', True),
            **{key: title[key] for key in ('depth', 'order', 'depthTest') if key in title},
        })
    globe_data = {'camera': camera, 'beats': beats}
    for key in ('globe', 'finish', 'spline'):
        if key in d:
            globe_data[key] = deepcopy(d[key])
    if 'shake' in d:
        globe_data['shake'] = [{**item, 'at': start + item.get('at', 0)} for item in d['shake']]
    return globe_sequence({**sc, 'data': globe_data}, ctx)



def stage_sequence(sc, ctx):
    """Maqueta: telones de Codex (cubren la vista) + cámara 3D + títulos 3D, paneles, banderas, humo, cohetes, ciudad y rótulos."""
    T0 = sc['t0']; d = sc['data']; sides = ctx['sides']; rel = lambda t: round(t - T0, 4)
    cam = [dict(k, t=rel(k['t'])) for k in d.get('camera', [])]
    L = []
    for b in d.get('backdrops', []):
        ta, tb = rel(b.get('t0', T0)), rel(b.get('t1', sc['t1']))
        L.append({'type': 'backdrop', 'image': b['image'], 'kb': keys((ta, b.get('kb0', [1.05, 0, 0])), (tb, b.get('kb1', [1.16, 0, 0]), b.get('ease', 'linear'))), 'gray': b.get('gray', 0),
                  'brightness': b.get('brightness', 1), 'contrast': b.get('contrast', 1), 't0': ta, 't1': tb, 'fadeIn': b.get('fadeIn', 0), 'fadeOut': b.get('fadeOut', 0), 'order': b.get('order', -100), 'flicker': b.get('flicker', 0)})
    for b in d.get('beats', []):
        k = b['beat']; t = rel(b.get('t', T0)); u = _until(b, rel)
        if _beats_common(k, b, t, rel, L, 'stage'): continue
        if k == 'title':
            L.append(title3d(b['text'], b['at'], b.get('size', 1.0), t0=t, heading=b.get('heading', 0), tilt=b.get('tilt', 0), color=b.get('color', RED), t1=u.get('t1'), font=b.get('font', 'display'),
                             rise=b.get('rise', True), face=b.get('face')))
        elif k == 'panels':
            for i, p in enumerate(b['items']):
                tp = rel(p.get('t', b.get('t', T0) + i * b.get('every', 0.8)))
                w = p.get('w', b.get('w', 3.2))
                aspect = p.get('aspect', ctx['aspect'](p['image']))
                if not isinstance(aspect, (int, float)) or not math.isfinite(aspect) or aspect <= 0:
                    raise ValueError('panel: aspect debe ser una proporción positiva')
                h = w / aspect
                lift = p.get('lift', b.get('lift', 0.4))
                spec = {'type': 'panel', 'image': p['image'], 'w': w, 'at': p['at'], 'heading': p.get('heading', 0), 'lift': lift, 'flicker': 0.3, 'border': 0.01,
                        'kb': keys((tp, [1.06, 0, 0]), (tp + 6, [1.2, 0.03, 0], 'linear')), 't0': tp - 0.01, **_until(p, rel),
                        'in': {'at': tp, 'dur': 0.5, 'ease': 'expoOut', 'from': {'offset': [0, -0.8, 0], 'opacity': 0}}}
                if p.get('coords'): spec['coords'] = p['coords']
                L.append(spec)
                if p.get('date') or p.get('ribbon'):
                    tb = {'date': p['date']} if p.get('date') else {'ribbon': p['ribbon'], 'sub': p.get('sub')}
                    side_x = p['at'][0] + (w * 0.5 if p.get('tagSide', 'right') == 'right' else -w * 0.5)
                    L.append({'type': 'tag', **tag_rows(tb), 'at': [side_x, p['at'][1] + lift + h * 0.55, p['at'][2] + 0.25], 'height': p.get('tagH', h * 0.42), 'pivot': 'center', 't0': tp + 0.3,
                              **_until(p, rel), 'in': pop(tp + 0.3, 0.3), 'distress': 0.12})
        elif k == 'flags':
            for i, f in enumerate(b['items']):
                tf = t + f.get('delay', i * 0.1)
                spec = {'type': 'flag', 'at': f['at'], 'w': f.get('w', b.get('w', 1.0)), **_flag_definition(sides, b, f), 'heading': f.get('heading', 0), 'phase': i * 0.9,
                        't0': tf, 'in': pop(tf, 0.35), **u, **_flag_options(b, f)}
                L.append(spec)
        elif k == 'tags':
            for i, g in enumerate(b['items']):
                tt = t + g.get('delay', i * 0.2)
                L.append({'type': 'tag', **tag_rows(g), 'at': g['at'], 'height': g.get('height', 0.9), 'pivot': g.get('pivot', 'bottom'), 'heading': g.get('heading', 0), 'roll': g.get('roll', 0),
                          'tilt': g.get('tilt', 0), 't0': tt, **(_until(g, rel) or u), 'in': pop(tt, 0.3), 'distress': 0.12})
        elif k == 'label':
            L.append({'type': 'label', 'text': b['text'], 'font': b.get('font', 'display'), 'size': 96, 'color': b.get('color', WHITE), 'at': b['at'], 'height': b.get('height', 1.0), 'tilt': b.get('tilt', -90),
                      'heading': b.get('heading', 0), 'roll': b.get('roll', 0), 'distress': b.get('distress', 0.3), 't0': t, **u,
                      'in': {'at': t, 'dur': 0.4, 'ease': 'expoOut', 'from': {'opacity': 0}}, **({'bg': b['bg'], 'pad': b.get('pad', [16, 6])} if b.get('bg') else {})})
        elif k == 'rockets':
            L.append({'type': 'rockets', 'at': b['at'], 'dir': b.get('dir', [6, 3.2, -4]), 'count': b.get('count', 14), 'window': b.get('window', 1.2), 'from': t, 'spread': b.get('spread', [2, 0.2, 1]), 'seed': 9,
                      'size': b.get('size', [0.05, 0.08])})
        elif k == 'snow':
            L.append({'type': 'snow', 'at': b.get('at', [0, 4, 0]), 'rate': b.get('rate', 60), 'from': t - 6, 'to': u.get('t1', rel(sc['t1'])), 'spread': b.get('spread', [12, 3, 8]), 'seed': 4})
        elif k == 'sprites':
            for s in b['items']:
                sp = {'type': 'sprite', **{kk: vv for kk, vv in s.items() if kk not in ('t', 'until')}, 't0': rel(s['t']) if 't' in s else t, **_until(s, rel)}
                for kk in KEYED:
                    if kk in sp: sp[kk] = shift_keys(sp[kk], -T0)
                L.append(sp)
        elif k == 'city':
            L.append({'type': 'city', **b['spec'], 't0': t})
        elif k == 'arrow':
            L.append({'type': 'arrow', 'path': b['path'], 'width': b.get('width', 1.0), 'head': b.get('head'), 'fill': b.get('fill', RED), 'rail': b.get('rail', GOLD), 'railWidth': b.get('railWidth', 0.12),
                      'progress': keys((t, 0), (t + b.get('dur', 1.0), 1, 'out')), 't0': t, 'alt': b.get('alt', 0.03)})
        elif k == 'emblem':
            L.append({'type': 'shape', 'kind': 'emblem', 'emblem': b['emblem'], 'color': b.get('color', RED), 'w': b.get('w', 2), 'at': b['at'], 'heading': b.get('heading', 0), 'tilt': b.get('tilt', 0),
                      'distress': 0.25, 't0': t, 'in': pop(t, 0.4), **u})
        elif k == 'roundel':
            sd = sides[b.get('side', 'enemy')]
            L.append({'type': 'roundel', 'at': b['at'], 'size': b.get('size', 2), 'fill': b.get('fill', sd.get('roundelFill')), 'emblem': b.get('emblem', sd['emblem']), 'emblemColor': b.get('emblemColor', sd.get('emblemColor')),
                      'tilt': b.get('tilt', 0), 'heading': b.get('heading', 0), 'distress': 0.2, 't0': t, 'in': pop(t, 0.45), **u})
        else:
            raise ValueError(f'beat desconocido en maqueta: {k}')
    shot = {'world': 'stage', 'bg': d.get('bg', '#d8d8d4'), 'camera': {'keys': cam, 'spline': d.get('spline', False), 'shake': [dict(s, at=rel(s['at'])) for s in d.get('shake', [])]}, 'layers': L}
    if d.get('fog'): shot['fog'] = d['fog']
    if d.get('finish'): shot['finish'] = d['finish']
    return [shot]

# ── escenarios reutilizables del catálogo ─────────────────────────────
def _scale_set_layer(layer, scale):
    """Escala tiempos de una capa sin alterar sus valores ni coordenadas."""
    for field in ('t0', 't1', 'from', 'to', 'inAt', 'outAt', 'fadeIn', 'fadeOut', 'dur', 'stagger'):
        if isinstance(layer.get(field), (int, float)):
            layer[field] = round(layer[field] * scale, 4)
    for field in KEYED:
        if is_keys(layer.get(field)):
            layer[field] = [[round(frame[0] * scale, 4), *frame[1:]] for frame in layer[field]]
    for field in ('in', 'out', 'letters'):
        if isinstance(layer.get(field), dict):
            for prop in ('at', 'dur', 'stagger'):
                if isinstance(layer[field].get(prop), (int, float)):
                    layer[field][prop] = round(layer[field][prop] * scale, 4)
    for burst in layer.get('bursts', []):
        for prop in ('at', 'window'):
            if isinstance(burst.get(prop), (int, float)):
                burst[prop] = round(burst[prop] * scale, 4)
    if 'texts' in layer:
        layer['texts'] = [[round(t * scale, 4), text] for t, text in layer['texts']]


def _scale_set_times(data, scale):
    def scale_fields(obj, fields):
        for field in fields:
            if isinstance(obj.get(field), (int, float)):
                obj[field] = round(obj[field] * scale, 4)

    for key in data.get('camera', []):
        scale_fields(key, ('t',))
    for item in data.get('backdrops', []):
        scale_fields(item, ('t0', 't1', 'fadeIn', 'fadeOut'))
    for clip in data.get('clips', []):
        scale_fields(clip, ('t0',))
        if scale != 1:
            for layer in clip.get('layers', []):
                _scale_set_layer(layer, scale)
            for shake in clip.get('shake', []):
                scale_fields(shake, ('at', 'dur'))
    for beat in data.get('beats', []):
        scale_fields(beat, ('t', 'until', 'dur', 'delay', 'every', 'stagger', 'window', 'typeDur'))
        for item in beat.get('items', []):
            if isinstance(item, dict):
                scale_fields(item, ('t', 'until', 'dur', 'delay', 'window'))
                if beat.get('beat') == 'sprites' and scale != 1:
                    for field in KEYED:
                        if is_keys(item.get(field)):
                            item[field] = [[round(frame[0] * scale, 4), *frame[1:]] for frame in item[field]]
        if beat.get('beat') == 'counter':
            beat['texts'] = [[round(t * scale, 4), text] for t, text in beat.get('texts', [])]
        if scale != 1:
            for layer in beat.get('layers', []):
                _scale_set_layer(layer, scale)
    for item in data.get('shake', []):
        scale_fields(item, ('at', 'dur'))


def _absolute_set_times(data, start):
    def shift(obj, fields):
        for field in fields:
            if isinstance(obj.get(field), (int, float)):
                obj[field] = round(start + obj[field], 4)

    for key in data.get('camera', []):
        shift(key, ('t',))
    for item in data.get('backdrops', []):
        shift(item, ('t0', 't1'))
    for clip in data.get('clips', []):
        shift(clip, ('t0',))
        if 'layers' in clip:
            clip['layers'] = [shift_layer(layer, start) for layer in clip['layers']]
    for beat in data.get('beats', []):
        shift(beat, ('t', 'until'))
        for item in beat.get('items', []):
            if isinstance(item, dict):
                shift(item, ('t', 'until'))
                if beat.get('beat') == 'sprites':
                    for field in KEYED:
                        if field in item:
                            item[field] = shift_keys(item[field], start)
        if beat.get('beat') == 'counter':
            beat['texts'] = [[round(start + t, 4), text] for t, text in beat.get('texts', [])]
    for item in data.get('shake', []):
        shift(item, ('at',))


def _relocate_set_layer(layer, rotate):
    """Traslada capas geográficas directas, preservando sus orientaciones y altitud."""
    if layer.get('space') == 'screen':
        return
    at = layer.get('at')
    if isinstance(at, dict) and 'lon' in at and 'lat' in at:
        coordinates = [at['lon'], at['lat']]
        lon, lat = _rotate_geo_position(coordinates, rotate)[:2]
        layer['at'] = {**at, 'lon': lon, 'lat': lat}
    elif isinstance(at, list) and len(at) >= 2 and all(isinstance(v, (int, float)) for v in at[:2]):
        coordinates = at[:2]
        layer['at'] = _rotate_geo_position(at, rotate)
    else:
        return
    if layer.get('face') in ('yaw', 'camera'):
        return
    for key in ('heading', 'portraitHeading'):
        heading = layer.get(key)
        if isinstance(heading, (int, float)) and not isinstance(heading, bool):
            # El rumbo de una capa gira desde el este hacia el norte, opuesto al de cámara.
            layer[key] = -_rotate_geo_heading(coordinates, -heading, rotate)
        elif is_keys(heading):
            layer[key] = [[frame[0], -_rotate_geo_heading(coordinates, -frame[1], rotate), *frame[2:]]
                          for frame in heading]


def _relocate_map_set(data, origin, destination):
    rotate = _globe_rotation(origin, destination)
    _rotate_camera(data.get('camera', []), rotate)
    for beat in data.get('beats', []):
        kind = beat.get('beat')
        if kind == 'territory':
            continue
        at = beat.get('at')
        if isinstance(at, list) and len(at) >= 2:
            face = beat.get('face', 'yaw' if kind == 'tag' else None)
            if kind in ('title', 'roundel', 'label', 'tag') and face not in ('yaw', 'camera'):
                beat['heading'] = -_rotate_geo_heading(at, -beat.get('heading', 0), rotate)
            beat['at'] = _rotate_geo_position(at, rotate)
        if isinstance(beat.get('path'), list):
            beat['path'] = [_rotate_geo_position(p, rotate) for p in beat['path']]
        for layer in beat.get('layers', []):
            _relocate_set_layer(layer, rotate)
        if kind == 'tokens':
            beat['items'] = [_rotate_geo_position(item, rotate) for item in beat.get('items', [])]
            continue
        for item in beat.get('items', []):
            if not isinstance(item, dict):
                continue
            at = item.get('at')
            if isinstance(at, list) and len(at) >= 2:
                if kind == 'panels' and item.get('face') not in ('yaw', 'camera'):
                    item['heading'] = -_rotate_geo_heading(at, -item.get('heading', 0), rotate)
                item['at'] = _rotate_geo_position(at, rotate)
            if isinstance(item.get('path'), list):
                item['path'] = [_rotate_geo_position(p, rotate) for p in item['path']]


def _replace_set_values(value, images, flags, preset_assets):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ('image', 'train', 'ground', 'paper', 'cutout', 'emblem', 'badge', 'cloth') and isinstance(item, str):
                image_id = next((name for name, spec in preset_assets.items() if spec['file'] == item), item)
                value[key] = images.get(item, images.get(image_id, item))
            elif key == 'flag' and isinstance(item, str):
                value[key] = flags.get(item, item)
            else:
                _replace_set_values(item, images, flags, preset_assets)
    elif isinstance(value, list):
        for item in value:
            _replace_set_values(item, images, flags, preset_assets)


def _formation_offset(layers, offset, name):
    """Mueve conjuntamente los sprites de aviones y bombas conservando sus rutas."""
    if (not isinstance(offset, (list, tuple)) or len(offset) != 3
            or any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in offset)):
        raise ValueError(f'sets.{name}: formationOffset debe ser [x,y,z]')
    def translate(position):
        if isinstance(position, list) and len(position) >= 3 and all(isinstance(v, (int, float)) for v in position[:3]):
            return [position[i] + offset[i] for i in range(3)] + position[3:]
        return position
    for layer in layers:
        if layer.get('type', 'sprite') != 'sprite':
            continue
        at = layer.get('at')
        if is_keys(at):
            layer['at'] = [[frame[0], translate(frame[1]), *frame[2:]] for frame in at]
        elif isinstance(at, list):
            layer['at'] = translate(at)


def _replace_texts(value, mapping):
    """replace = {texto actual: texto nuevo}: cambia rótulos de un escenario sin reescribir sus capas."""
    if isinstance(value, dict):
        for key in ('text', 'word', 'kicker', 'caption', 'name', 'big', 'small'):
            if isinstance(value.get(key), str) and value[key] in mapping:
                value[key] = mapping[value[key]]
        if isinstance(value.get('texts'), list):
            value['texts'] = [[row[0], mapping.get(row[1], row[1])] if isinstance(row, list) and len(row) == 2 and isinstance(row[1], str) else row
                              for row in value['texts']]
        for child in value.values():
            _replace_texts(child, mapping)
    elif isinstance(value, list):
        for child in value:
            _replace_texts(child, mapping)


def _set_replace(name, options, shots):
    mapping = options.get('replace')
    if mapping is None:
        return shots
    if not isinstance(mapping, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in mapping.items()):
        raise ValueError(f'sets.{name}: replace debe ser un objeto {{texto actual: texto nuevo}}')
    _replace_texts(shots, mapping)
    return shots


def reusable_screen_set(sc, ctx, preset, options):
    """Plantilla 2D: parámetros simples y, opcionalmente, capas/cámara completas."""
    name = sc['recipe'].removeprefix('sets.')
    duration = sc['t1'] - sc['t0']
    if duration <= 0:
        raise ValueError(f'sets.{name}: t1 debe ser mayor que t0')
    ratio = duration / preset['duration']
    images = options.get('images', {})
    if not isinstance(images, dict) or any(not isinstance(k, str) or not isinstance(v, str) or not v for k, v in images.items()):
        raise ValueError(f'sets.{name}: images necesita claves y rutas de imagen')
    special = {'images', 'layers', 'camera', 'finish', 'formationOffset', 'replace'}
    if name == 'victory':
        special.add('texts')
    data = deepcopy(preset['data'])
    data.update(deepcopy({key: value for key, value in options.items() if key not in special}))
    if name == 'stamp-1945' and (not isinstance(data.get('year'), str) or len(data['year']) != 4):
        raise ValueError('sets.stamp-1945: year debe tener cuatro caracteres')
    if name == 'push' and (not isinstance(data.get('words'), list) or not data['words']):
        raise ValueError('sets.push: words debe ser una lista no vacía')
    if name in ('photo-cards', 'paper-reichstag'):
        cards = data.get('cards')
        if not isinstance(cards, list) or not cards or any(not isinstance(card, dict) or not isinstance(card.get('image'), str) or not card['image'] for card in cards):
            raise ValueError(f'sets.{name}: cards debe contener al menos una imagen')
    if name == 'diary':
        fly_at, pages = data.get('flyAt', 0.55), data.get('pages', 5)
        if isinstance(fly_at, bool) or not isinstance(fly_at, (int, float)) or not math.isfinite(fly_at) or not 0 <= fly_at <= 1:
            raise ValueError('sets.diary: flyAt debe estar entre 0 y 1')
        if isinstance(pages, bool) or not isinstance(pages, int) or not 0 <= pages <= 30:
            raise ValueError('sets.diary: pages debe ser un entero entre 0 y 30')
    if name == 'victory' and 'texts' in options:
        texts = options['texts']
        if not isinstance(texts, list) or len(texts) > len(data.get('closingLayers', [])):
            raise ValueError('sets.victory: texts debe contener listas de líneas, una por rótulo')
        for layer, lines in zip(data.get('closingLayers', []), texts):
            if lines is None:
                continue
            if not isinstance(lines, list) or len(lines) > len(layer.get('lines', [])) or any(not isinstance(line, str) for line in lines):
                raise ValueError('sets.victory: cada rótulo necesita una lista de textos')
            for row, text in zip(layer['lines'], lines):
                row['text'] = text
    if name == 'old-young-weak':
        parts = data.get('parts')
        if not isinstance(parts, list) or not parts:
            raise ValueError('sets.old-young-weak: parts debe ser una lista no vacía')
        previous = -1
        for part in parts:
            if not isinstance(part, dict) or not isinstance(part.get('image'), str) or not isinstance(part.get('word'), str):
                raise ValueError('sets.old-young-weak: cada parte necesita image, word y t')
            t = part.get('t')
            if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t) or t < 0 or t <= previous:
                raise ValueError('sets.old-young-weak: los tiempos de parts deben ser crecientes')
            previous = t
        last_time = previous if 'parts' in options else previous * ratio
        frame_time = data.get('frameAt', 4.2)
        if 'frameAt' not in options:
            frame_time *= ratio
        if not isinstance(frame_time, (int, float)) or not math.isfinite(frame_time) or last_time >= frame_time:
            raise ValueError('sets.old-young-weak: frameAt debe ser posterior a la última parte')

    # La composición se genera con su duración original y luego se escala. Los
    # tiempos explícitos del usuario ya son locales a la duración elegida.
    if ratio != 1:
        if 'words' in options:
            for word in data.get('words', []):
                if isinstance(word.get('at'), (int, float)):
                    word['at'] /= ratio
        if 'parts' in options:
            for part in data.get('parts', []):
                part['t'] /= ratio
        for field in ('cards', 'arrows'):
            if field in options:
                for item in data.get(field, []):
                    if isinstance(item, dict) and isinstance(item.get('t'), (int, float)):
                        item['t'] /= ratio
        if 'closingLayers' in options:
            for layer in data.get('closingLayers', []):
                _scale_set_layer(layer, 1 / ratio)
        for key in ('fadeAt', 'fadeDur'):
            if key in options and isinstance(data.get(key), (int, float)):
                data[key] /= ratio
        for key in ('frameAt', 'bloodAt'):
            if key in options and isinstance(data.get(key), (int, float)):
                data[key] /= ratio
    _replace_set_values(data, images, {}, preset['assets'])
    ctx.setdefault('bundled_art', {}).update(deepcopy(preset['assets']))
    base = {'banner': banner, 'stencil_collage': stencil_collage,
            'emblem_stamp': emblem_stamp, 'cutout_collage': cutout_collage,
            'photo_cards': photo_cards, 'diary': diary, 'bars_title': bars_title,
            'insignia': insignia, 'city_plan': city_plan, 'sunburst_title': sunburst_title,
            'run_to': run_to, 'finale': finale, 'screen': screen}[preset['source_recipe']]
    shots = base({**sc, 't0': 0, 't1': preset['duration'], 'data': data}, ctx)
    shot = shots[0]
    if ratio != 1:
        for layer in shot.get('layers', []):
            _scale_set_layer(layer, ratio)
        camera = shot.get('camera', {})
        for frame in camera.get('keys', []):
            if isinstance(frame.get('t'), (int, float)):
                frame['t'] = round(frame['t'] * ratio, 4)
        for shake in camera.get('shake', []):
            for key in ('at', 'dur'):
                if isinstance(shake.get(key), (int, float)):
                    shake[key] = round(shake[key] * ratio, 4)
    if 'layers' in options:
        if not isinstance(options['layers'], list):
            raise ValueError(f'sets.{name}: layers debe ser una lista')
        shot['layers'] = deepcopy(options['layers'])
    if 'camera' in options:
        if not isinstance(options['camera'], dict):
            raise ValueError(f'sets.{name}: camera debe ser un objeto')
        shot['camera'] = deepcopy(options['camera'])
    if 'finish' in options:
        if not isinstance(options['finish'], dict):
            raise ValueError(f'sets.{name}: finish debe ser un objeto')
        shot['finish'] = deepcopy(options['finish'])
    if 'formationOffset' in options:
        if name != 'bomber-close':
            raise ValueError(f'sets.{name}: formationOffset solo se usa en bombarderos')
        _formation_offset(shot['layers'], options['formationOffset'], name)
    _replace_set_values(shot, images, {}, preset['assets'])
    if 'portrait' not in sc and preset.get('portrait'):
        camera = shot.setdefault('camera', {})
        for source, dest in (('width', 'portraitWidth'), ('fovScale', 'portraitFovScale'), ('fov', 'portraitFov')):
            if source in preset['portrait']:
                camera.setdefault(dest, preset['portrait'][source])
    if 'in' not in sc and preset.get('in'):
        shot['in'] = deepcopy(preset['in'])
    return _set_replace(name, options, shots)


def reusable_set(sc, ctx):
    """Compone un escenario del catálogo con tiempos locales y datos sustituibles."""
    name = sc['recipe'].removeprefix('sets.')
    path = Path(__file__).resolve().parent.parent / 'presets/set-demos.json'
    preset = json.loads(path.read_text())['sets'][name]
    options = sc.get('data', {})
    if not isinstance(options, dict):
        raise ValueError(f'sets.{name}: data debe ser un objeto')
    if preset['world'] == 'screen':
        return reusable_screen_set(sc, ctx, preset, options)
    duration = sc['t1'] - sc['t0']
    if duration <= 0:
        raise ValueError(f'sets.{name}: t1 debe ser mayor que t0')
    data = deepcopy(preset['data'])
    _scale_set_times(data, duration / preset['duration'])

    for key in ('camera', 'backdrops', 'beats', 'clips', 'zoom', 'globe', 'finish', 'spline', 'shake', 'fog', 'bg'):
        if key in options:
            data[key] = deepcopy(options[key])
    if 'formationOffset' in options:
        if name != 'bombers':
            raise ValueError(f'sets.{name}: formationOffset solo se usa en bombarderos')
        for beat in data.get('beats', []):
            if beat.get('beat') == 'sprites':
                _formation_offset(beat.get('items', []), options['formationOffset'], name)

    if preset['world'] == 'footage':
        clips = data.get('clips')
        if not isinstance(clips, list) or not clips:
            raise ValueError(f'sets.{name}: clips debe ser una lista no vacía')
        previous = -1
        for clip in clips:
            if not isinstance(clip, dict) or not isinstance(clip.get('image'), str) or not clip['image']:
                raise ValueError(f'sets.{name}: cada clip necesita una imagen')
            t = clip.get('t0')
            if (isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t)
                    or not previous < t < duration):
                raise ValueError(f'sets.{name}: clips necesita tiempos t0 crecientes dentro de la duración')
            previous = t
        if clips[0]['t0'] != 0:
            raise ValueError(f'sets.{name}: el primer clip debe comenzar en t0 = 0')

    target = options.get('target', preset.get('target'))
    if 'relocate' in options and not isinstance(options['relocate'], bool):
        raise ValueError(f'sets.{name}: relocate debe ser true o false')
    if 'target' in options:
        if preset['world'] != 'globe':
            raise ValueError(f'sets.{name}: target solo se usa en escenarios de globo')
        if (not isinstance(target, (list, tuple)) or len(target) != 2
                or any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in target)
                or not -180 <= target[0] <= 180 or not -90 <= target[1] <= 90):
            raise ValueError(f'sets.{name}: target debe ser [longitud, latitud] en grados')
        if list(target) != preset['target'] and options.get('relocate', True):
            _relocate_map_set(data, preset['target'], target)
            # Los países reales se indican para el nuevo lugar; no se trasladan fronteras históricas.
            data['beats'] = [b for b in data.get('beats', []) if b.get('beat') != 'territory']

    if 'territory' in options:
        if preset['world'] != 'globe':
            raise ValueError(f'sets.{name}: territory solo se usa en escenarios de globo')
        territory = options['territory']
        if territory is not None and not isinstance(territory, dict):
            raise ValueError(f'sets.{name}: territory debe ser un objeto o null')
        beats = data.get('beats', [])
        first = next((i for i, beat in enumerate(beats) if beat.get('beat') == 'territory'), 0)
        beats = [beat for beat in beats if beat.get('beat') != 'territory']
        if territory is not None:
            spec = {'beat': 'territory', 't': 0, 'origin': target}
            spec.update(deepcopy(territory))
            spec['beat'] = 'territory'
            beats.insert(first, spec)
        data['beats'] = beats

    if 'labels' in options:
        labels = options['labels']
        if not isinstance(labels, list):
            raise ValueError(f'sets.{name}: labels debe ser una lista')
        targets = []
        for beat in data.get('beats', []):
            if beat.get('beat') == 'label':
                targets.append(beat)
            targets.extend(layer for layer in beat.get('layers', []) if layer.get('type') == 'label')
        if len(labels) > len(targets):
            raise ValueError(f'sets.{name}: labels tiene más entradas que rótulos')
        for layer, replacement in zip(targets, labels):
            if replacement is None:
                continue
            if isinstance(replacement, str):
                replacement = {'text': replacement}
            if not isinstance(replacement, dict) or 'beat' in replacement or 'type' in replacement:
                raise ValueError(f'sets.{name}: cada label debe ser texto, objeto o null')
            replacement = deepcopy(replacement)
            existing_lines = layer.get('portraitLines')
            lines = replacement.pop('portraitLines', None)
            if lines is None and existing_lines and 'text' in replacement:
                text = replacement['text']
                if not isinstance(text, str):
                    raise ValueError(f'sets.{name}: el texto de label debe ser una cadena')
                words = text.split()
                if len(words) > 1:
                    pivot = min(range(1, len(words)), key=lambda i: abs(len(' '.join(words[:i])) - len(' '.join(words[i:]))))
                    lines = [' '.join(words[:pivot]), ' '.join(words[pivot:])]
                else:
                    lines = [text, '']
            if lines is not None:
                if not isinstance(lines, list) or not lines:
                    raise ValueError(f'sets.{name}: portraitLines debe ser una lista no vacía')
                normalized = []
                for i, line in enumerate(lines):
                    style = deepcopy(existing_lines[min(i, len(existing_lines) - 1)]) if existing_lines else {}
                    if isinstance(line, str):
                        style['text'] = line
                    elif isinstance(line, dict):
                        style.update(line)
                    else:
                        raise ValueError(f'sets.{name}: cada línea móvil debe ser texto u objeto')
                    normalized.append(style)
                replacement['portraitLines'] = normalized
            layer.update(replacement)

    if 'texts' in options:
        texts = options['texts']
        if not isinstance(texts, list):
            raise ValueError(f'sets.{name}: texts debe ser una lista')
        targets = [b for b in data.get('beats', []) if b.get('beat') in ('hud', 'title')]
        if len(texts) > len(targets):
            raise ValueError(f'sets.{name}: texts tiene más entradas que rótulos')
        for beat, replacement in zip(targets, texts):
            if replacement is None:
                continue
            if isinstance(replacement, str):
                beat['text'] = replacement
            elif isinstance(replacement, dict):
                if 'beat' in replacement:
                    raise ValueError(f'sets.{name}: texts no cambia el tipo de beat')
                beat.update(deepcopy(replacement))
            else:
                raise ValueError(f'sets.{name}: cada texto debe ser cadena, objeto o null')

    images = options.get('images', {})
    flags = options.get('flags', {})
    if not isinstance(images, dict) or not isinstance(flags, dict):
        raise ValueError(f'sets.{name}: images y flags deben ser objetos')
    if any(not isinstance(k, str) or not isinstance(v, str) or not v for k, v in images.items()):
        raise ValueError(f'sets.{name}: images necesita claves y rutas de imagen')
    if any(not isinstance(k, str) or not isinstance(v, str) or not v for k, v in flags.items()):
        raise ValueError(f'sets.{name}: flags necesita identificadores de bandera')
    _replace_set_values(data, images, flags, preset['assets'])
    ctx.setdefault('bundled_art', {}).update(deepcopy(preset['assets']))
    _absolute_set_times(data, sc['t0'])
    sequence = {'stage': stage_sequence, 'globe': globe_sequence, 'footage': footage}[preset['world']]
    shots = sequence({**sc, 'data': data}, ctx)
    if 'portrait' not in sc and preset.get('portrait'):
        camera = shots[0].setdefault('camera', {})
        for source, dest in (('width', 'portraitWidth'), ('fovScale', 'portraitFovScale'), ('fov', 'portraitFov')):
            if source in preset['portrait']:
                camera.setdefault(dest, preset['portrait'][source])
    if 'in' not in sc and preset.get('in'):
        shots[0]['in'] = deepcopy(preset['in'])
    return _set_replace(name, options, shots)



RECIPES = {
    'insignia': insignia, 'footage': footage, 'stencil_collage': stencil_collage, 'emblem_stamp': emblem_stamp, 'cutout_collage': cutout_collage,
    'banner': banner, 'bars_title': bars_title, 'sunburst_title': sunburst_title, 'run_to': run_to, 'photo_cards': photo_cards, 'diary': diary,
    'city_plan': city_plan, 'finale': finale, 'screen': screen, 'globe_sequence': globe_sequence, 'sets.three-years': globe_intro, 'stage_sequence': stage_sequence,
    'sets.barbarossa': reusable_set, 'sets.typhoon': reusable_set, 'sets.casualties': reusable_set, 'sets.stalingrad': reusable_set, 'sets.seelow': reusable_set,
    'sets.years': reusable_set, 'sets.allied': reusable_set,
    'sets.explosions': reusable_set, 'sets.seelow-top': reusable_set,
    'sets.assault-cuts': reusable_set, 'sets.offensive': reusable_set, 'sets.train': reusable_set,
    'sets.archive-1': reusable_set, 'sets.defenses': reusable_set, 'sets.target': reusable_set,
    'sets.street-war': reusable_set, 'sets.berlin-map': reusable_set, 'sets.street-assault': reusable_set,
    'sets.banner': reusable_set, 'sets.push': reusable_set, 'sets.stamp-1945': reusable_set,
    'sets.old-young-weak': reusable_set,
    'sets.archive-2': reusable_set, 'sets.reichstag-model': reusable_set, 'sets.photo-cards': reusable_set,
    'sets.fast-cuts': reusable_set, 'sets.statue-bridge': reusable_set, 'sets.diary': reusable_set,
    'sets.archive-3': reusable_set, 'sets.bars-seelow': reusable_set, 'sets.tank': reusable_set,
    'sets.paper-reichstag': reusable_set,
    'sets.insignia': reusable_set, 'sets.bombers': reusable_set, 'sets.bomber-close': reusable_set,
    'sets.street-plan': reusable_set, 'sets.archive-dark': reusable_set, 'sets.enter-berlin': reusable_set,
    'sets.archive-4': reusable_set, 'sets.bars-through': reusable_set, 'sets.archive-5': reusable_set,
    'sets.interior': reusable_set, 'sets.hitler-dead': reusable_set, 'sets.arrow-down': reusable_set,
    'sets.run-to': reusable_set, 'sets.archive-6': reusable_set, 'sets.victory': reusable_set,
}

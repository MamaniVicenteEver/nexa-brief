"""Frontline · componentes y escenarios de la réplica «Japan 1941» (Pacífico) para el Showcase y el MCP.

El guion de muestra showcase/japan-1941.story.json es una copia del video japan-1941 que usa solo arte de la
plantilla (los clips de archivo se sustituyen por fotos). De él salen 21 escenarios reutilizables (sets.*) que se
guardan en presets/set-demos.json con tiempos locales, y sus fichas del Showcase. build_catalog.py lo importa.
"""
from copy import deepcopy
import json
import re
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
STORY = ENGINE / 'showcase/japan-1941.story.json'
SCENE_REL = 'showcase/japan-1941.scene.json'
RED, INK, PAPER = '#a3191b', '#151515', '#efeee9'
CRIMSON = '#7a1a22'

# escena del guion de muestra → (escenario, etiqueta, resumen, guía de datos)
SETS = {
    'paint-emblem': ('paint-emblem', 'Emblema pintado a pincel', 'Mapa en relieve oscuro: un emblema se pinta a pincel sobre el territorio, se cierra un aro de tinta y la tinta roja se expande.',
                     'beats[layers].layers[0]: roundel con reveal brush (emblem, emblemColor, radius, revealDir); territory: countries y origin.'),
    'axis-europe': ('axis-map', 'Mapa claro con bloque y águila', 'Mapa claro (mares blancos, tierra gris) con un bloque de países en carmesí, insignia redonda y águila genérica encima.',
                    'territory.countries: lista de países; layers: roundel (emblema) y sprite cut-eagle (image, w, at {lon,lat}).'),
    'flight-east': ('flight-east', 'Vuelo rasante al horizonte', 'Vuelo rápido hacia el este que baja hasta el horizonte curvo con neblina.',
                    'camera: claves {t, lon, lat, dist, tilt, heading}; bg: color del cielo; globe.haze para la neblina.'),
    'rising-sun': ('rising-sun', 'Sol naciente y letras 3D', 'En el horizonte sale un sol rojo y se levantan letras 3D de pie sobre el terreno (JAPAN / TERRITORIAL EXPANSION).',
                   'beats title: text, at [lon, lat, alt], size, heading (−90 mira al oeste), font impact; layers roundel: sol (fill, radius, at con alt animada).'),
    'bands': ('bands', 'Bandas curvas convergentes', 'Cinco bandas curvas oscuras y carmesí barren el mapa y convergen sobre un punto mientras la cámara pasa a vista cenital.',
              'arrows.items[].path: puntos [lon, lat] (último punto común); width; head {len: 0.001} sin punta.'),
    'asia-ink': ('asia-ink', 'Tinta sobre países, rayos y aviones', 'La tinta roja cubre países recortados por un recuadro; rayos del sol naciente y siluetas de aviones que salen del centro.',
                 'territory.countries + clip [oeste, sur, este, norte]; rays: pos, color, opacity; layers sprite: aviones con at animado.'),
    'hirohito': ('leader-card', 'Tarjeta del dirigente', 'Fondo rojo con rayos oscuros, recorte del retrato y bloque de texto (kanji, cargo, nombre, país); a mitad cambia a papel con texto carmesí y gris.',
                 'layers label: text, font (jp para kanji, impact), size, color, at; sprite: image del retrato (cut-*); t1/t0 separan las dos fases.'),
    'china-1937': ('place-stamp', 'Archivo con sello de lugar', 'Montaje de archivo con sello carmesí abajo a la izquierda: año pequeño sobre el nombre del lugar.',
                   'clips[].image (arc-* o vid-* con videoStart); clips[].layers: label con lines [{año}, {lugar}].'),
    'years': ('year-blots', 'Fecha entre manchas de tinta', 'Manchas de tinta en forma de árbol y un año que cambia a otro revelado con tinta.',
              'layers shape blots (count, seed, color); label 1935 y 1940 con reveal ink.'),
    'embargo': ('embargo-board', 'Tablero con bandera y texto cinético', 'Cielo nublado, bandera que flamea, retrato en tinta y frases que entran girando (exigencia y sanción); la cámara cae hacia el suelo al final.',
                'layers flag (flag, w, h, windMps), sprite retrato (ink), labels con t0/t1 e in; camera pitch/rot al final.'),
    'oil-embargo': ('oil-embargo', 'Bandera suelo, oleoductos y bombas de petróleo', 'La bandera se tiende como suelo, sus franjas se levantan como oleoductos, cifras en pantalla (L●SES, 90 % → 0) y filas de bombas de petróleo; pasan aviones.',
                    'flagplane (flag/design), pipes (count, spacing, radius, progress), pumpjack (rows {count, dz, yaw}, scale, progress), labels space screen.'),
    'zeros': ('zeros-attack', 'Cazas entre nubes y bomba', 'Formación de cazas entre nubes, uno pasa cerca de la cámara y otro suelta una bomba.',
              'backdrop (nubes), sprites de aviones (image, w, at animado), sprite de bomba con caída.'),
    'newspaper': ('newspaper', 'Periódico que entra girando', 'Portada de periódico compuesta por JSON (titular, subtítulos, fotos) que entra girando sobre otra hoja.',
                  'newspaper: headline, subheads [2], photos [{image, x, y, w, h}], at/roll/scale animados.'),
    'gate': ('film-gate', 'Visor de proyector', 'Plano de archivo visto a través de un visor de esquinas redondeadas.',
             'clips[].layers: shape gate (margin, radius, soft, at).'),
    'production-drive': ('production-drive', 'Collage de esquirlas con titular', 'Fondo teal con motor de avión, esquirlas de vidrio con archivo dentro y titular pesado en cinco líneas.',
                         'shards: [{points, image, t}]; labels con scale [1.5, 1, 1] para ensanchar; finish look teal.'),
    'military': ('military-mfg', 'Estarcido con bombas 3D', 'Destello, rótulo estarcido que se quema sobre rayado de taller y bombas 3D que caen.',
                 'labels stencil con reveal burn; shape hatch; ordnance kind bomb (length, at animado, spin).'),
    'ordnance-table': ('ordnance-table', 'Mesa de armamento 3D', 'Bombas, proyectiles y fuselaje 3D sobre un suelo rayado con texto pintado.',
                       'ordnance (kind bomb|shell|fuselage, length, tilt, heading, spin); shape hatch; label tumbada (tilt −90).'),
    'aviation': ('aviation-counter', 'Contador con avión hacia cámara', 'Avión recortado que se acerca a cámara, rótulo estarcido, esfera de manómetro, fila de iconos y contador que sube.',
                 'sprite (cut-*) con scale animado; shape dial; label texts [[t, cifra]] para el contador; finish color conserva el azul.'),
    'levels': ('production-levels', 'Niveles de producción', 'Cadena de montaje con vehículos que avanzan y una cifra grande que sube.',
               'label texts [[t, valor]]; sprites con at animado; shape hatch y rect para la cinta.'),
    'tanks-chart': ('line-chart', 'Gráfica de línea', 'Titular en tres líneas y una gráfica de línea que se dibuja con valores en los extremos.',
                    'shape line: points [[x 0..1, y 0..1]], reveal wipe con progress; labels de valores.'),
    'soldier': ('soldier-sheet', 'Ficha del soldado', 'Dibujo de soldado que gira en cinco poses, sello diagonal, estrellas, grado, nombre, unidad y número; acercamiento y fundido a blanco.',
                'sprites cut-soldier-1..5 con t0/t1; label en diagonal (roll); shape emblem star; rect blanco con opacity para el fundido.'),
}

LOOKS = [('pacific', 'Pacífico', 'Blanco y negro contrastado con carmesí, viñeta fuerte, grano y rayas (réplica Japan 1941).'),
         ('teal', 'Teal', 'Tono verde azulado claro para collages de producción y archivo en color.')]


def layers(P, scene, screen_shot, stage_shot, K):
    """Fichas de las capas y formas nuevas con una demo mínima cada una."""
    return [
        ('pumpjack', 'Bomba de petróleo', 'Caballete en A con balancín, cabeza de caballo y manivela que se mueven; puede repetirse en filas y subir desde el suelo.',
         {'scale': P('number', 1, 'tamaño (la máquina mide unos 5 de alto)'), 'speed': P('number', 0.35, 'ciclos por segundo'), 'amp': P('number', 16, 'grados del balancín'),
          'phase': P('number', 0, 'fase 0..1'), 'rows': P('object', '{count:1}', '{count, dx, dz, jitter, yaw, phaseStep}: repetir en fila'),
          'progress': P('keys', 1, '0 enterrada .. 1 arriba'), 'color': P('color', '#0e0e0e', 'silueta')},
         lambda: scene('layers-pumpjack', [stage_shot([{'type': 'pumpjack', 'at': [0, 0, 0], 'scale': 0.8, 'rows': {'count': 3, 'dx': 0, 'dz': -7, 'yaw': 0}, 'progress': K((0.1, 0), (1.2, 1, 'out'))}],
                                                      bg='#c9c7c2', pos0=(9, 3, 9), pos1=(7, 2.6, 7), target=(0, 2, -6))])),
        ('pipes', 'Oleoductos', 'Tubos paralelos que se levantan desde franjas planas (franjas de bandera que se vuelven oleoductos).',
         {'count': P('number', 7, ''), 'spacing': P('number', 2.2, 'separación'), 'length': P('number', 200, 'largo hacia el fondo (−Z)'), 'radius': P('number', 0.7, ''),
          'progress': P('keys', 1, '0 franjas .. 1 tubos'), 'color': P('color', '#2a2a2a', 'tubo'), 'flatColor': P('color', '#8e1b24', 'franja')},
         lambda: scene('layers-pipes', [stage_shot([{'type': 'pipes', 'count': 5, 'spacing': 2.4, 'radius': 0.6, 'length': 80, 'at': [0, 0, 6], 'progress': K((0.3, 0), (1.4, 1, 'inOut'))}],
                                                   bg='#d3d1cc', pos0=(0, 3, 9), pos1=(0, 2.5, 6), target=(0, 1, -20))])),
        ('ordnance', 'Bomba, proyectil o fuselaje 3D', 'Pieza torneada con aletas (bomba, proyectil, fuselaje con alas) que puede girar sobre su eje.',
         {'kind': P('string', 'bomb', 'bomb | shell | fuselage'), 'length': P('number', 4, 'largo'), 'radius': P('number', 'length × 0.13', ''), 'spin': P('number', 0, 'grados por segundo'),
          'color': P('color', '#8a8a87', ''), 'fins': P('number', 'según kind', '')},
         lambda: scene('layers-ordnance', [stage_shot([{'type': 'ordnance', 'kind': k, 'length': 2.6, 'at': [(i - 1) * 2.4, 1.6, 0], 'tilt': 90 if k == 'fuselage' else 0, 'spin': 40}
                                                       for i, k in enumerate(('bomb', 'shell', 'fuselage'))], bg='#d3d1cc')])),
        ('flagplane', 'Bandera plana', 'Bandera sin tela (diseño del catálogo o propio) para suelos y telones; tilt −90 la tiende en el suelo.',
         {'flag': P('string', '', 'presets/flags.json'), 'design': P('object', '', '{bg, stripes, disc, emblem...} si no hay flag'), 'w': P('number', 40, ''), 'h': P('number', 'w / proporción', ''),
          'distress': P('number', 0, 'desgaste')},
         lambda: scene('layers-flagplane', [stage_shot([{'type': 'flagplane', 'flag': 'eeuu', 'w': 12, 'at': [0, 0, -2], 'tilt': -90, 'heading': 90, 'distress': 0.2}],
                                                       bg='#c9c7c2', pos0=(0, 4, 8), pos1=(0, 2.5, 6), target=(0, 0, -8))])),
        ('newspaper', 'Periódico', 'Portada compuesta: cabecera opcional, titular a lo ancho, dos subtítulos, columnas de texto y fotos.',
         {'headline': P('string', '', 'titular'), 'subheads': P('array', '[]', 'dos subtítulos'), 'photos': P('array', '[]', '[{image, x, y, w, h}] en fracciones de página'),
          'masthead': P('string', '', 'nombre del diario'), 'dateline': P('string', 'VOL. XVII', ''), 'w': P('number', 1400, 'ancho'), 'ratio': P('number', 1.3, 'alto / ancho')},
         lambda: scene('layers-newspaper', [screen_shot([{'type': 'newspaper', 'w': 1100, 'headline': 'PEARL HARBOR ATTACKED', 'subheads': ['Nation Girds Itself', 'Congress Meets Today'],
                                                          'photos': [{'image': 'arc-shaw', 'x': 0.05, 'y': 0.4, 'w': 0.42, 'h': 0.25}], 'at': [0, -200, 2],
                                                          'roll': K((0, 140), (0.6, -3, 'out')), 'scale': K((0, 0.4), (0.6, 0.85, 'out'))}], bg='#2b2a28')], ['arc-shaw'])),
        ('shards', 'Esquirlas con archivo', 'Polígonos de vidrio con una foto (o clip) dentro cada uno, que entran escalonados con filo claro.',
         {'shards': P('array', '', '[{points:[[x,y]...], image, t, from, zoom, pan, videoStart}] en px'), 'tint': P('color', '', 'tono'), 'gray': P('number', 1, ''),
          'edge': P('bool', True, 'filo claro'), 'dur': P('number', 0.45, 'entrada de cada esquirla')},
         lambda: scene('layers-shards', [screen_shot([{'type': 'shards', 'at': [0, 0, 2], 'shards': [
             {'points': [[-700, 400], [-100, 420], [-200, -60], [-760, -20]], 'image': 'arc-welder', 't': 0.2},
             {'points': [[-60, 420], [700, 380], [620, -40], [-160, -80]], 'image': 'arc-riveters-color', 't': 0.35},
             {'points': [[-600, -120], [500, -100], [420, -460], [-700, -440]], 'image': 'arc-tanks-line', 't': 0.5}]}], bg='#5c6b6a')],
             ['arc-welder', 'arc-riveters-color', 'arc-tanks-line'], look='teal')),
        ('shape-hatch', 'Rayado de taller', 'Líneas paralelas inclinadas (suelos de fábrica, fondos de estarcido).',
         {'kind': P('string', 'hatch', ''), 'angle': P('number', 35, 'grados'), 'gap': P('number', 26, 'px'), 'line': P('number', 9, 'px'), 'bg': P('color', '', 'fondo')},
         lambda: scene('layers-shape-hatch', [screen_shot([{'type': 'shape', 'kind': 'hatch', 'w': 2200, 'h': 1300, 'color': '#5d5c59', 'angle': 35, 'at': [0, 0, 1]}])])),
        ('shape-gate', 'Visor de proyector', 'Negro alrededor de una ventana de esquinas redondeadas (mirilla, visor de cámara).',
         {'kind': P('string', 'gate', ''), 'margin': P('number', 0.06, ''), 'radius': P('number', 0.22, ''), 'soft': P('number', 0.03, 'borde suave')},
         lambda: scene('layers-shape-gate', [screen_shot([{'type': 'image', 'image': 'arc-west-virginia', 'fit': 'cover', 'gray': 1},
                                                          {'type': 'shape', 'kind': 'gate', 'w': 1960, 'h': 1160, 'color': '#050505', 'margin': 0.055, 'radius': 0.2, 'soft': 0.01, 'at': [70, -10, 5]}])],
                                             ['arc-west-virginia'], look='archive')),
        ('shape-dial', 'Esfera de manómetro', 'Anillos y marcas finas detrás de contadores.',
         {'kind': P('string', 'dial', ''), 'ticks': P('number', 60, ''), 'line': P('number', 3, 'px')},
         lambda: scene('layers-shape-dial', [screen_shot([{'type': 'shape', 'kind': 'dial', 'w': 900, 'h': 900, 'color': INK, 'at': [0, 0, 1], 'roll': K((0, 0), (4, 20, 'linear'))}])])),
        ('shape-line', 'Gráfica de línea', 'Línea con puntos en los extremos que se dibuja de izquierda a derecha (reveal wipe).',
         {'kind': P('string', 'line', ''), 'points': P('array', '', '[[x 0..1, y 0..1]]'), 'line': P('number', 8, 'grosor'), 'dots': P('array', '[0, último]', 'índices con punto'),
          'reveal': P('string', 'wipe', ''), 'progress': P('keys', 1, '')},
         lambda: scene('layers-shape-line', [screen_shot([{'type': 'shape', 'kind': 'line', 'w': 1100, 'h': 300, 'color': CRIMSON, 'line': 10, 'pivot': 'left',
                                                           'points': [[0, 0.75], [0.3, 0.7], [0.5, 0.8], [0.75, 0.4], [1, 0.3]], 'at': [-550, 0, 1], 'reveal': 'wipe', 'progress': K((0.2, 0), (2, 1, 'out'))}])])),
        ('shape-blots', 'Manchas de tinta', 'Manchas altas en fila (siluetas de árbol) para cambios de fecha.',
         {'kind': P('string', 'blots', ''), 'count': P('number', 5, ''), 'seed': P('number', 5, 'forma')},
         lambda: scene('layers-shape-blots', [screen_shot([{'type': 'shape', 'kind': 'blots', 'w': 1800, 'h': 900, 'count': 4, 'color': '#5c5b58', 'at': [0, 0, 1], 'reveal': 'ink',
                                                            'progress': K((0.2, 0), (1.5, 1, 'out'))}])])),
        ('reveal-masks', 'Revelado a pincel, tinta y quemado', 'Cualquier imagen, rótulo, forma o emblema aparece con reveal brush | ink | burn guiado por progress.',
         {'reveal': P('string', '', 'brush | ink | burn'), 'progress': P('keys', 1, 'avance 0..1'), 'revealDir': P('array', '[1, 0]', 'dirección del pincel'),
          'revealSoft': P('number', '0.08 / 0.12', 'borde'), 'revealSeed': P('number', 0, 'variación'), 'revealEdge': P('color', '#1a0605', 'filo del quemado')},
         lambda: scene('layers-reveal-masks', [screen_shot([
             {'type': 'shape', 'kind': 'emblem', 'emblem': 'iron-cross', 'color': RED, 'w': 360, 'at': [-640, 60, 1], 'reveal': 'brush', 'revealDir': [1, -0.7], 'progress': K((0.2, 0), (1.6, 1, 'out'))},
             {'type': 'label', 'text': '1940', 'font': 'impact', 'size': 200, 'color': CRIMSON, 'at': [-90, 60, 1], 'reveal': 'ink', 'progress': K((0.4, 0), (1.8, 1))},
             {'type': 'label', 'text': 'MILITARY', 'font': 'stencil', 'size': 110, 'color': '#3a3936', 'at': [560, 60, 1], 'reveal': 'burn', 'progress': K((0.6, 0), (2.2, 1))}])])),
    ]


def _shift_story_layers(layers, start, shift_layer):
    return [shift_layer(layer, -start) for layer in layers]


def presets(prefix, P):
    """Escribe en presets/set-demos.json los escenarios de la muestra y devuelve sus fichas del Showcase."""
    sys.path.insert(0, str(ENGINE / 'kit'))
    from recipes import KEYED, shift_keys, shift_layer
    story = json.loads(STORY.read_text())
    art = json.loads((ENGINE.parent / 'assets/art/_art.json').read_text())
    path = ENGINE / 'presets/set-demos.json'
    doc = json.loads(path.read_text())
    entries = []
    world_of = {'stage_sequence': 'stage', 'globe_sequence': 'globe', 'footage': 'footage', 'screen': 'screen'}
    for sc in story['scenes']:
        if sc['id'] not in SETS:
            continue
        name, label, summary, guide = SETS[sc['id']]
        start = sc['t0']; data = deepcopy(sc['data'])
        for key in data.get('camera', []) if isinstance(data.get('camera'), list) else []:
            key['t'] = round(key['t'] - start, 4)
        if sc['recipe'] == 'screen':
            data['layers'] = _shift_story_layers(data['layers'], start, shift_layer)
        for clip in data.get('clips', []):
            clip['t0'] = round(clip['t0'] - start, 4)
            if 'layers' in clip:
                clip['layers'] = _shift_story_layers(clip['layers'], start, shift_layer)
        for beat in data.get('beats', []):
            for key in ('t', 'until'):
                if isinstance(beat.get(key), (int, float)):
                    beat[key] = round(beat[key] - start, 4)
            for item in beat.get('items', []):
                if isinstance(item, dict):
                    for key in ('t', 'until'):
                        if isinstance(item.get(key), (int, float)):
                            item[key] = round(item[key] - start, 4)
                    if beat.get('beat') == 'sprites':
                        for field in KEYED:
                            if field in item:
                                item[field] = shift_keys(item[field], -start)
        ids = sorted(set(re.findall(r'"((?:arc|cut|bg|dio)-[a-z0-9-]+)"', json.dumps(data))))
        assets = {i: {'file': f"{prefix}/assets/art/{art[i]['file']}", 'size': art[i].get('size')} for i in ids if i in art}
        entry = {'duration': round(sc['t1'] - start, 4), 'world': world_of[sc['recipe']], 'data': data, 'assets': assets}
        if entry['world'] == 'screen':
            entry['source_recipe'] = 'screen'
        for key in ('portrait', 'in'):
            if key in sc:
                entry[key] = deepcopy(sc[key])
        if entry['world'] == 'globe':
            title = next((b['at'][:2] for b in data.get('beats', []) if b.get('beat') == 'title'), None)
            last = data['camera'][-1]
            entry['target'] = list(title or [last['lon'], last['lat']])
        doc['sets'][name] = entry
        entries.append({'id': f'sets.{name}', 'name': f'sets.{name}', 'label': label, 'kind': 'set', 'family': 'sets-pacific', 'section': 'components',
                        'summary': summary + f' Se usa en story.json con recipe sets.{name} y data con los mismos campos.',
                        'tags': ['plano', 'japan-1941'], 'params': {'data': P('object', '', guide), 'replace': P('object', '', '{texto actual: texto nuevo} para cambiar rótulos'),
                                                                    'images': P('object', '', '{id actual: id nuevo} para cambiar imágenes')},
                        'example': {'scene': SCENE_REL, 'shots': [sc['id']]}})
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    return entries


def catalog_override(entry_id, set_presets):
    """En el catálogo público, cada escenario nuevo trae un story.json de ejemplo listo para copiar."""
    if not entry_id.startswith('sets.'):
        return {}
    name = entry_id[5:]
    if name not in {v[0] for v in SETS.values()} or name not in set_presets:
        return {}
    preset = set_presets[name]
    shot = {'id': name, 'recipe': f'sets.{name}', 't0': 0, 't1': preset['duration'], 'data': {}}
    return {'example': {'id': f'{name}-ejemplo', 'title': entry_id, 'duration': preset['duration'], 'finish': {'look': 'pacific'}, 'scenes': [shot]},
            'data': {'uso': 'Copia scenes[0] en story.json y ajusta t0 y t1. data vacío reproduce el plano; pasa replace para cambiar textos, images para cambiar fotos, '
                            'o cualquier clave de data del escenario (camera, beats, layers, clips...) para sustituirla.',
                     'escena': shot, 'datos_del_escenario': deepcopy(preset['data'])}}

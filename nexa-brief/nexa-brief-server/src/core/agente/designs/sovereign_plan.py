"""Sovereign · plan por recetas → escena nativa, con mínimos de calidad.

La IA no escribe el JSON de la escena. Entrega un plan: por plano, una receta del catálogo (planos de los tres
videos terminados de la plantilla), sus tiempos en los golpes de la música, las imágenes propias que llenan cada
hueco, los textos y la transición de entrada. El servidor arma la escena con las cámaras, capas, acabados y
transiciones de la receta, la ajusta a la duración pedida (velocidad por plano) y exige un mínimo de variedad.
"""
from __future__ import annotations

import copy
import json
import math
import re
from functools import lru_cache
from pathlib import Path

SCHEMA_ID = 'sovereign-plan-v1'
RECIPES_DIR = ('node_visual', 'sovereign-reel', '_engine', 'recipes')
SPEED_RANGE = (0.4, 2.5)
MIN_SHOT_SECONDS = 0.35
POWER_TYPES = frozenset({'squadron', 'bombs', 'flames', 'extrude', 'lens', 'mapboard', 'crumble', 'water', 'flag',
                         'searchlight', 'smoke', 'sunburst', 'rays', 'star', 'portal', 'pillar'})
TEXT_TYPES = frozenset({'text', 'text-title', 'extrude'})
FORBIDDEN_OVERRIDES = frozenset({'type', 'asset', 'shot', 'texture', 'poster', 'image', 'video'})
CLOTH_KEYS = frozenset({'field', 'stripes', 'stripesDir', 'canton', 'emblems', 'ratio', 'image'})
_CJK = re.compile(r'[぀-ヿ㐀-鿿豈-﫿]')
_ID = re.compile(r'^p\d{2,3}$')
_MEDIA_ID = re.compile(r'^[a-z0-9][a-z0-9-]{2,39}$')


class PlanError(ValueError):
    def __init__(self, field: str, issue: str):
        super().__init__(f'{field}: {issue}')
        self.field, self.issue = field, issue


def recipes_root(templates: Path) -> Path:
    path = templates
    for part in RECIPES_DIR:
        path = path / part
    return path


@lru_cache(maxsize=4)
def _load(path: str, mtime: float) -> dict:
    return json.loads(Path(path).read_text(encoding='utf-8'))


def catalog(templates: Path) -> dict:
    path = recipes_root(templates) / 'recipes.json'
    return _load(str(path), path.stat().st_mtime)


def quality_floor(duration: float) -> dict:
    """Mínimos para una duración dada. Los tres videos de la plantilla los superan con margen."""
    d = max(float(duration), 30.0)
    return {
        'planos': math.ceil(d / 3.0),
        'recetas_distintas': math.ceil(d / 4.5),
        'imagenes_distintas': math.ceil(d / 3.6),
        'recortes': max(5, math.ceil(d / 10)),
        'tipos_de_capa': 9,
        'capas_de_poderio': 5,
        'tipos_de_transicion': 4,
        'planos_con_texto': 2,
    }


def recipe_index(templates: Path) -> list[dict]:
    """Resumen público del catálogo: lo que la IA necesita para elegir y llenar cada receta."""
    out = []
    for recipe in catalog(templates)['recipes']:
        out.append({
            'receta': recipe['id'], 'titulo': recipe['label'], 'duracion_s': recipe['duration'],
            'hoja': recipe['sheet'], 'capas': recipe['components'],
            'imagenes': [{'hueco': i['slot'], 'clase': i['kind'], 'muestra': _subject(recipe, i)} for i in recipe['images']],
            'textos': [{'hueco': t['slot'], 'original': t['original'], 'max_caracteres': max_chars(t)} for t in recipe['texts']],
            'banderas': [f['slot'] for f in recipe['flags']],
            'planos_referidos': [r['slot'] for r in recipe['shot_refs']],
        })
    return out


def max_chars(spec: dict) -> int:
    """Largo máximo de un texto: los originales en chino ocupan menos letras que el mismo lema en español."""
    original = spec.get('original', '')
    factor = 3.5 if _CJK.search(original) else 1.6
    return max(24, math.ceil(len(original) * factor))


def _subject(recipe: dict, image: dict) -> str:
    if image.get('subject'):
        return image['subject']
    if 'leader' in image['slot']:
        return 'Retrato fotográfico de archivo de dominio público del líder del país (nunca generado por IA).'
    return f"{ {'fondo': 'Fondo', 'capa': 'Capa recortable', 'objeto': 'Objeto recortable'}[image['kind']] } del plano «{recipe['label']}» ({image['slot']})."


def plan_example(templates: Path) -> dict:
    """El video «oriente» escrito como plan: muestra la forma completa con sus 25 planos."""
    recipes = [r for r in catalog(templates)['recipes'] if r['source'] == 'oriente']
    shots, t = [], 0.0
    for n, recipe in enumerate(recipes, 1):
        end = round(t + recipe['duration'], 2)
        shot = {'id': f'p{n:02d}', 'receta': recipe['id'], 'inicio': round(t, 2), 'fin': end,
                'imagenes': {i['slot']: f"<id de tu imagen para {i['slot']}>" for i in recipe['images']},
                'transicion': 'crossfade' if n == 1 else ['glitch', 'whip', 'zoomflash', 'cut', 'crossfade', 'ink'][n % 6]}
        if recipe['texts']:
            shot['textos'] = {x['slot']: '<texto en el idioma del video>' for x in recipe['texts']}
        if recipe['shot_refs']:
            shot['planos'] = {r['slot']: f'p{n + 1:02d}' for r in recipe['shot_refs']}
        shots.append(shot)
        t = end
    return {'plan_schema': SCHEMA_ID, 'duracion': round(t, 2), 'acabado': 'cortometraje', 'paleta': 'soviet',
            'bandera': {'field': '@red', 'ratio': 1.5},
            'musica': {'asset_id': '<asset_id de la biblioteca>', 'desde': 0, 'volumen': 1},
            'planos': shots}


# ── armado ──────────────────────────────────────────────────────────────────

def _num(value, field: str, lo: float | None = None, hi: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise PlanError(field, 'must be a number')
    if (lo is not None and value < lo) or (hi is not None and value > hi):
        raise PlanError(field, f'must be between {lo} and {hi}')
    return float(value)


def _text(value, field: str, max_chars: int) -> str:
    if not isinstance(value, str) or len(value) > max_chars or re.search(r'[<>\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', value):
        raise PlanError(field, f'text of at most {max_chars} characters without markup')
    return value


def _cloth(spec, field: str, media: dict[str, bool]) -> dict:
    if not isinstance(spec, dict) or not spec or set(spec) - CLOTH_KEYS:
        raise PlanError(field, 'flag needs field, stripes, stripesDir, canton, emblems, ratio or image')
    cloth = copy.deepcopy(spec)
    if 'image' in cloth:
        if cloth['image'] not in media:
            raise PlanError(f'{field}.image', 'must be one of your submitted images')
    return cloth


def _replace(node, mapping: dict[str, str], key_names: set[str]):
    if isinstance(node, dict):
        for key, value in list(node.items()):
            if key in key_names and isinstance(value, str) and value in mapping:
                node[key] = mapping[value]
            else:
                _replace(value, mapping, key_names)
    elif isinstance(node, list):
        for item in node:
            _replace(item, mapping, key_names)


def build(templates: Path, plan: dict, media: dict[str, bool]) -> tuple[dict, dict]:
    """Devuelve (escena nativa sin rutas, resumen). `media`: id propio → tiene transparencia."""
    data = catalog(templates)
    recipes = {r['id']: r for r in data['recipes']}
    transitions = data['transitions']
    looks = json.loads((templates / 'node_visual/sovereign-reel/_engine/presets/looks.json').read_text(encoding='utf-8'))
    palettes = json.loads((templates / 'node_visual/sovereign-reel/_engine/presets/palettes.json').read_text(encoding='utf-8'))
    if not isinstance(plan, dict) or plan.get('plan_schema') != SCHEMA_ID:
        raise PlanError('plan_schema', f'must be {SCHEMA_ID}')
    allowed = {'plan_schema', 'titulo', 'duracion', 'acabado', 'paleta', 'colores', 'bandera', 'musica', 'planos', 'final'}
    extra = set(plan) - allowed
    if extra:
        raise PlanError(sorted(extra)[0], 'unknown field')
    duration = _num(plan.get('duracion'), 'duracion', 40, 130)
    look = plan.get('acabado', 'cortometraje')
    if look not in {k for k in looks if not k.startswith('_')}:
        raise PlanError('acabado', 'unknown look; see the stage instructions')
    palette = plan.get('paleta', 'soviet')
    if palette not in {k for k in palettes if not k.startswith('_')}:
        raise PlanError('paleta', 'unknown palette; see the stage instructions')
    overrides = plan.get('colores', {})
    if not isinstance(overrides, dict) or any(k not in palettes[palette] or not isinstance(v, str)
                                              or not re.fullmatch(r'#[0-9a-fA-F]{6}', v) for k, v in overrides.items()):
        raise PlanError('colores', 'palette tokens (red, gold, paper...) with #rrggbb values')
    default_flag = _cloth(plan['bandera'], 'bandera', media) if 'bandera' in plan else None
    rows = plan.get('planos')
    if not isinstance(rows, list) or not rows or len(rows) > 120:
        raise PlanError('planos', 'list of 1 to 120 shots')
    ids = [r.get('id') if isinstance(r, dict) else None for r in rows]
    for i, ident in enumerate(ids):
        if not isinstance(ident, str) or not _ID.fullmatch(ident):
            raise PlanError(f'planos[{i}].id', 'use p01, p02...')
    if len(set(ids)) != len(ids):
        raise PlanError('planos', 'duplicate shot ids')

    # Tiempos contiguos: cada plano empieza donde termina el anterior.
    bounds = []
    cursor = 0.0
    for i, row in enumerate(rows):
        start = _num(row.get('inicio'), f'planos[{i}].inicio', 0, duration)
        end = _num(row.get('fin'), f'planos[{i}].fin', 0, duration + 0.05)
        if abs(start - cursor) > 0.02:
            raise PlanError(f'planos[{i}].inicio', f'must equal the previous end ({cursor:.2f})')
        if end - start < MIN_SHOT_SECONDS:
            raise PlanError(f'planos[{i}].fin', f'a shot lasts at least {MIN_SHOT_SECONDS} s')
        bounds.append((start, min(end, duration)))
        cursor = end
    if abs(cursor - duration) > 0.05:
        raise PlanError('planos', f'the last shot must end at duracion ({duration:.2f}); it ends at {cursor:.2f}')

    # Transiciones de entrada (la del primer plano entra desde negro).
    kinds = []
    for i, row in enumerate(rows):
        kind = row.get('transicion', 'crossfade' if i == 0 else 'cut')
        if i == 0 and kind not in {'crossfade', 'fade', 'none'}:
            raise PlanError('planos[0].transicion', 'the first shot enters with crossfade, fade or none')
        if i > 0 and kind not in transitions:
            raise PlanError(f'planos[{i}].transicion', 'unknown transition: ' + ', '.join(sorted(transitions)))
        kinds.append(kind)
    tr_dur = [0.0] + [transitions[k]['duration'] for k in kinds[1:]]

    scene_assets: dict[str, str] = {}
    textures: dict[str, dict] = {}
    shots, used_recipes, text_shots = [], [], 0
    for i, row in enumerate(rows):
        field = f'planos[{i}]'
        extra = set(row) - {'id', 'receta', 'inicio', 'fin', 'imagenes', 'textos', 'banderas', 'planos', 'transicion',
                            'camara', 'vertical', 'capas', 'titular'}
        if extra:
            raise PlanError(f'{field}.{sorted(extra)[0]}', 'unknown field')
        recipe = recipes.get(row.get('receta'))
        if recipe is None:
            raise PlanError(f'{field}.receta', 'unknown recipe; see the recipe sheets')
        used_recipes.append(recipe['id'])
        start, end = bounds[i]
        t0 = max(0.0, start - tr_dur[i] / 2)
        t1 = min(duration, end + (tr_dur[i + 1] / 2 if i + 1 < len(rows) else 0.0))
        speed = recipe['duration'] / (t1 - t0)
        if not SPEED_RANGE[0] <= speed <= SPEED_RANGE[1]:
            lo, hi = recipe['duration'] / SPEED_RANGE[1], recipe['duration'] / SPEED_RANGE[0]
            raise PlanError(f'{field}.fin', f"recipe {recipe['id']} lasts {recipe['duration']} s; use a shot between {lo:.2f} and {hi:.2f} s")
        shot = copy.deepcopy(recipe['shot'])
        shot.update(id=row['id'], label=f"{recipe['id']} {recipe['label']}"[:120], t0=round(t0, 4), t1=round(t1, 4))
        if abs(speed - 1) > 0.005:
            shot['speed'] = round(speed, 4)

        # Imágenes: cada hueco con una imagen propia de la clase correcta.
        given = row.get('imagenes', {})
        if not isinstance(given, dict):
            raise PlanError(f'{field}.imagenes', 'object slot → image id')
        mapping = {}
        for slot in recipe['images']:
            mid = given.get(slot['slot'])
            if not isinstance(mid, str) or not _MEDIA_ID.fullmatch(mid) or mid not in media:
                raise PlanError(f"{field}.imagenes.{slot['slot']}", f"needs one of your submitted images ({slot['kind']})")
            if slot['kind'] in {'capa', 'objeto'} and not media[mid]:
                raise PlanError(f"{field}.imagenes.{slot['slot']}", f'{mid} has no transparency; this slot needs a cutout on flat green #00FF00')
            if slot['kind'] == 'fondo' and media[mid]:
                raise PlanError(f"{field}.imagenes.{slot['slot']}", f'{mid} is a cutout; this slot needs a full background')
            mapping[slot['slot']] = mid
            scene_assets[mid] = mid
        unknown = set(given) - set(mapping)
        if unknown:
            raise PlanError(f'{field}.imagenes.{sorted(unknown)[0]}', 'this recipe has no such slot')
        _replace(shot['layers'], mapping, {'asset'})

        # Texturas de la receta (cartel con imágenes y titular): copia con nombre propio.
        tex_names = {}
        for name, spec in recipe.get('textures', {}).items():
            new = f"{row['id']}-{name}"
            spec = copy.deepcopy(spec)
            for layer in spec.get('layers', []):
                if layer.get('image') in mapping:
                    layer['image'] = mapping[layer['image']]
            textures[new] = spec
            tex_names[name] = new
        _replace(shot['layers'], tex_names, {'texture', 'poster'})

        # Textos: los de la receta se reemplazan; "" apaga la capa.
        given_texts = row.get('textos', {})
        if not isinstance(given_texts, dict):
            raise PlanError(f'{field}.textos', 'object slot → text')
        slots = {t['slot']: t for t in recipe['texts']}
        missing = [s for s in slots if s not in given_texts]
        if missing:
            raise PlanError(f'{field}.textos.{missing[0]}', 'write the text for every text slot ("" hides it)')
        for slot, value in given_texts.items():
            spec = slots.get(slot)
            if spec is None:
                raise PlanError(f'{field}.textos.{slot}', 'this recipe has no such text slot')
            value = _text(value, f'{field}.textos.{slot}', max_chars(spec))
            if 'texture' in spec:
                textures[tex_names[spec['texture']]]['headline']['text'] = value
                continue
            layer = shot['layers'][spec['layer']]
            if value:
                layer['text'] = value
                if layer['type'] == 'extrude':
                    layer['font'] = 'SovereignCJK' if _CJK.search(value) else 'SovereignDisplay'
            else:
                layer['enabled'] = False

        # Banderas: la del país (o una por hueco).
        given_flags = row.get('banderas', {})
        if not isinstance(given_flags, dict):
            raise PlanError(f'{field}.banderas', 'object slot → flag')
        for spec in recipe['flags']:
            cloth = given_flags.get(spec['slot'])
            cloth = _cloth(cloth, f"{field}.banderas.{spec['slot']}", media) if cloth is not None else default_flag
            if cloth is None:
                raise PlanError(f"{field}.banderas.{spec['slot']}", 'give the country flag in bandera or per shot')
            shot['layers'][spec['layer']]['cloth'] = cloth
            if 'image' in cloth:
                scene_assets[cloth['image']] = cloth['image']

        # Planos que se ven dentro de un portal o una lente.
        refs = row.get('planos', {})
        if not isinstance(refs, dict):
            raise PlanError(f'{field}.planos', 'object slot → shot id')
        ref_map = {}
        for ref in recipe['shot_refs']:
            target = refs.get(ref['slot'])
            if target not in ids or target == row['id']:
                raise PlanError(f"{field}.planos.{ref['slot']}", 'id of another shot of this plan shown inside the portal or lens')
            ref_map[ref['slot']] = target
        _replace(shot['layers'], ref_map, {'shot'})

        # Ajustes finos después de mirar la hoja de revisión.
        if 'camara' in row:
            if not isinstance(row['camara'], dict):
                raise PlanError(f'{field}.camara', 'camera object (keys, shake, drift, interpolation)')
            shot['camera'] = copy.deepcopy(row['camara'])
        if 'vertical' in row:
            vert = row['vertical']
            if not isinstance(vert, dict) or set(vert) - {'x', 'y', 'zoom'}:
                raise PlanError(f'{field}.vertical', 'object with x, y and zoom for the 9:16 framing')
            shot['portrait'] = {k: _num(v, f'{field}.vertical.{k}', -10, 10) for k, v in vert.items()}
        for key, patch in (row.get('capas') or {}).items():
            if not re.fullmatch(r'\d{1,2}', str(key)) or int(key) >= len(shot['layers']) or not isinstance(patch, dict):
                raise PlanError(f'{field}.capas.{key}', 'layer index of the recipe → parameters to change')
            bad = set(patch) & FORBIDDEN_OVERRIDES
            if bad:
                raise PlanError(f'{field}.capas.{key}.{sorted(bad)[0]}', 'use imagenes, planos or banderas for references')
            shot['layers'][int(key)].update(copy.deepcopy(patch))
        if 'titular' in row:
            shot['layers'].append(_headline(row['titular'], f'{field}.titular'))
        if any(l['type'] in TEXT_TYPES and l.get('enabled', True) is not False and l.get('text') for l in shot['layers']):
            text_shots += 1
        shots.append(shot)

    # Transiciones nativas centradas en cada corte.
    native_transitions = []
    first = kinds[0]
    if first != 'none':
        d = transitions['crossfade']['duration'] if first == 'crossfade' else transitions['fade']['duration']
        native_transitions.append({'type': first, 't0': 0.0, 't1': round(min(d, bounds[0][1] - 0.05), 4),
                                   'from': None, 'to': rows[0]['id'], 'color': '#000000'})
    for i in range(1, len(rows)):
        kind, d, b = kinds[i], tr_dur[i], bounds[i][0]
        tr = copy.deepcopy(transitions[kind]['template'])
        tr.update(type=kind, t0=round(b - d / 2, 4), t1=round(b + d / 2, 4), **{'from': rows[i - 1]['id'], 'to': rows[i]['id']})
        for layer in tr.get('layers', []):
            if layer.get('type') == 'flag':
                if default_flag is None:
                    raise PlanError(f'planos[{i}].transicion', 'the cover transition needs the country flag in bandera')
                layer['cloth'] = copy.deepcopy(default_flag)
                if 'image' in default_flag:
                    scene_assets[default_flag['image']] = default_flag['image']
        native_transitions.append(tr)
    if plan.get('final') == 'fade':
        native_transitions.append({'type': 'crossfade', 't0': round(duration - 0.6, 4), 't1': round(duration, 4),
                                   'from': rows[-1]['id'], 'to': None, 'color': '#000000'})

    scene = {'engine': 'sovereign', 'version': 1, 'id': 'sovereign-plan',
             'title': _text(plan.get('titulo', 'Sovereign'), 'titulo', 120), 'duration': round(duration, 4), 'fps': 30,
             'palette': palette, 'finish': {'look': look}, 'assets': scene_assets, 'shots': shots,
             'transitions': native_transitions}
    if overrides:
        scene['paletteOverrides'] = overrides
    if textures:
        scene['textures'] = textures
    summary = {'recetas': used_recipes, 'planos_con_texto': text_shots, 'transiciones': kinds[1:]}
    return scene, summary


def _headline(spec, field: str) -> dict:
    if not isinstance(spec, dict) or set(spec) - {'texto', 'estilo', 'y', 'alto', 'color'}:
        raise PlanError(field, 'object with texto, estilo (relieve or plano), y, alto and color')
    text = _text(spec.get('texto'), f'{field}.texto', 60)
    if not text.strip():
        raise PlanError(f'{field}.texto', 'required')
    y = _num(spec.get('y', -2.6), f'{field}.y', -4.2, 4.2)
    h = _num(spec.get('alto', 1.4), f'{field}.alto', 0.4, 2.6)
    color = spec.get('color', '#efe3c8')
    if not isinstance(color, str) or not re.fullmatch(r'(#[0-9a-fA-F]{6}|@[a-zA-Z]+)', color):
        raise PlanError(f'{field}.color', '#rrggbb or a palette token such as @red')
    if spec.get('estilo', 'relieve') == 'plano':
        return {'type': 'text', 'text': text, 'fixed': True, 'x': 0, 'y': y, 'h': h * 0.7, 'color': color,
                'stroke': '@ink', 'strokeWidth': 0.045, 'shadow': '#000000bb', 'letterSpacing': 0.06,
                'fadeIn': 0.25, 'portrait': {'h': h * 0.45}}
    return {'type': 'extrude', 'text': text, 'x': 0, 'y': y, 'h': h,
            'font': 'SovereignCJK' if _CJK.search(text) else 'SovereignDisplay', 'weight': '900', 'color': color,
            'colorTop': '#fff6e2', 'side': '#6b1712', 'sideDark': '#2a0805', 'depth': 0.2, 'dir': [0.35, 0.9],
            'wear': 0.3, 'seed': 7, 'anim': [{'t': 0, 's': 1.25, 'o': 0}, {'t': 0.35, 's': 1.0, 'o': 1, 'ease': 'outCubic'}],
            'portrait': {'h': h * 0.55}}


# ── mínimos de calidad ───────────────────────────────────────────────────────

def quality_issues(scene: dict, media: dict[str, bool], recipes_used: list[str] | None, text_shots: int | None) -> list[dict]:
    floor = quality_floor(scene['duration'])
    shots = scene['shots']
    issues = []

    def need(field, have, want, what):
        if have < want:
            issues.append({'campo': field, 'problema': f'{what}: {have}, minimum {want} for {scene["duration"]:.0f} s'})

    need('planos', len(shots), floor['planos'], 'shots')
    if recipes_used is not None:
        need('planos.receta', len(set(recipes_used)), floor['recetas_distintas'], 'different recipes')
    images = {mid for mid in scene.get('assets', {}).values()}
    need('imagenes', len(images), floor['imagenes_distintas'], 'different images of your own')
    need('imagenes', sum(1 for mid in images if media.get(mid)), floor['recortes'], 'cutouts with transparency')
    types = {l['type'] for s in shots for l in s['layers'] if l.get('enabled', True) is not False}
    need('planos.capas', len(types), floor['tipos_de_capa'], 'different layer types')
    need('planos.capas', len(types & POWER_TYPES), floor['capas_de_poderio'],
         'power layers (squadron, bombs, flames, extrude, lens, mapboard, crumble, water, flag, searchlight, smoke, sunburst, rays, star)')
    kinds = [t['type'] for t in scene.get('transitions', []) if t.get('from') and t.get('to')]
    need('planos.transicion', len(set(kinds)), floor['tipos_de_transicion'], 'different transition types')
    for i in range(2, len(kinds)):
        if kinds[i] == kinds[i - 1] == kinds[i - 2]:
            issues.append({'campo': f'planos[{i + 1}].transicion', 'problema': 'three equal transitions in a row; vary them'})
            break
    if text_shots is None:
        text_shots = sum(1 for s in shots if any(l['type'] in TEXT_TYPES and l.get('text') and l.get('enabled', True) is not False for l in s['layers']))
    need('planos.textos', text_shots, floor['planos_con_texto'], 'shots with on-screen text (slogan and closing)')
    return issues

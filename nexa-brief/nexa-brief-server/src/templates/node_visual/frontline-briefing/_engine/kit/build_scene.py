#!/usr/bin/env python3
"""Frontline · armador de escenas: story.json (datos del video) → scene.json (lo que lee el motor).

Uso:
    python3 build_scene.py <story.json> [-o scene.json] [--check]

story.json:
    {
      "id", "title", "duration", "audio": {"src", "offset"},
      "art": "art/",                      carpeta de imágenes (junto al story) con _art.json opcional
      "sides": {"own": {...}, "enemy": {...}},   emblemas, colores y banderas de cada bando
      "finish": {"look": "archive"},
      "film": {"grain", "scratches", "dust", "flicker"},  mínimos opcionales para todo el video
      "captions": {"style": {...}, "items": [{"t0", "t1", "text"}]},
      "scenes": [{"id", "recipe", "t0", "t1", "in": {...}, "portrait": {"width", "fovScale"}, "data": {...}}]
    }
Los tiempos son absolutos (segundos de la canción). Cada receta vive en recipes.py.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recipes import RECIPES, reusable_set
SET_NAMES = set(json.loads((Path(__file__).resolve().parent.parent / "presets/set-demos.json").read_text()).get("sets", {}))  # noqa: E402

DEFAULT_SIDES = {
    'own': {'name': 'OWN', 'emblem': 'hammer-sickle', 'roundelFill': '#1b1b1b', 'emblemColor': '#ece8e0', 'territory': '#8f171a',
            'flag': {'bg': '#b0141a', 'emblem': 'star-hammer-sickle', 'emblemPos': [0.22, 0.3], 'emblemSize': 0.36, 'emblemColor': '#e2b84a'}},
    'enemy': {'name': 'ENEMY', 'emblem': 'balkenkreuz', 'roundelFill': '#ece9e2', 'emblemColor': '#111111', 'territory': '#8f171a',
              'flag': {'bg': '#b0141a', 'disc': '#ece9e2', 'discSize': 0.3, 'emblem': 'iron-cross', 'emblemSize': 0.42, 'emblemColor': '#111111'}},
}


def clean(v):
    """Quita None de dicts/listas (el motor trata la ausencia como valor por defecto)."""
    if isinstance(v, dict): return {k: clean(x) for k, x in v.items() if x is not None}
    if isinstance(v, list): return [clean(x) for x in v]
    if isinstance(v, float): return round(v, 4)
    return v


def art_index(story_dir, art_dir):
    folder = story_dir / art_dir
    idx = {}
    meta = folder / '_art.json'
    if meta.exists():
        for k, v in json.loads(meta.read_text()).items(): idx[k] = {'file': f"{art_dir.rstrip('/')}/{v['file']}", 'size': v.get('size')}
    elif folder.exists():
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() in ('.webp', '.png', '.jpg', '.jpeg', '.mp4', '.webm'): idx[f.stem] = {'file': f"{art_dir.rstrip('/')}/{f.name}", 'size': None}
    return idx


def street_map_problem(data, story_dir):
    if 'streetMap' not in data:
        return None
    m = data['streetMap']
    if not isinstance(m, dict):
        return 'streetMap debe contener src, era y attribution'
    src = m.get('src')
    path = src.removeprefix('engine:') if isinstance(src, str) else ''
    if not re.fullmatch(r'[\w.-]+(?:/[\w.-]+)*\.(?:png|webp|jpe?g|svg)', path) or any(
            part in {'.', '..'} for part in path.split('/')):
        return 'streetMap.src debe ser una ruta local relativa de imagen (o engine:)'
    root = Path(__file__).resolve().parent.parent if src.startswith('engine:') else Path(story_dir).resolve()
    resource = (root / path).resolve()
    if not resource.is_relative_to(root) or not resource.is_file():
        return f'mapa de calles sin archivo: {src}'
    era = m.get('era')
    if era not in ('current', 'historical'):
        return "streetMap.era debe ser 'current' o 'historical'"
    year = m.get('year')
    if (era == 'historical' and type(year) is not int) or (era == 'current' and year is not None):
        return 'streetMap.year es un entero obligatorio solo para cartografía histórica'
    credit = m.get('attribution')
    if not isinstance(credit, str) or not credit.strip() or len(credit) > 80 or '\n' in credit:
        return 'streetMap.attribution debe tener entre 1 y 80 caracteres en una sola línea'
    if m.get('creditPlacement', 'credits') not in ('credits', 'map'):
        return "streetMap.creditPlacement debe ser 'credits' o 'map'"
    darkness = data.get('darkness', 0.65)
    if type(darkness) not in (float, int) or not 0 <= darkness <= 1:
        return 'darkness debe estar entre 0 y 1'
    approach = data.get('approach', {})
    if not isinstance(approach, dict) or set(approach) - {'start', 'target'}:
        return 'approach admite start y target, en píxeles del plano'
    for point in approach.values():
        if not isinstance(point, list) or len(point) != 2 or any(
            type(coord) not in (float, int) or not -limit <= coord <= limit
            for coord, limit in zip(point, (1050, 700))
        ):
            return 'approach.start y approach.target deben ser [x, y] dentro del recorte'
    return None


def build(story, story_dir):
    art = art_index(story_dir, story.get('art', 'art/'))
    sides = {k: {**DEFAULT_SIDES.get(k, {}), **v} for k, v in {**DEFAULT_SIDES, **story.get('sides', {})}.items()}

    bundled_art = {}

    def aspect(name):
        image = art.get(name) or bundled_art.get(name)
        if image is None:
            image = next((item for item in bundled_art.values() if item.get('file') == name), {})
        s = image.get('size')
        return s[0] / s[1] if s else 16 / 9

    ctx = {'sides': sides, 'aspect': aspect, 'story': story, 'bundled_art': bundled_art}
    shots, problems = [], []
    scenes = story['scenes']
    for i, sc in enumerate(scenes):
        if i and abs(scenes[i - 1]['t1'] - sc['t0']) > 1e-6: problems.append(f"hueco/solape entre {scenes[i - 1]['id']} ({scenes[i - 1]['t1']}) y {sc['id']} ({sc['t0']})")
        fn = RECIPES.get(sc['recipe'])
        if fn is None and sc['recipe'].startswith('sets.') and sc['recipe'][5:] in SET_NAMES:
            fn = reusable_set  # todo escenario registrado en presets/set-demos.json se puede usar sin tocar RECIPES
        if not fn: problems.append(f"receta desconocida: {sc['recipe']} ({sc['id']})"); continue
        if sc['recipe'] == 'city_plan':
            issue = street_map_problem(sc.get('data', {}), story_dir)
            if issue:
                problems.append(f"{sc['id']}: {issue}")
                continue
        out = fn({**sc, 'data': sc.get('data', {})}, ctx)
        for j, sh in enumerate(out):
            sh.setdefault('t0', sc['t0']); sh.setdefault('t1', sc['t1'])
            sh['id'] = sc['id'] if len(out) == 1 else f"{sc['id']}-{j + 1}"
            sh.setdefault('label', sc.get('label', sc['id']))
            if j == 0 and sc.get('in'): sh['in'] = sc['in']
            pv = sc.get('portrait')  # ajuste vertical por escena: {width (plano 2D), fovScale o fov (planos 3D)}
            if pv:
                cam = sh.setdefault('camera', {})
                for src, dst in (('width', 'portraitWidth'), ('fovScale', 'portraitFovScale'), ('fov', 'portraitFov')):
                    if src in pv: cam.setdefault(dst, pv[src])
            shots.append(sh)
    flags = json.loads((Path(__file__).resolve().parent.parent / 'presets/flags.json').read_text())
    for shot in shots:
        for layer in shot.get('layers', []):
            if layer.get('type') != 'flag' or 'flag' not in layer:
                continue
            flag_id = layer['flag']
            if not isinstance(flag_id, str) or flag_id not in flags:
                problems.append(f"bandera de catálogo desconocida: {flag_id!r} en {shot['id']}")
    # recursos: solo los que se usan (más los alias que piden los emblemas)
    text = json.dumps(shots)
    available_art = {**bundled_art, **art}
    used = {k: v['file'] for k, v in available_art.items() if f'"{k}"' in text}
    for alias, src in story.get('aliases', {'badge': 'cut-badge', 'eagle': 'cut-eagle'}).items():
        if src in available_art: used[alias] = available_art[src]['file']
    missing = sorted({w for w in re.findall(r'"((?:arc|cut|dio|bg|vid)-[a-z0-9-]+)"', text) if w not in available_art})
    problems += [f'imagen sin archivo: {m}' for m in missing]
    scene = {
        'engine': 'frontline', 'version': 1, 'id': story['id'], 'title': story.get('title'), 'duration': story.get('duration', scenes[-1]['t1']),
        'audio': story.get('audio'), 'assets': used, 'finish': story.get('finish', {'look': 'archive'}), 'globe': story.get('globe'),
        'captions': story.get('captions'), 'shots': shots, 'film': story.get('film'),
    }
    return clean(scene), problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('story'); ap.add_argument('-o', '--out'); ap.add_argument('--check', action='store_true', help='solo valida')
    a = ap.parse_args()
    sp = Path(a.story).resolve(); story = json.loads(sp.read_text())
    scene, problems = build(story, sp.parent)
    for p in problems: print('AVISO:', p, file=sys.stderr)
    print(f"{len(story['scenes'])} escenas → {len(scene['shots'])} planos, {scene['duration']} s, {len(scene['assets'])} recursos", file=sys.stderr)
    if a.check: sys.exit(1 if problems else 0)
    out = Path(a.out) if a.out else sp.with_name('scene.json')
    out.write_text(json.dumps(scene, ensure_ascii=False, separators=(',', ':')))
    print(out, file=sys.stderr)


if __name__ == '__main__':
    main()

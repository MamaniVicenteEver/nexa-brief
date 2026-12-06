"""Prepare urban resources during the normal Frontline scenes stage."""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

from src.config.profile_layout import layout_for_settings
from src.core.agente import flow

from .frontline_scene import CurrentStreetMap, StreetPlan

IDENT = re.compile(r'frontline-map-[a-f0-9]{20}')
FIELDS = ('id', 'name', 'era', 'year', 'source_url', 'license', 'attribution')


def public_contract(ident='layers.shape-streets'):
    prefix = 'frontline-briefing.'
    name = ident.removeprefix(prefix)
    if name not in ('layers.shape-streets', 'recipes.city_plan'):
        return None
    return {
        'id': prefix + name, 'schema_version': 'frontline-story-v1', 'family': name.split('.')[0],
        'data_schema': StreetPlan.model_json_schema(),
        'example': {'type': 'city_plan', 'title': 'Lisboa · Alfama', 'seconds': 5, 'darkness': 0.65,
                    'map': {'source': 'current', 'name': 'Lisboa · Alfama',
                            'bbox': [-9.144, 38.707, -9.122, 38.720]}},
        'formats': ['16x9', '9x16'], 'time_units': 'seconds',
        'availability': 'supported_by_adapter', 'location': 'shots',
    }


def map_library(settings):
    return layout_for_settings(settings).resources_dir / 'map'


def read_resource(library, ident):
    if not isinstance(ident, str) or not IDENT.fullmatch(ident):
        raise ValueError('invalid map resource ID')
    folder = library / ident
    source = folder / 'map.png'
    record = folder / 'resource.json'
    if any(path.is_symlink() for path in (folder, source, record)) or not source.is_file() or not record.is_file():
        raise ValueError('map resource is unavailable')
    meta = json.loads(record.read_text(encoding='utf-8'))
    if (not isinstance(meta, dict) or meta.get('id') != ident or meta.get('file') != 'map.png'
            or meta.get('era') not in ('current', 'historical')
            or not all(isinstance(meta.get(key), str) and meta[key].strip()
                       for key in ('name', 'license', 'attribution', 'source_url'))
            or (meta['era'] == 'historical' and type(meta.get('year')) is not int)):
        raise ValueError('map metadata is incomplete')
    return source, meta


def available_maps(library):
    if not library.is_dir():
        return []
    records = []
    for folder in sorted(library.glob('frontline-map-*')):
        try:
            _, meta = read_resource(library, folder.name)
        except (ValueError, OSError):
            continue
        records.append({key: meta[key] for key in FIELDS if key in meta})
        if len(records) == 30:
            break
    return records


async def prepare_for_scene(plan, library, template, staging, run):
    """Return scene references and portable files for the existing commit step."""
    references, resources, requests = {}, {}, {}
    for index, shot in enumerate(plan.shots):
        if not isinstance(shot, StreetPlan):
            continue
        try:
            request = shot.map
            if isinstance(request, CurrentStreetMap):
                if request.bbox not in requests:
                    cli = template / '_engine/tools/prepare_street_map.py'
                    result = await run(sys.executable, '-B', cli, '--resources', library,
                                       '--name', request.name, '--bbox', *request.bbox,
                                       cwd=template.parents[3])
                    requests[request.bbox] = json.loads(result.splitlines()[-1])['resource_id']
                ident = requests[request.bbox]
            else:
                ident = request.resource_id
            source, meta = read_resource(library, ident)
            relative = f'maps/{ident}.png'
            if ident not in resources:
                if hashlib.sha256(source.read_bytes()).hexdigest() != meta.get('sha256'):
                    raise ValueError('map resource checksum differs from its registration')
                target = staging / relative
                target.parent.mkdir(exist_ok=True)
                try:
                    os.link(source, target)
                except OSError as exc:
                    if exc.errno != errno.EXDEV:
                        raise
                    shutil.copyfile(source, target)
                resources[ident] = {'path': relative, **{key: meta[key] for key in FIELDS if key in meta}}
            references[index] = {'src': relative, **{key: meta[key] for key in ('era', 'attribution', 'year') if key in meta}}
        except (OSError, ValueError, KeyError, IndexError, TimeoutError) as exc:
            raise flow.StageError([{'campo': f'shots.{index}.map',
                'problema': f'No se pudo preparar el mapa. Revisa el recorte o usa un ID registrado. {str(exc)[-160:]}'}]) from exc
    return references, list(resources.values())

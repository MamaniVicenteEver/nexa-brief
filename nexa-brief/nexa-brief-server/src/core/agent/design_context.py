"""Read-only public context for three packaged design proposals.

Only repository-owned prompts and explicit catalog fields are returned. This is
not a producer and says nothing about creation or resource availability.
"""
from __future__ import annotations
import json
import re
from pathlib import Path

from src.core.agent.registry import DesignPackage, definition_file, packages
from src.core.agent.orchestrator import load_flow
from src.core.agent.prompt_loader import load_prompt

DESIGNS = frozenset({'vida-en-escena', 'promo-silhouette', 'sovereign-reel', 'frontline-briefing'})
DESIGN_PACKAGES = {'vida-en-escena': ('nodeaction', 'vida-en-escena'),
                   'promo-silhouette': ('nodevisual', 'promo-silhouette'),
                   'sovereign-reel': ('nodevisual', 'sovereign'),
                   'frontline-briefing': ('nodevisual', 'frontline-briefing')}
STAGES = frozenset({'research', 'script', 'media', 'scenes', 'publication'})
SCHEMAS = {'vida-en-escena': 'episode.schema.json', 'sovereign-reel': 'scene.schema.json',
           'promo-silhouette': 'timeline.schema.json'}
ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$')
ENGINE_SEGMENT = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_-]{0,127}$')
# Reject paths, URLs and control characters, including relative paths and drive paths.
PRIVATE = re.compile(r'(?:[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|(?:https?://)|(?:^|[\s"\x27`])(?:/(?=[A-Za-z0-9_.~-])|~[/\\]|\.\.?[/\\]|[A-Za-z]:[/\\])|\\)')


def _text(value, limit=10000):
    if not isinstance(value, str) or len(value) > limit or PRIVATE.search(value):
        raise ValueError('Unsafe catalog content')
    return value


def _package(templates: Path, design: str):
    if design not in DESIGNS:
        raise LookupError('Unknown design')
    package = packages(templates).get(design)
    if package is None:
        # Preserve the one existing Showcase definition while both deployed
        # APIs are using their shared legacy definition location.
        definition = definition_file(templates, design)
        if not definition.is_file():
            raise LookupError('Unknown design')
        root = templates.parent / 'designs'
        for part in DESIGN_PACKAGES[design]:
            root /= part
            if root.is_symlink():
                raise ValueError('Invalid package root')
        manifest = json.loads(definition.read_text(encoding='utf-8'))
        if manifest.get('id') != design or not manifest.get('production_template') or not root.is_dir():
            raise LookupError('Unknown design')
        package = DesignPackage(root, manifest)
    return package


def _native_schema(templates: Path, package) -> dict | None:
    if package.id == 'frontline-briefing':
        from src.core.agente.designs.frontline_scene import schema
        return schema()
    filename = SCHEMAS.get(package.id)
    root = package.manifest.get('engine_root')
    if filename is None or not isinstance(root, str):
        return None
    parts = root.split('/')
    if not 2 <= len(parts) <= 5 or any(not ENGINE_SEGMENT.fullmatch(part) for part in parts):
        raise ValueError('Invalid engine root')
    schema = templates
    for part in (*parts, 'schema', filename):
        schema /= part
        if schema.is_symlink():
            raise ValueError('Invalid schema')
    if not schema.is_file():
        return None
    if schema.stat().st_size > 128_000:
        raise ValueError('Invalid schema size')
    value = json.loads(schema.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('Invalid schema')
    return value


def silhouette_library(resources: Path) -> list[dict]:
    library = resources / 'siluetas'
    png = library / 'png'
    catalog = library / 'catalogo.json'
    if any(path.is_symlink() for path in (resources, library, png, catalog)):
        raise ValueError('Invalid silhouette library')
    if not catalog.is_file():
        return []
    if catalog.stat().st_size > 128_000:
        raise ValueError('Invalid silhouette catalog size')
    items = json.loads(catalog.read_text(encoding='utf-8')).get('items', {})
    result = []
    for ident, row in items.items():
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', ident):
            continue
        asset = png / f'{ident}.png'
        if not asset.is_file() or asset.is_symlink() or row.get('file') != f'png/{ident}.png':
            continue
        result.append({'id': ident, 'label': _text(row['label'], 250), 'kind': _text(row['kind'], 80),
                       'facing': _text(row.get('facing', ''), 40), 'license': _text(row['license'], 300)})
    return result


def stage(templates: Path, design: str, name: str, *, resources: Path | None = None) -> dict:
    if name not in STAGES:
        raise LookupError('Unknown stage')
    package = _package(templates, design)
    flow = load_flow(package)
    selected = next((s for s in flow.input_steps() if s.id == name), None)
    if selected is None:
        raise LookupError('Unknown stage')
    result = {'design_id': design, 'stage': name, 'scene_schema': _text(flow.scene_schema, 128),
              'instructions': _text(load_prompt(package, selected), 20000), 'creation_supported': False}
    if name == 'scenes':
        result['schema'] = _native_schema(templates, package)
    if design == 'promo-silhouette' and name == 'media' and resources is not None:
        result['silhouettes'] = silhouette_library(resources)
    return result


def _rows(templates: Path, design: str):
    _package(templates, design)
    path = definition_file(templates, design, catalog=True)
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError('Invalid catalog')
    doc = json.loads(path.read_text(encoding='utf-8'))
    if doc.get('design_id') != design or not isinstance(doc.get('entries'), list):
        raise ValueError('Invalid catalog')
    result = []
    for item in doc['entries']:
        ident = item.get('id')
        if not isinstance(ident, str) or not ID.fullmatch(ident):
            continue
        # Never return paths, previews, asset references, examples or freeform data.
        try:
            public = {'id': ident, 'label': _text(item.get('label', ident), 500),
                      'summary': _text(item.get('summary', ''), 2000),
                      'kind': _text(item.get('kind', ''), 100),
                      'family': _text(item.get('family', ''), 100)}
        except ValueError:
            continue
        result.append((public, item))
    if design == 'sovereign-reel' and not any(row['id'] == 'layers.video' for row, _ in result):
        result.append(({'id': 'layers.video', 'label': 'Clip de video',
                        'summary': 'Clip del proyecto, sincronizado y sin audio propio',
                        'kind': 'component', 'family': 'layers'}, {}))
    if design == 'promo-silhouette':
        # Themes are production contracts, not extra Showcase cards.
        from src.core.agente.designs.stencil_components import THEMES
        existing = {row['id'] for row, _raw in result}
        for theme in THEMES:
            ident = 'themes.' + theme
            if ident not in existing:
                result.append(({'id': ident, 'label': theme, 'summary': 'Tema de color del motor Stencil',
                                'kind': 'theme', 'family': 'themes'}, {}))
    return result


def components(templates: Path, design: str, query: str = '', offset: int = 0, limit: int = 24) -> dict:
    if not isinstance(query, str) or len(query) > 100 or PRIVATE.search(query) or isinstance(offset, bool) or not isinstance(offset, int) or offset < 0 or isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError('Invalid query')
    rows = [p for p, _ in _rows(templates, design) if query.casefold() in ' '.join((design + '.' + p['id'], p['id'], p['label'], p['summary'], p['family'])).casefold()]
    if design in {'sovereign-reel', 'promo-silhouette', 'frontline-briefing'}:
        if design == 'sovereign-reel':
            from src.core.agente.designs.sovereign_components import public_contract
        elif design == 'promo-silhouette':
            from src.core.agente.designs.stencil_components import public_contract
        else:
            from src.core.agente.designs.frontline_components import public_contract
        rows = [{**row, 'qualified_id': contract['id']} if (contract := public_contract(row['id'])) else row
                for row in rows]
    return {'design_id': design, 'items': rows[offset:offset + limit], 'offset': offset,
            'next_offset': offset + limit if offset + limit < len(rows) else None, 'total': len(rows), 'creation_supported': False}


def component(templates: Path, design: str, ident: str) -> dict:
    if not isinstance(ident, str) or not ID.fullmatch(ident):
        raise ValueError('Invalid component')
    prefix = design + '.'
    if ident.startswith(prefix):
        ident = ident[len(prefix):]
    for public, raw in _rows(templates, design):
        if public['id'] == ident:
            params = {}
            for key, value in raw.get('params', {}).items():
                if not isinstance(key, str) or not ID.fullmatch(key) or not isinstance(value, dict):
                    continue
                safe = {}
                for field in ('type', 'summary', 'min', 'max', 'default', 'enum', 'values'):
                    val = value.get(field)
                    if isinstance(val, str):
                        try: safe[field] = _text(val, 1000)
                        except ValueError: pass
                    elif isinstance(val, (int, float, bool)) or val is None:
                        if val is not None: safe[field] = val
                    elif isinstance(val, list) and all(isinstance(v, str) and len(v) <= 128 and not PRIVATE.search(v) for v in val):
                        safe[field] = val
                params[key] = safe
            component = {**public, 'params': params}
            if design in {'sovereign-reel', 'promo-silhouette', 'frontline-briefing'}:
                if design == 'sovereign-reel':
                    from src.core.agente.designs.sovereign_components import public_contract
                elif design == 'promo-silhouette':
                    from src.core.agente.designs.stencil_components import public_contract
                else:
                    from src.core.agente.designs.frontline_components import public_contract
                contract = public_contract(ident)
                if contract:
                    component['production_contract'] = contract
            return {'design_id': design, 'component': component, 'creation_supported': False}
    raise LookupError('Unknown component')

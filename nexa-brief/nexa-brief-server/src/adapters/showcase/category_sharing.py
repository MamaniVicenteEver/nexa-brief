"""Update a registered demo's reference categories with startup recovery."""
from __future__ import annotations

import json

from src.adapters.showcase.filesystem import _safe, _write
from src.core.explainer.production_templates import ID


def _nodes(raw):
    def walk(nodes, prefix=''):
        for key, node in nodes.items():
            path = f'{prefix}/{key}' if prefix else key
            yield path, node
            yield from walk(node.get('children', {}), path)
    return dict(walk(raw.get('categories', {})))


def _validate_config(raw):
    from src.core.categories import CategoryNode, validate_tree
    tree = {key: CategoryNode.model_validate(node) for key, node in raw.get('categories', {}).items()}
    validate_tree(tree, set(raw.get('niches', {})))


def _manifest(templates, journal):
    folder = journal['folder']
    if (not isinstance(folder, list) or len(folder) != 2
            or any(not isinstance(part, str) or not ID.fullmatch(part) for part in folder)):
        raise ValueError('Ubicación de demo inválida')
    path = _safe(templates, *folder, 'manifest.json')
    data = json.loads(path.read_text())
    if data.get('design') != journal['ident'] or data.get('demo') is not True:
        raise ValueError('La demo registrada ya no coincide con el diseño')
    return path, data


def _save_preserving_access(path, data):
    # Preserve the host owner's ACL while replacing metadata atomically.
    if path.is_symlink():
        raise ValueError('No se modifican archivos de configuración con enlaces simbólicos')
    from src.adapters.showcase.production import _owner, _write_owned
    _write_owned(path, data, _owner(path))


async def restore_sharing(service, path, journal):
    from src.config.settings import settings
    from src.core.categories import reload_categories
    from src.core.category_creation import _config_lock
    ident = journal.get('ident')
    if not isinstance(ident, str) or not ID.fullmatch(ident):
        raise ValueError('Identidad de referencia inválida')
    manifest_path, manifest = _manifest(service.templates, journal)
    if journal['had_manifest_shared']:
        manifest['shared_categories'] = journal['old_manifest_shared']
    else:
        manifest.pop('shared_categories', None)
    with _config_lock(settings.niches_path):
        raw = json.loads(settings.niches_path.read_text())
        for category, node in _nodes(raw).items():
            if ident not in node.get('shared_designs', []) and not journal['old_shared'].get(category, False):
                continue
            refs = [value for value in node.get('shared_designs', []) if value != ident]
            if journal['old_shared'].get(category, False):
                refs.append(ident)
            if refs or journal.get('old_field_present', {}).get(category, True):
                node['shared_designs'] = refs
            else:
                node.pop('shared_designs', None)
        _validate_config(raw)
        _save_preserving_access(manifest_path, manifest)
        _save_preserving_access(settings.niches_path, raw)
    reload_categories()
    previous = journal['old_row']
    if previous is None:
        await service.store.collection('showcase_designs').delete(ident)
    else:
        await service.store.collection('showcase_designs').upsert(previous, match=['id'])
    _write(path, {'state': 'recovered', 'kind': 'category-sharing', 'ident': ident})


async def apply_sharing(service, path, design, primary, shared, result):
    """Share the single registered demo, preserving the original owner category."""
    from src.config.settings import settings
    from src.core.categories import reload_categories
    from src.core.category_creation import _config_lock
    ident = design['id']
    folder = design['production_template']['folder'].split('/')
    journal = {'kind': 'category-sharing', 'state': 'moving', 'ident': ident, 'folder': folder}
    manifest_path, manifest = _manifest(service.templates, journal)
    if manifest.get('category') not in (None, primary):
        raise ValueError('La categoría principal no coincide con la demo registrada')
    old_row = service.store.collection('showcase_designs').get(ident)
    if old_row and old_row.get('category_path') not in (None, primary):
        raise ValueError('La categoría principal del diseño cambió')
    journal_written = False
    try:
        with _config_lock(settings.niches_path):
            raw = json.loads(settings.niches_path.read_text())
            nodes = _nodes(raw)
            if primary not in nodes or ident not in nodes[primary].get('designs', []):
                raise ValueError('La categoría principal no es dueña del diseño')
            if any(category not in nodes or ident in nodes[category].get('designs', []) for category in shared):
                raise ValueError('Las categorías de referencia no son válidas')
            journal.update(old_row=old_row,
                           had_manifest_shared='shared_categories' in manifest,
                           old_manifest_shared=manifest.get('shared_categories'),
                           old_shared={key: ident in node.get('shared_designs', []) for key, node in nodes.items()},
                           old_field_present={key: 'shared_designs' in node for key, node in nodes.items()})
            for key, node in nodes.items():
                if ident not in node.get('shared_designs', []) and key not in shared:
                    continue
                refs = [value for value in node.get('shared_designs', []) if value != ident]
                if key in shared:
                    refs.append(ident)
                node['shared_designs'] = refs
            _validate_config(raw)
            _write(path, journal)
            journal_written = True
            manifest['shared_categories'] = list(shared)
            _save_preserving_access(manifest_path, manifest)
            _save_preserving_access(settings.niches_path, raw)
        reload_categories()
        row = {**(old_row or {}), 'id': ident, 'definition_ref': ident,
               'revision': design['revision'], 'state': 'produccion',
               'category_path': primary, 'shared_categories': list(shared)}
        await service.store.collection('showcase_designs').upsert(row, match=['id'])
        _write(path, {'state': 'complete', 'kind': 'category-sharing', 'ident': ident})
    except BaseException:
        if journal_written:
            await restore_sharing(service, path, journal)
        raise
    return {**result, 'state': 'production', 'shared_categories': list(shared)}

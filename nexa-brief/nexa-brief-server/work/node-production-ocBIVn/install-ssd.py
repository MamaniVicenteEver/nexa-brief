#!/usr/bin/env python3
"""Install the verified Showcase overlays, move Stencil, and register profile assets."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile


FILE_API = '/api/v1/explainer/files/'
RESOURCE_API = '/api/v1/content/resources/'
STENCIL = 'node_visual/promo-silhouette'
CAMPAIGN = 'node_visual/promo-silhouette-campana'
STENCIL_LEGACY = 'nodemotion/commercial/promo-silhouette'
DESIGNS = {
    'vida-en-escena': ('nodeaction/vida-en-escena', 'node_action', 'vida-en-escena'),
    'sovereign-reel': ('nodevisual/sovereign', 'node_visual', 'sovereign-reel'),
    'promo-silhouette': ('nodevisual/promo-silhouette', 'node_visual', 'promo-silhouette'),
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError(f'Destino simbólico: {path.name}')
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o664
    with NamedTemporaryFile(mode='w', dir=path.parent, prefix='.' + path.name, delete=False, encoding='utf-8') as tmp:
        tmp.write(text)
        os.fchmod(tmp.fileno(), mode)
        name = tmp.name
    os.replace(name, path)


def write(path, data):
    atomic(path, json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def overlay(source, destination, files):
    for relative in files:
        atomic(destination / relative, (source / relative).read_text(encoding='utf-8'))


def silhouette_assets(library):
    data = read(library / 'catalogo.json')
    files = []
    for ident, item in data['items'].items():
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', ident) or item['file'] != f'png/{ident}.png':
            raise ValueError('ID de silueta inválido')
        file = library / item['file']
        if file.is_symlink() or hashlib.sha256(file.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError(f'Silueta faltante o modificada: {ident}')
        asset_id = 'nodevisual-sil-' + ident
        files.append((asset_id, file))
        item['file'] = asset_id + '/file'
    return data, files


def stencil_files(stage, templates, profile):
    source = templates / STENCIL_LEGACY
    demo = templates / STENCIL
    old_campaign = profile / 'productions/nodemotion/commercial/promo-silhouette-campana'
    campaign = profile / 'productions' / CAMPAIGN
    if not source.is_dir() or demo.exists() or not old_campaign.is_dir() or campaign.exists():
        raise ValueError('Hay una colisión o cambió el origen de Silhouette')
    demo.parent.mkdir(parents=True, exist_ok=True)
    paths = (source, demo.parent, old_campaign, campaign.parent)
    if len({path.stat().st_dev for path in paths}) != 1:
        raise ValueError('Los destinos de Silhouette no están en el SSD de origen')
    candidate = stage / 'candidate/src/templates' / STENCIL
    if (old_campaign / 'index.html').exists() or (source / 'manifest.json').exists():
        raise ValueError('Cambió la estructura del prototipo de Silhouette')
    library = profile / 'resources/siluetas'
    library_catalog, _ = silhouette_assets(library)

    journal = stage / 'stencil-transfer.json'
    if journal.exists():
        raise ValueError('Hay un traslado anterior de Silhouette en el diario')
    write(journal, {'state': 'moving', 'source': str(source), 'destination': str(demo),
                    'campaign_source': str(old_campaign), 'campaign_destination': str(campaign)})
    originals = {name: (source / name).read_text(encoding='utf-8')
                 for name in ('index.html', 'data/config.json', 'engine/core.js')}
    created = ['info.json', 'manifest.json', 'production-template.json', 'showcase', 'schema']
    if any((source / name).exists() for name in created):
        write(journal, {'state': 'aborted', 'reason': 'Silhouette cambió desde la preparación'})
        raise ValueError('La plantilla Silhouette cambió; revisa los cambios')
    os.rename(source, demo)
    try:
        os.rename(old_campaign, campaign)
        overlay(candidate, demo, ['engine/core.js', 'schema/timeline.schema.json', *[
            str(p.relative_to(candidate)) for p in sorted((candidate / 'showcase').glob('*.json'))
        ]])
        index = originals['index.html'].replace('../../../_tools/player/bridge.js', FILE_API + '_tools/player/bridge.js')
        atomic(demo / 'index.html', index)
        cfg = read(demo / 'data/config.json')
        cfg['library'].update(base=RESOURCE_API, catalog=RESOURCE_API + 'nodevisual-sil-catalog/file')
        write(demo / 'data/config.json', cfg)
        core = (demo / 'engine/core.js').read_text(encoding='utf-8')
        old_load = 'S.lib = await getJSON(S.libBase + "catalogo.json");'
        assert core.count(old_load) == 1
        core = core.replace(old_load, 'S.lib = await getJSON(qs.get("lib") || !lib.catalog ? S.libBase + "catalogo.json" : resolve(location.href, lib.catalog));')
        atomic(demo / 'engine/core.js', core)
        write(demo / 'info.json', {'title': 'Silhouette Sequence', 'design': 'promo-silhouette',
                                  'engine': 'stencil', 'is_new_design': True, 'status': 'en preparación'})
        write(demo / 'manifest.json', {'video_id': 'promo-silhouette', 'title': 'Silhouette Sequence',
                                      'design': 'promo-silhouette', 'engine': 'stencil', 'category': 'node_visual',
                                      'duration_seconds': 114, 'demo': True, 'status': 'en preparación',
                                      'editorial_status': 'pending'})
        write(demo / 'production-template.json', {'demo': True, 'design_id': 'promo-silhouette',
                                                  'origin': STENCIL_LEGACY})
        write(campaign / 'manifest.json', read(stage / 'manifests/promo-silhouette-campana.json'))
        preview = FILE_API + 'bundled/' + STENCIL + '/index.html'
        timeline = FILE_API + 'productions/' + CAMPAIGN + '/assets/timeline.json'
        atomic(campaign / 'index.html', f'''<!doctype html>
<html lang="es"><meta charset="utf-8"><title>Frente Cívico</title>
<script>
const target = new URL({json.dumps(preview)}, location.origin);
for (const name of ['format','controls','autoplay','t','loop']) {{
  const value = new URLSearchParams(location.search).get(name);
  if (value !== null) target.searchParams.set(name, value);
}}
target.searchParams.set('timeline', {json.dumps(timeline)});
location.replace(target.href);
</script></html>
''')
    except BaseException:
        if campaign.is_dir():
            (campaign / 'manifest.json').unlink(missing_ok=True)
            (campaign / 'index.html').unlink(missing_ok=True)
            os.rename(campaign, old_campaign)
        for name in created:
            path = demo / name
            if path.is_dir(): shutil.rmtree(path)
            else: path.unlink(missing_ok=True)
        for name, text in originals.items(): atomic(demo / name, text)
        os.rename(demo, source)
        write(journal, {'state': 'rolled_back'})
        raise
    write(journal, {'state': 'complete', 'demo': STENCIL, 'episode': CAMPAIGN})
    write(library / 'catalogo-nodevisual.json', library_catalog)
    print('Silhouette Sequence y Frente Cívico trasladados al SSD', flush=True)


def catalogs(stage, templates, design_ids, mode):
    prepared = stage / 'candidate/src'
    for ident in design_ids:
        package, category, demo_id = DESIGNS[ident]
        demo = templates / category / demo_id
        if not (demo / 'manifest.json').is_file():
            raise ValueError(f'Primero debe existir la demo trasladada de {ident}')
        source = prepared / 'designs' / package
        target = templates / '_tools/design-definitions' / ident
        design = read(source / 'design.json')
        catalog = read(source / 'showcase/catalog.json')
        if mode == 'skills':
            skill_target = templates.parent / 'designs' / package
            for path in [source / 'SKILL.md', *(source / 'agent-flow').rglob('*')]:
                if path.is_file():
                    atomic(skill_target / path.relative_to(source), path.read_text(encoding='utf-8'))
            continue
        if ident == 'promo-silhouette':
            design.update(production_template={'folder': STENCIL, 'demo': True,
                'project_id': ident, 'title': 'Silhouette Sequence',
                'preview_url': FILE_API + 'bundled/' + STENCIL + '/index.html'})
            design['legacy_engine_roots'] = [STENCIL_LEGACY]
        else:
            if not (templates / design['engine_root']).is_dir():
                raise ValueError(f'El motor de {ident} aún no está en producción')
            if mode == 'definitions':
                previous = read(target / 'design.json')
                design['production_template'] = previous['production_template']
                design['legacy_revisions'] = list(dict.fromkeys([
                    *previous.get('legacy_revisions', []), previous['revision'], *design.get('legacy_revisions', []),
                ]))
            elif ident == 'vida-en-escena':
                files = ['showcase.js', 'showcase/components.json', *[
                    f'showcase/titles/{name}' for name in ('intro.html', 'outro.html', 'piece.js', 'piece.css', 'pieces.json')]]
                overlay(prepared / 'templates' / design['engine_root'], templates / design['engine_root'], files)
            else:
                engine = prepared / 'templates' / design['engine_root']
                files = ['showcase.js', 'showcase/components.json', *[
                    str(p.relative_to(engine)) for p in sorted((engine / 'showcase/demos').glob('*.json'))]]
                overlay(engine, templates / design['engine_root'], files)
        if mode != 'definitions':
            continue
        design['state'] = 'produccion'
        # Both deployed APIs currently read the shared legacy definitions from their
        # mounted template tree. Do not create a duplicate packaged definition.
        write(target / 'catalog.json', catalog)
        write(target / 'design.json', design)
        print(f'{ident}: {len(catalog["entries"])} vistas registradas', flush=True)


async def register(designs):
    from src.adapters.showcase.filesystem import FilesystemShowcaseAdapter
    from src.config.profile_layout import layout_for_settings
    from src.config.settings import settings
    from src.core.categories import reload_categories
    from src.core.category_creation import _config_lock, _write_config_atomically
    from src.core.content_registry import register_resource, upsert_video
    from src.core.data import collection, coordination

    layout = layout_for_settings(settings)
    adapter = FilesystemShowcaseAdapter.from_settings()
    async with coordination('showcase'):
        for ident in designs:
            definition, catalog = adapter._definition(ident)
            if definition['state'] != 'produccion' or not definition.get('production_template'):
                raise ValueError(f'Definición incompleta de {ident}')
            await collection('showcase_designs').upsert({
                'id': ident, 'definition_ref': ident, 'revision': catalog['revision'],
                'state': 'produccion', 'category_path': definition['category_path'], 'shared_categories': [],
            }, match=['id'])
        if 'promo-silhouette' not in designs:
            return
        for video_id, key, title in [
            ('promo-silhouette', 'bundled/' + STENCIL, 'Silhouette Sequence'),
            ('promo-silhouette-campana', 'productions/' + CAMPAIGN, 'Frente Cívico · Cierre de campaña'),
        ]:
            await upsert_video(video_id, video_id, details={'folder_key': key, 'title': title})
        library = layout.resources_dir / 'siluetas'
        data, files = silhouette_assets(library)
        for asset_id, file in files:
            await register_resource('promo-silhouette', file.relative_to(layout.root), kind='image', asset_id=asset_id)
        catalog = library / 'catalogo-nodevisual.json'
        if catalog.is_symlink() or read(catalog) != data:
            raise ValueError('El catálogo de siluetas cambió desde la verificación')
        await register_resource('promo-silhouette', catalog.relative_to(layout.root),
                                kind='json', asset_id='nodevisual-sil-catalog')
        with _config_lock(settings.niches_path):
            config = read(settings.niches_path)
            category = config['categories']['node_visual']
            category['designs'] = list(dict.fromkeys([*category.get('designs', []), 'promo-silhouette']))
            category['status'] = 'active'
            _write_config_atomically(settings.niches_path, config)
            reload_categories()
        print(f'{len(data["items"])} siluetas registradas con sus archivos originales', flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode', choices=('files', 'overlays', 'definitions', 'skills', 'register'))
    cli.add_argument('stage', type=Path)
    cli.add_argument('templates', type=Path)
    cli.add_argument('profile', type=Path)
    cli.add_argument('designs', nargs='*', choices=DESIGNS)
    args = cli.parse_args()
    if args.mode == 'files':
        stencil_files(args.stage, args.templates, args.profile)
    elif args.mode == 'register':
        asyncio.run(register(args.designs))
    else:
        catalogs(args.stage, args.templates, args.designs, args.mode)


if __name__ == '__main__':
    main()

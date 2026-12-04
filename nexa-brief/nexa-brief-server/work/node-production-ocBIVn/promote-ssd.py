#!/usr/bin/env python3
"""Run the existing promotion transaction for the two legacy design families."""

import argparse
import asyncio
import importlib.util
import json
import os
from pathlib import Path
from unittest.mock import patch

from src.adapters.showcase import technical_review
from src.adapters.showcase.filesystem import _write
from src.adapters.showcase.production import FilesystemDesignProduction
from src.config.content_paths import production_root, sandbox_root
from src.config.settings import settings


PROJECTS = {
    'vida-en-escena': ('nodeaction', 'node_action', True, 'Un día cualquiera'),
    'vida-en-escena-heladeria': ('nodeaction', 'node_action', False, 'Un helado a tiempo'),
    'sovereign-reel': ('nodepolitics', 'node_visual', True, 'Ni un paso atrás · URSS'),
    'sovereign-usa': ('nodepolitics', 'node_visual', False, 'Tierra de los libres · EE. UU.'),
}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def stage_sovereign(stage):
    target = settings.templates_dir / '_tools/design-definitions/sovereign-reel'
    if target.is_dir():
        design = load(target / 'design.json')
        if design['engine_id'] != 'nodepolitics/_engine' or design.get('production_template'):
            raise ValueError('Ya existe otra definición de Sovereign; revisar antes de mover')
        return
    source = stage / 'candidate/src/designs/nodevisual/sovereign'
    design = load(source / 'design.json')
    # Keep the engine pointing to its current location until the service moves it.
    design['engine_root'] = 'sandbox/nodepolitics/_engine'
    design.pop('legacy_engine_roots', None)
    target.mkdir()
    try:
        _write(target / 'catalog.json', load(source / 'showcase/catalog.json'))
        _write(target / 'design.json', design)
    except BaseException:
        (target / 'catalog.json').unlink(missing_ok=True)
        (target / 'design.json').unlink(missing_ok=True)
        target.rmdir()
        raise


async def promote(stage, ident, reviewer):
    folder, category, demo, title = PROJECTS[ident]
    source = sandbox_root() / folder / ident
    root = settings.templates_dir if demo else production_root()
    destination = root / category / ident
    if not source.exists() and destination.is_dir():
        print(f'{ident}: ya está en {destination}', flush=True)
        return
    if not source.is_dir() or destination.exists() or source.stat().st_dev != root.stat().st_dev:
        raise ValueError(f'Origen y destino incompatibles para {ident}')

    if ident == 'sovereign-reel':
        stage_sovereign(stage)
    if not demo and not (source / 'manifest.json').exists():
        _write(source / 'manifest.json', load(stage / 'manifests' / f'{ident}.json'))

    info = load(source / 'info.json')
    draft = {'title': title, 'description': info.get('summary') or info.get('description') or title,
             'publication': {}, 'demo': demo, 'category': category, 'shared_categories': [],
             'poster_styles': []}
    workflow = FilesystemDesignProduction()
    dependencies = settings.templates_dir / 'sandbox/nodeaction/_vida/node_modules'
    moved_dependencies = dependencies.parent.parent / '.vida-node-modules-production'
    if ident == 'vida-en-escena' and dependencies.is_dir():
        if moved_dependencies.exists() or moved_dependencies.is_symlink():
            raise ValueError('Hay dependencias pendientes de una ejecución anterior')
        # Package-manager symlinks belong to tooling, not to the public engine.
        os.rename(dependencies, moved_dependencies)
    try:
        await workflow.save(folder, ident, draft)
        with patch.object(technical_review, 'review_files', reviewer):
            await workflow._validate(folder, ident)
        result = workflow.inspect(folder, ident)
        if not result['can_pass']:
            raise RuntimeError(json.dumps({'project': ident, 'error': result['error'],
                                           'issues': (result.get('report') or {}).get('issues', [])},
                                          ensure_ascii=False))
        result = await workflow.move(folder, ident, {'category': category, 'shared_categories': []})
        if result['state'] != 'production' or not (destination / 'manifest.json').is_file() or source.exists():
            raise RuntimeError(f'La transacción no dejó una ubicación única para {ident}')
        print(f'{ident}: {result["state"]}, {destination}', flush=True)
    finally:
        if ident == 'vida-en-escena' and moved_dependencies.is_dir():
            # Keep the tools on SSD outside the public engine after a successful move.
            # Restore the original checkout layout if the move failed.
            if dependencies.parent.is_dir():
                os.rename(moved_dependencies, dependencies)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    parser.add_argument('projects', nargs='+', choices=PROJECTS)
    args = parser.parse_args()
    backend = args.stage / 'review/src/adapters/showcase/technical_review.py'
    spec = importlib.util.spec_from_file_location('node_ssd_technical_review', backend)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    async def run():
        for ident in args.projects:
            await promote(args.stage, ident, module.review_files)

    asyncio.run(run())


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Install proposed editorial metadata without advancing recording approval."""

import hashlib
import json
from pathlib import Path
import sys

from src.config.content_paths import production_root
from src.config.settings import settings
from src.core.explainer.publishing import store
from src.core.explainer.publishing.strategies import active_strategies


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_new(path, value):
    with path.open('x', encoding='utf-8') as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write('\n')


def vida_inputs(source, folder, ident):
    evidence = read(source / f'{ident}.timeline-evidence.json')
    assets = folder / 'assets'
    mix = assets / 'dialogue.mix.json'
    if hashlib.sha256(mix.read_bytes()).hexdigest() != evidence['source_files']['assets/dialogue.mix.json']:
        raise ValueError(f'Cambió la mezcla de {ident}')
    if not (assets / 'dialogue.mp3').is_file():
        raise ValueError(f'Falta el audio de {ident}')
    script = assets / 'script.json'
    if not script.exists():
        write_new(script, read(source / f'{ident}.script.json'))


def main():
    source = Path(sys.argv[1])
    selected = set(sys.argv[2:])
    categories = {'node_action': active_strategies('node_action'), 'node_visual': active_strategies('node_visual')}
    for ident, category, demo in [
        ('vida-en-escena', 'node_action', True), ('vida-en-escena-heladeria', 'node_action', False),
        ('sovereign-reel', 'node_visual', True), ('sovereign-usa', 'node_visual', False),
        ('promo-silhouette', 'node_visual', True),
        ('promo-silhouette-campana', 'node_visual', False),
    ]:
        if selected and ident not in selected:
            continue
        root = settings.templates_dir if demo else production_root()
        folder = root / category / ident
        if not (folder / 'manifest.json').is_file():
            raise ValueError(f'El video {ident} aún no está en producción')
        if category == 'node_action':
            vida_inputs(source, folder, ident)
        original = source / 'thumbnail-proposals' / f'{ident}.json'
        if not original.is_file():
            original = source / f'{ident}.json'
        package_path = source / 'refined' / f'{ident}.json'
        if not package_path.is_file():
            package_path = original
        if not package_path.is_file():
            continue
        package = store.PublishPackage.model_validate_json(package_path.read_text(encoding='utf-8'))
        if package.category != category or not package.preserve_opening:
            raise ValueError(f'Paquete editorial incompatible para {ident}')
        if (folder / 'publish.json').exists():
            old = store.load_package(folder)
            prior = store.PublishPackage.model_validate_json(original.read_text(encoding='utf-8'))
            if (old is None or package_path == original or read(folder / 'manifest.json').get('editorial_status') != 'pending'
                    or old.model_dump(exclude={'strategies_used'}) != prior.model_dump(exclude={'strategies_used'})):
                print(f'{ident}: conserva el paquete existente', flush=True)
                continue
        data = store.save_package(folder, package, categories[category])
        print(f'{ident}: paquete preparado para revisión ({len(data["youtube_title_alternatives"]) + 1} títulos)', flush=True)


if __name__ == '__main__':
    main()

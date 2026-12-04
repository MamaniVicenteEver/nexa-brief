#!/usr/bin/env python3
"""Prepare six installed videos with native covers, without models or recording.

Run inside the API container only after deployment and an independent idle check.
All writes are made by the normal preparation service in the active SSD profile.
"""
from __future__ import annotations
import argparse
import asyncio
import hashlib
import inspect
import json
import sys
import time
from pathlib import Path

from PIL import Image
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.explainer.catalog import get_video
from src.core.explainer.editorial_preparation import EditorialPreparationService
from src.core.explainer import thumbnails
from src.core.explainer.native_covers import theme_for
from src.core.explainer.publication_workspace import is_bundled_demo, publication_workspace
from src.core.task_ownership import task_is_owned

IDS = ('sovereign-reel', 'sovereign-usa', 'promo-silhouette',
       'promo-silhouette-campana', 'vida-en-escena', 'vida-en-escena-heladeria')

class ModelForbidden:
    async def generate(self, *args, **kwargs):
        raise RuntimeError('BLOQUEADO: no se permite llamar al modelo')


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def path_in(child: Path, root: Path) -> bool:
    return child.resolve().is_relative_to(root.resolve())


async def main(args):
    layout = layout_for_settings(settings)
    if layout.schema_version != 3:
        raise RuntimeError('Se requiere el perfil v3 explícito')
    if layout.root.resolve() != args.expected_profile.resolve():
        raise RuntimeError('El perfil activo no coincide con --expected-profile')
    if not path_in(layout.data_dir, layout.root) or not path_in(layout.runtime_dir, layout.root):
        raise RuntimeError('Datos o runtime están fuera del perfil esperado')
    if 'reuse_only' not in inspect.signature(EditorialPreparationService.submit).parameters:
        raise RuntimeError('Falta la protección reuse_only en el servicio instalado')
    if not args.confirm_idle:
        raise RuntimeError('Verifica trabajos activos en la API y pasa --confirm-idle')
    svc = EditorialPreparationService(generator=ModelForbidden())
    for ident in IDS:
        video = get_video(ident)
        if video is None:
            raise RuntimeError(f'{ident}: no figura en el catálogo')
        if not theme_for(video):
            raise RuntimeError(f'{ident}: el diseño {video.design} no tiene portada nativa')
        if task_is_owned('editorial-preparation', ident):
            raise RuntimeError(f'{ident}: existe una preparación activa')
        previous = svc.latest(ident)
        if previous and previous.get('state') in {'queued', 'running'}:
            raise RuntimeError(f'{ident}: hay una preparación activa o interrumpida; resolver antes')
        workspace = publication_workspace(video)
        if is_bundled_demo(video) and not path_in(workspace, layout.data_dir):
            raise RuntimeError(f'{ident}: el estado de demo no está en data del perfil')
        manifest = video.path/'manifest.json'
        original = sha(manifest) if is_bundled_demo(video) else None
        print(f'{ident}: preparando', flush=True)
        status = await svc.submit(ident, regenerate=False, reuse_only=True)
        run_id = status.get('run_id')
        if not run_id:
            raise RuntimeError(f'{ident}: respuesta sin run_id')
        deadline = time.monotonic() + args.timeout
        while True:
            status = svc.status(ident)
            if status.get('run_id') != run_id:
                raise RuntimeError(f'{ident}: cambió la ejecución activa')
            if status.get('state') not in {'queued', 'running'}:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError(f'{ident}: excedió {args.timeout}s; detener e investigar')
            await asyncio.sleep(1)
        if status.get('state') != 'ready':
            raise RuntimeError(f'{ident}: {status.get("state")} {status.get("error")} {status.get("issues")}')
        current = get_video(ident)
        if current is None or not current.ready:
            raise RuntimeError(f'{ident}: la aplicación no informa video.ready')
        specs = thumbnails.intro_specs(current)
        if set(specs) != {'A','B','C'} or any(s.get('component') != 'native-cover' for s in specs.values()):
            raise RuntimeError(f'{ident}: specs de portada incompletos o no nativos')
        for option, spec in specs.items():
            for orientation, expected in [('16x9', (1280, 720)), ('9x16', (1080, 1920))]:
                image = thumbnails.thumbnail_file(current, option, orientation)
                if not image.is_file() or not image.with_suffix('.webp').is_file():
                    raise RuntimeError(f'{ident}: faltan archivos {option} {orientation}')
                if not thumbnails.capture_current(current, option, spec, orientation):
                    raise RuntimeError(f'{ident}: firma inválida {option} {orientation}')
                for path in (image, image.with_suffix('.webp')):
                    with Image.open(path) as picture:
                        if picture.size != expected:
                            raise RuntimeError(f'{ident}: dimensiones inválidas {path.name}')
                        picture.verify()
        if original is not None and sha(manifest) != original:
            raise RuntimeError(f'{ident}: se modificó el manifiesto canónico de la demo')
        print(json.dumps({'id':ident, 'state':'ready', 'covers':6,
                          'demo_manifest_unchanged': original is not None}, ensure_ascii=False), flush=True)
    print('Seis preparaciones verificadas; no se invocó ningún modelo ni grabación.', flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--expected-profile', type=Path, required=True,
                        help='raíz absoluta del perfil activo, verificada previamente en SSD')
    parser.add_argument('--confirm-idle', action='store_true',
                        help='confirma que el operador verificó trabajos activos desde la API')
    parser.add_argument('--timeout', type=int, default=300)
    options = parser.parse_args()
    if not options.expected_profile.is_absolute() or options.timeout <= 0:
        parser.error('el perfil debe ser absoluto y el timeout positivo')
    try:
        asyncio.run(main(options))
    except Exception as exc:
        print(f'ACEPTACIÓN DETENIDA: {exc}', file=sys.stderr, flush=True)
        raise SystemExit(1)

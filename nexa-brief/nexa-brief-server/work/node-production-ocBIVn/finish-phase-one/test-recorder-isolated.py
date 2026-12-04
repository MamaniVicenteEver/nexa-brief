"""Run recorder regression doubles with every resolved render root in a disposable SSD directory."""

from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
if not root.is_dir() or not root.name.startswith('record-test-'):
    raise SystemExit('Se requiere un directorio de pruebas descartable')

from src.config import profile_layout, render_storage
from src.config.settings import settings

settings.storage_profile_dir = root / 'profile'
settings.storage_layout_version = 3
settings.data_dir = root / 'profile/data'
settings.templates_dir = root / 'templates'
settings.renders_dir = None
settings.render_storage_root = None
settings.templates_dir.mkdir()


def reject_external(*args, **kwargs):
    raise RuntimeError('El disco de renders externo está inhabilitado en pruebas')


resolve_layout = profile_layout.layout_for_settings


def isolated_layout(options):
    layout = resolve_layout(options)
    if not layout.root.is_relative_to(root) or not layout.renders_dir.is_relative_to(root):
        raise RuntimeError('La ruta de prueba sale del SSD reservado')
    return layout


profile_layout.layout_for_settings = isolated_layout
render_storage.assert_render_storage_mounted = reject_external

import pytest

raise SystemExit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--basetemp', str(root / 'pytest'),
                              'tests/unit/test_native_cards_recording.py',
                              'tests/unit/test_native_explainer_recording.py']))

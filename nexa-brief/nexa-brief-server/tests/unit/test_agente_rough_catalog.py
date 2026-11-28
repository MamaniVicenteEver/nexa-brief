import json
import pytest
from src.core.agente.designs import docs
from src.core.agente.flow import StageError
from src.core.agente.designs import rough_catalog as catalog


def test_catalog_uses_shared_components_and_does_not_expose_server_paths():
    view = catalog.public_catalog()
    names = {x['tipo'] for x in view}
    assert {'rough.introv1', 'rough.introv2', 'rough.flow', 'common.tabloid'} <= names
    assert 'common.capas' not in names
    assert all(not name.startswith('rough.sketch.') for name in names)
    assert not docs.INTERNAL.search(json.dumps(view, ensure_ascii=False))


def test_resolves_only_delivered_image_ids(tmp_path):
    media = tmp_path / 'assets' / 'media'
    media.mkdir(parents=True)
    (media / 'foto-1.jpg').write_bytes(b'placeholder')
    params = catalog.validate_params(tmp_path, 'rough.introv2', {'text': 'Python hoy', 'src': 'foto-1'})
    assert params['src'] == 'assets/media/foto-1.jpg'
    assert params['text'] == 'Python hoy'
    with pytest.raises(StageError):
        catalog.validate_params(tmp_path, 'rough.introv2', {'text': 'Hola', 'src': '../secreto'})
    with pytest.raises(StageError):
        catalog.validate_params(tmp_path, 'rough.introv2', {'text': 'Hola', 'src': 'ausente'})


def test_rejects_unknown_components_fields_types_and_out_of_range(tmp_path):
    for name, params in [('rough.inventado', {}), ('rough.introv1', {'text': 'hola', 'zz': 1}),
                         ('rough.introv1', {}), ('common.punch', {'text': 'hola', 'size': True}),
                         ('common.punch', {'text': 'hola', 'size': 9})]:
        with pytest.raises(StageError):
            catalog.validate_params(tmp_path, name, params)

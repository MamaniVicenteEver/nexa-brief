import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from src.core.agente import flow, publicacion
from src.core.agente.flow import StageError

class Producer:
    def __init__(self): self.updated = False
    async def _update(self, *args, **kwargs): self.updated = True

def test_saved_package_is_required_before_ready(tmp_path):
    root = tmp_path / 'video'
    root.mkdir()
    manifest = root / 'manifest.json'
    manifest.write_text(json.dumps({'status': 'en publicacion'}))
    rec = {'design': 'test', 'video_id': 'video', 'production_id': 'p'}
    producer = Producer()
    with patch.object(flow, 'publishes_by_stage', return_value=True), \
         patch('src.core.explainer.publishing.store.load_package', return_value=None), \
         patch('src.core.explainer.catalog.get_video', return_value=SimpleNamespace(path=root)):
        with pytest.raises(StageError):
            asyncio.run(flow.finish(producer, rec, root, duration=120))
    assert json.loads(manifest.read_text())['status'] == 'en publicacion'
    assert not producer.updated

def test_invalid_final_package_is_rejected_using_app_rules(tmp_path):
    rec = {'video_id': 'video'}
    video = SimpleNamespace(path=tmp_path)
    issue = SimpleNamespace(level='error', field='titles.youtube', message='falta un título')
    with patch('src.core.explainer.publishing.store.load_package', return_value=object()), \
         patch('src.core.explainer.catalog.get_video', return_value=video), \
         patch('src.core.explainer.publishing.strategies.strategies_for_review', return_value='app-rules') as rules, \
         patch.object(publicacion, 'check_package', return_value=[issue]) as check:
        with pytest.raises(StageError) as err:
            publicacion.validar_final(tmp_path, rec, duration=123)
        rules.assert_called_once_with(video)
        check.assert_called_once_with(check.call_args.args[0], 'app-rules', tmp_path, 123)
        assert err.value.fields[0]['campo'].startswith('titulos')

def test_valid_final_package_passes(tmp_path):
    with patch('src.core.explainer.publishing.store.load_package', return_value=object()), \
         patch('src.core.explainer.catalog.get_video', return_value=SimpleNamespace(path=tmp_path)), \
         patch('src.core.explainer.publishing.strategies.strategies_for_review', return_value='app-rules'), \
         patch.object(publicacion, 'check_package', return_value=[]):
        publicacion.validar_final(tmp_path, {'video_id': 'video'}, duration=123)

def test_rough_publication_components_are_from_its_own_catalog_without_internal_paths():
    from src.core.agente.designs import docs
    components = publicacion.componentes('rough')
    assert [x['componente'] for x in components] == ['rough.introv1', 'rough.introv2', 'common.tabloid']
    assert all(x['parametros']['text']['required'] for x in components)
    assert not docs.INTERNAL.search(json.dumps(components, ensure_ascii=False))
    assert components[1]['ejemplo']['src'] == 'id-de-imagen'


def test_rough_thumbnail_context_does_not_offer_video_clips_as_images(tmp_path):
    (tmp_path / 'licencias.json').write_text(json.dumps({'medios':[
        {'id':'foto', 'archivo':'assets/media/foto.jpg', 'muestra':'fotografía'},
        {'id':'clip', 'archivo':'assets/media/clip.mp4', 'muestra':'video'}]}))
    ctx = publicacion.contexto(tmp_path, design_id='rough', categoria='node_tech', ejemplo={}, segmentos=[])
    assert [m['id'] for m in ctx['medios']] == ['foto']


def test_publication_hook_failure_returns_to_publication_without_ready(tmp_path, monkeypatch):
    from src.core.explainer import thumbnails
    root = tmp_path / 'video'; root.mkdir()
    (root / 'publish.json').write_text(json.dumps({'thumbnail':{}}))
    class Fake:
        def __init__(self): self.rec={'production_id':'p','video_id':'video','design':'rough'}
        def get(self, pid): return dict(self.rec)
        def _root(self, rec): return tmp_path
        async def _update(self, pid, **patch): self.rec.update(patch)
    producer = Fake()
    async def invalid(*args): raise StageError([{'campo':'miniatura', 'problema':'no pasó la revisión'}])
    monkeypatch.setattr(flow, 'adapter', lambda rec: SimpleNamespace(prepare_publication=invalid))
    asyncio.run(publicacion._renderizar(producer, 'p'))
    assert producer.rec['agente_stage'] == 'publicacion'
    assert producer.rec['agente_wait'] == 'input'
    assert producer.rec['state'] == 'incomplete'


@pytest.mark.asyncio
async def test_thumbnail_render_must_leave_current_captures_before_ready(tmp_path, monkeypatch):
    from unittest.mock import AsyncMock

    from src.core.explainer import catalog, thumbnails

    record = {"production_id": "p", "video_id": "video", "design": "binary"}
    root = tmp_path / "video"
    root.mkdir()
    (root / "publish.json").write_text(json.dumps({"thumbnail": {"tabloid": {"text": "OPENING"}}}))
    producer = SimpleNamespace(get=lambda _: record, _root=lambda _: tmp_path, _update=AsyncMock())
    video = SimpleNamespace(path=root)
    monkeypatch.setattr(flow, "adapter", lambda _: SimpleNamespace())
    monkeypatch.setattr(catalog, "get_video", lambda _: video)
    monkeypatch.setattr(thumbnails, "render", AsyncMock(return_value={option: root / option for option in "ABC"}))
    monkeypatch.setattr(thumbnails, "intro_specs", lambda _: {option: {} for option in "ABC"})
    monkeypatch.setattr(thumbnails, "capture_current", lambda _video, option, _spec: option != "C")
    finish = AsyncMock()
    monkeypatch.setattr(flow, "finish", finish)

    await publicacion._renderizar(producer, "p")

    finish.assert_not_awaited()
    assert producer._update.await_args.kwargs["agente_wait"] == "failed"
    assert producer._update.await_args.kwargs["agente_post_kind"] == "publicacion"

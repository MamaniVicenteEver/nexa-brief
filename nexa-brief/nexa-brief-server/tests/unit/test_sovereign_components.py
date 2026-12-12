"""Regression tests for opt-in Sovereign component compositions."""
import copy
from pathlib import Path

import pytest
from src.core.agente import flow
from src.core.agente.designs import sovereign_components as components
from src.core.agente.designs import sovereign_external


@pytest.fixture
def composition():
    prefix = components.PREFIX
    return {
        'component_schema': components.SCHEMA_ID,
        'engine': 'sovereign', 'duration': 8,
        'assets': {'image_a': 'new-image-a', 'image_b': 'new-image-b'},
        'finish': {'component': prefix + 'finish.sepia', 'data': {'grain': 0.1}},
        'shots': [
            {'id': 'a', 't0': 0, 't1': 4.5, 'layers': [
                {'component': prefix + 'layers.solid', 'data': {'color': '#222222'}},
                {'component': prefix + 'layers.image', 'data': {'asset': 'image_a', 'fit': 'contain'}},
                {'component': prefix + 'layers.text', 'data': {'text': 'Nuevo vídeo', 'h': 1.2}},
            ]},
            {'id': 'b', 't0': 3.5, 't1': 8, 'layers': [
                {'component': prefix + 'layers.image', 'data': {'asset': 'image_b'}}]},
        ],
        'transitions': [{'component': prefix + 'transitions.crossfade',
                         'data': {'from': 'a', 'to': 'b', 't0': 3.5, 't1': 4.5}}],
    }


def test_materializes_without_mutating_input(composition):
    before = copy.deepcopy(composition)
    native = components.materialize(composition)
    assert composition == before
    assert native['finish'] == {'look': 'sepia', 'grain': 0.1}
    assert native['shots'][0]['layers'][1] == {'type': 'image', 'asset': 'image_a', 'fit': 'contain'}
    assert native['shots'][0]['layers'][2]['text'] == 'Nuevo vídeo'
    assert native['transitions'] == [{'type': 'crossfade', 'from': 'a', 'to': 'b', 't0': 3.5, 't1': 4.5}]


@pytest.mark.parametrize('mutation,field', [
    (lambda x: x['shots'][0]['layers'][1]['data'].pop('asset'), 'shots[0].layers[1].data'),
    (lambda x: x['shots'][0]['layers'][1]['data'].update(asset='absent'), 'shots[0].layers[1].data.asset'),
    (lambda x: x['shots'][0]['layers'][2]['data'].update(text=17), 'shots[0].layers[2].data.text'),
    (lambda x: x['shots'][0]['layers'][1]['data'].update(flpiX=True), 'shots[0].layers[1].data'),
    (lambda x: x['transitions'][0]['data'].update(to='absent'), 'transitions[0].data.to'),
    (lambda x: x['transitions'][0]['data'].update(t0=2), 'transitions[0].data.to'),
    (lambda x: x['shots'][1].update(id='a'), 'shots[1].id'),
    (lambda x: x['shots'][0]['layers'][1].update(component='sovereign-reel.layers.nonexistent'), 'shots[0].layers[1].component'),
])
def test_invalid_composition_reports_location(composition, mutation, field):
    mutation(composition)
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == field


def test_public_contract_has_real_types_and_does_not_leak_mutations():
    contract = components.public_contract('layers.image')
    assert contract['id'] == 'sovereign-reel.layers.image'
    assert contract['data_schema']['required'] == ['asset']
    assert contract['data_schema']['properties']['flipX']['type'] == 'boolean'
    contract['data_schema']['required'].clear()
    assert components.public_contract('layers.image')['data_schema']['required'] == ['asset']
    assert components.public_contract('layers.nonexistent') is None


@pytest.mark.asyncio
async def test_existing_and_component_inputs_share_existing_producer(tmp_path, monkeypatch, composition):
    assets = tmp_path / 'assets' / 'media'
    assets.mkdir(parents=True)
    for name in ('new-image-a.jpg', 'new-image-b.jpg'):
        (assets / name).write_bytes(b'test image')
    (tmp_path / 'manifest.json').write_text('{}')
    (tmp_path / 'assets' / 'config.json').write_text('{\"audio\":null}')
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    from src.core.agente.designs import sovereign_prepare
    calls = []
    monkeypatch.setattr(sovereign_prepare, 'validate_compilation', lambda _, scene: calls.append(scene))
    async def start_post(_producer, _rec, _root, duration):
        return {'duration': duration}
    monkeypatch.setattr(flow, 'start_post', start_post)
    assert (await sovereign_external.deliver_legacy_scene(None, {}, composition))['duration'] == 8
    assert calls[-1]['shots'][0]['layers'][1]['asset'] == 'image_a'
    import json
    saved = json.loads((tmp_path / 'assets' / 'scene.json').read_text())
    assert saved['assets'] == {'image_a': 'media/new-image-a.jpg', 'image_b': 'media/new-image-b.jpg'}
    assert saved['shots'][0]['layers'][1]['type'] == 'image'
    old_scene = components.materialize(composition)
    assert (await sovereign_external.deliver_legacy_scene(None, {}, old_scene))['duration'] == 8
    assert calls[-1]['shots'][0]['layers'][1]['asset'] == 'image_a'


@pytest.mark.asyncio
async def test_invalid_opt_in_is_rejected_before_writing(tmp_path, monkeypatch, composition):
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    composition['shots'][0]['layers'][1]['data']['asset'] = 'missing'
    with pytest.raises(flow.StageError) as caught:
        await sovereign_external.deliver_legacy_scene(None, {}, composition)
    assert caught.value.fields[0]['campo'] == 'shots[0].layers[1].data.asset'
    assert not (tmp_path / 'assets' / 'scene.json').exists()


def test_creator_receives_recipe_plan_contract():
    # El asistente ya no recibe el esquema de componentes: elige recetas y el servidor arma la escena.
    context = sovereign_external.scene_context(None, {})
    assert context['esquema'] == 'sovereign-plan-v1'
    assert 'component_contract' not in context


def test_catalog_detail_accepts_qualified_or_existing_id():
    from src.core.agent import design_context
    root = Path.cwd() / 'src' / 'templates'
    old = design_context.component(root, 'sovereign-reel', 'layers.image')
    qualified = design_context.component(root, 'sovereign-reel', 'sovereign-reel.layers.image')
    assert old == qualified
    assert old['component']['production_contract']['id'] == 'sovereign-reel.layers.image'
    assert old['component']['production_contract']['data_schema']['required'] == ['asset']
    listed = design_context.components(root, 'sovereign-reel', query='layers.image')
    row = next(item for item in listed['items'] if item['id'] == 'layers.image')
    assert row['qualified_id'] == 'sovereign-reel.layers.image'
    assert row['label']


@pytest.mark.parametrize('look', ['clean', 'sepia', 'noir', 'red-black', 'trailer', 'poster', 'poster-rwb'])
def test_each_finish_materializes_and_has_contract(composition, look):
    ident = 'sovereign-reel.finish.' + look
    composition['finish'] = {'component': ident, 'data': {'contrast': 1.1}}
    native = components.materialize(composition)
    assert native['finish'] == {'look': look, 'contrast': 1.1}
    assert components.public_contract(ident)['example']['component'] == ident


@pytest.mark.parametrize('kind,options', [
    ('crossfade', {}), ('fade', {'hold': 0.2, 'color': '#123456'}),
    ('ink', {'ink': '#aabbcc', 'scale': 4, 'edge': 0.05, 'dir': [1, 0]}),
    ('whip', {'angle': 35, 'length': 0.3}), ('zoomflash', {'flash': 0.7, 'center': [0.5, 0.4]}),
    ('startear', {'points': 5, 'rim': 0.03}), ('blinds', {'count': 5, 'vertical': True}),
    ('iris', {'center': [0.5, 0.5], 'rimAlpha': 0.9}),
])
def test_each_transition_materializes_and_has_contract(composition, kind, options):
    ident = 'sovereign-reel.transitions.' + kind
    composition['transitions'][0]['component'] = ident
    composition['transitions'][0]['data'].update(options)
    native = components.materialize(composition)
    assert native['transitions'][0]['type'] == kind
    assert all(native['transitions'][0][key] == value for key, value in options.items())
    assert components.public_contract(ident)['example']['component'] == ident


def test_fade_does_not_accept_division_by_zero(composition):
    composition['transitions'][0]['component'] = 'sovereign-reel.transitions.fade'
    composition['transitions'][0]['data']['hold'] = 1
    with pytest.raises(components.ComponentError):
        components.materialize(composition)


def _make_track(path):
    import math
    import struct
    import wave
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(b''.join(struct.pack('<h', int(10000 * math.sin(2 * math.pi * 440 * i / 8000)))
                                 for i in range(4000)))


@pytest.mark.asyncio
async def test_new_composition_prepares_music_from_library(tmp_path, monkeypatch, composition):
    from types import SimpleNamespace
    from src.core.agente.designs import sovereign_music, sovereign_prepare
    source = tmp_path / 'source.wav'
    _make_track(source)
    assets = tmp_path / 'assets'
    (assets / 'media').mkdir(parents=True)
    for name in ('new-image-a.jpg', 'new-image-b.jpg'):
        (assets / 'media' / name).write_bytes(b'image')
    (assets / 'config.json').write_text('{"scene":"assets/scene.json","audio":null}')
    (tmp_path / 'manifest.json').write_text('{}')
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(sovereign_prepare, 'validate_compilation', lambda *_: None)
    monkeypatch.setattr(sovereign_music.asset_library, 'get_music_entry', lambda _: SimpleNamespace(track_name='Test', artist='Author', license_note='test'))
    monkeypatch.setattr(sovereign_music.asset_library, 'resolve_music_path', lambda _: source)
    async def start_post(_producer, _rec, _root, duration):
        return {'duration': duration}
    monkeypatch.setattr(flow, 'start_post', start_post)
    composition['music'] = {'asset_id': 'track-01'}
    await sovereign_external.deliver_legacy_scene(None, {}, composition)
    import json
    config = json.loads((assets / 'config.json').read_text())
    assert config['music_reference']['asset_id'] == 'track-01'
    assert config['music_reference']['license_note'] == 'test'
    licenses = json.loads((tmp_path / 'licencias.json').read_text())
    assert licenses['medios'][0]['id'] == 'track-01'
    assert licenses['medios'][0]['licencia'] == 'test'
    assert (tmp_path / config['audio']['src']).is_file()
    assert config['audio']['src'].endswith('.mp3')
    scene = json.loads((assets / 'scene.json').read_text())
    assert 'music' not in scene and scene['duration'] == 8


@pytest.mark.asyncio
async def test_music_and_scene_are_rolled_back_on_post_failure(tmp_path, monkeypatch, composition):
    from types import SimpleNamespace
    from src.core.agente.designs import sovereign_music, sovereign_prepare
    source = tmp_path / 'source.wav'
    _make_track(source)
    assets = tmp_path / 'assets'
    (assets / 'media').mkdir(parents=True)
    for name in ('new-image-a.jpg', 'new-image-b.jpg'):
        (assets / 'media' / name).write_bytes(b'image')
    (assets / 'config.json').write_text('{"audio":null}')
    (assets / 'scene.json').write_text('{"previous":true}')
    (tmp_path / 'manifest.json').write_text('{"before":true}')
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(sovereign_prepare, 'validate_compilation', lambda *_: None)
    monkeypatch.setattr(sovereign_music.asset_library, 'get_music_entry', lambda _: SimpleNamespace())
    monkeypatch.setattr(sovereign_music.asset_library, 'resolve_music_path', lambda _: source)
    async def start_post(*_args, **_kwargs):
        (tmp_path / 'manifest.json').write_text('{"after":true}')
        raise RuntimeError('review failed')
    monkeypatch.setattr(flow, 'start_post', start_post)
    composition['music'] = {'asset_id': 'track-01'}
    with pytest.raises(RuntimeError, match='review failed'):
        await sovereign_external.deliver_legacy_scene(None, {}, composition)
    assert (assets / 'scene.json').read_text() == '{"previous":true}'
    assert (assets / 'config.json').read_text() == '{"audio":null}'
    assert (tmp_path / 'manifest.json').read_text() == '{"before":true}'
    assert not list(assets.glob('music-*.mp3'))
    assert not (tmp_path / 'licencias.json').exists()


def test_prepared_music_is_reused(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from src.core.agente.designs import sovereign_music
    source = tmp_path / 'source.wav'
    _make_track(source)
    (tmp_path / 'assets').mkdir()
    monkeypatch.setattr(sovereign_music.asset_library, 'get_music_entry', lambda _: SimpleNamespace())
    monkeypatch.setattr(sovereign_music.asset_library, 'resolve_music_path', lambda _: source)
    first, metadata, created = sovereign_music.prepare(tmp_path, {'asset_id': 'track-01'}, 2)
    second, metadata_again, created_again = sovereign_music.prepare(tmp_path, {'asset_id': 'track-01'}, 2)
    assert created and not created_again and first == second
    assert metadata == metadata_again


def test_missing_music_is_rejected(tmp_path, monkeypatch):
    from src.core.agente.designs import sovereign_music
    from src.config.exceptions import AssetNotFoundError
    def absent(_):
        raise AssetNotFoundError('missing')
    monkeypatch.setattr(sovereign_music.asset_library, 'get_music_entry', absent)
    with pytest.raises(sovereign_music.MusicError, match='no está disponible'):
        sovereign_music.prepare(tmp_path, {'asset_id': 'missing'}, 2)


@pytest.mark.asyncio
async def test_scene_submission_through_existing_api(tmp_path, monkeypatch, composition):
    from httpx import ASGITransport, AsyncClient
    from src.presentation.main import app
    from src.presentation.api.routers import agente
    from src.core.agente.designs import sovereign_prepare

    media = tmp_path / 'assets' / 'media'
    media.mkdir(parents=True)
    for name in ('new-image-a.jpg', 'new-image-b.jpg'):
        (media / name).write_bytes(b'image')
    (tmp_path / 'manifest.json').write_text('{}')
    (tmp_path / 'assets' / 'config.json').write_text('{\"audio\":null}')
    record = {'production_id': 'qa-component', 'origin': 'agente', 'design': 'sovereign-reel',
              'agente_stage': 'escenas', 'agente_wait': 'input'}
    class Producer:
        def get(self, _):
            return record
    producer = Producer()
    monkeypatch.setattr(agente, 'get_producer', lambda: producer)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(sovereign_prepare, 'validate_compilation', lambda *_: None)
    async def start_post(_producer, _record, _root, duration):
        return {'duration': duration}
    monkeypatch.setattr(flow, 'start_post', start_post)
    app.dependency_overrides[agente.require_agent] = lambda: None
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
            # El asistente entrega planes por recetas; una composición cruda se rechaza sin escribir nada.
            response = await client.post('/api/v1/agente/jobs/qa-component/escenas', json=composition)
            assert response.status_code == 422, response.text
            assert response.json()['detail']['campos'][0]['campo'] == 'plan_schema'
            assert not (tmp_path / 'assets' / 'scene.json').exists()
    finally:
        app.dependency_overrides.pop(agente.require_agent, None)


def test_lyrics_are_timed_and_source_and_component_ids_are_preserved(composition):
    composition['lyrics'] = {
        'mode': 'word', 'segments': [
            {'start': 3, 'end': 5, 'text': 'Año 2026 / nuevo día', 'words': [
                {'start': 3, 'end': 3.5, 'word': 'Año'},
                {'start': 3.5, 'end': 4, 'word': '2026'},
                {'start': 4, 'end': 4.5, 'word': '/'},
                {'start': 4.5, 'end': 5, 'word': 'nuevo'},
            ]},
        ], 'style': {'highlight_color': '#ffcc00'},
    }
    native = components.materialize(composition)
    assert native['lyrics'] == composition['lyrics']
    for shot in native['shots']:
        lyric = shot['layers'][-1]
        assert lyric['text'].replace('\n', ' ') == 'Año 2026 / nuevo día'
        assert lyric['endExclusive'] is True
        assert lyric['lyricWords'][0] == {'start': 3, 'end': 3.5, 'offset': 0, 'length': 3}
        assert lyric['lyricWords'][1]['offset'] == 4
        assert lyric['lyricHighlightColor'] == '#ffcc00'
    assert native['shots'][0]['layers'][-1]['t0'] == 3
    assert native['shots'][0]['layers'][-1]['t1'] == 4.5
    assert native['shots'][1]['layers'][-1]['t0'] == 0
    assert native['shots'][1]['layers'][-1]['t1'] == 1.5
    provenance = native['component_provenance']
    assert provenance['schema'] == components.SCHEMA_ID
    assert {'id': 'sovereign-reel.layers.image', 'location': 'shots.0.layers.1'} in provenance['components']
    assert {'id': 'sovereign-reel.transitions.crossfade', 'location': 'transitions.0'} in provenance['components']


@pytest.mark.parametrize('segment,field', [
    ({'start': 0, 'end': 2, 'text': ' hola ', 'words': [{'start': 0, 'end': 3, 'word': 'hola'}]}, 'lyrics.segments[0].words[0]'),
    ({'start': 0, 'end': 2, 'text': 'hola', 'words': [{'start': 0, 'end': 1, 'word': 'otro'}]}, 'lyrics.segments[0].words[0].word'),
    ({'start': 0, 'end': 2, 'text': ' '}, 'lyrics.segments[0].text'),
    ({'start': 0, 'end': 2, 'text': 'x' * 161}, 'lyrics.segments[0].text'),
])
def test_invalid_lyrics_report_precise_field(composition, segment, field):
    composition['lyrics'] = {'mode': 'word', 'segments': [segment]}
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == field


def test_text_safety_is_scoped_to_new_validated_contract(tmp_path, composition):
    from src.core.agente.designs.native_asset_plan import InvalidPlan, plan
    from src.core.agente.designs.sovereign_prepare import validate_compilation
    source = tmp_path / 'image.jpg'
    source.write_bytes(b'image')
    composition['shots'][0]['layers'][2]['data']['text'] = '2026 / 2027'
    composition['lyrics'] = {'mode': 'line', 'segments': [
        {'start': 0.5, 'end': 2, 'text': 'Aquí / allá'},
    ]}
    native = components.materialize(composition)
    templates = Path.cwd() / 'src' / 'templates'
    with pytest.raises(InvalidPlan):
        plan(templates, 'sovereign-reel', native, lambda _: source)
    planned, _ = plan(templates, 'sovereign-reel', native, lambda _: source, allow_plain_text=True)
    validate_compilation(templates, planned)
    assert planned['lyrics']['segments'][0]['text'] == 'Aquí / allá'
    unsafe = copy.deepcopy(native)
    unsafe['assets']['image_a'] = '../outside'
    with pytest.raises(InvalidPlan):
        plan(templates, 'sovereign-reel', unsafe, lambda _: source, allow_plain_text=True)
    unsafe = copy.deepcopy(native)
    unsafe['shots'][0]['layers'][2]['text'] = '<script>'
    with pytest.raises(InvalidPlan):
        plan(templates, 'sovereign-reel', unsafe, lambda _: source, allow_plain_text=True)


def test_music_interval_is_checked_before_preparing(composition):
    composition['music'] = {'asset_id': 'track-01', 'start': 5, 'end': 9}
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'music'
    composition['music'] = {'asset_id': 'track-01', 'volume': 2.1}
    with pytest.raises(components.ComponentError):
        components.materialize(composition)


def test_music_start_end_offset_and_volume_are_applied(tmp_path, monkeypatch):
    import array
    import subprocess
    from types import SimpleNamespace
    from src.core.agente.designs import sovereign_music
    source = tmp_path / 'source.wav'
    _make_track(source)
    (tmp_path / 'assets').mkdir()
    monkeypatch.setattr(sovereign_music.asset_library, 'get_music_entry', lambda _: SimpleNamespace())
    monkeypatch.setattr(sovereign_music.asset_library, 'resolve_music_path', lambda _: source)
    path, metadata, created = sovereign_music.prepare(tmp_path, {
        'asset_id': 'track-01', 'start': 0.4, 'end': 0.7, 'source_offset': 0.1, 'volume': 0.5,
    }, 1)
    assert created and metadata['start'] == 0.4 and metadata['end'] == 0.7
    assert metadata['source_offset'] == 0.1 and metadata['volume'] == 0.5
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', '8000', '-'],
                         capture_output=True, check=True).stdout
    values = array.array('f', raw)
    def peak(a, b):
        return max(abs(x) for x in values[int(a * 8000):int(b * 8000)])
    assert peak(0.05, 0.3) < 0.01
    assert 0.08 < peak(0.45, 0.6) < 0.18
    assert peak(0.8, 0.95) < 0.01


@pytest.mark.asyncio
async def test_resubmitting_without_music_clears_managed_audio(tmp_path, monkeypatch, composition):
    import json
    from src.core.agente.designs import sovereign_prepare
    media = tmp_path / 'assets' / 'media'
    media.mkdir(parents=True)
    for name in ('new-image-a.jpg', 'new-image-b.jpg'):
        (media / name).write_bytes(b'image')
    config = tmp_path / 'assets' / 'config.json'
    config.write_text(json.dumps({'audio': {'src': 'assets/previous.mp3'}, 'music_reference': {'asset_id': 'old'}}))
    licenses = tmp_path / 'licencias.json'
    licenses.write_text(json.dumps({'medios': [{'id': 'old', 'managed_by': 'sovereign_component_music'}, {'id': 'photo'}]}))
    (tmp_path / 'manifest.json').write_text('{}')
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(sovereign_prepare, 'validate_compilation', lambda *_: None)
    async def start_post(*_args, **_kwargs):
        return {'ok': True}
    monkeypatch.setattr(flow, 'start_post', start_post)
    await sovereign_external.deliver_legacy_scene(None, {}, composition)
    saved = json.loads(config.read_text())
    assert saved['audio'] is None and 'music_reference' not in saved
    assert json.loads(licenses.read_text())['medios'] == [{'id': 'photo'}]


def _image_bytes(alpha):
    import io
    from PIL import Image
    image = Image.new('RGBA', (400, 400), (220, 35, 50, 255))
    if alpha:
        for y in range(100):
            for x in range(100):
                image.putpixel((x, y), (220, 35, 50, 0))
    out = io.BytesIO()
    image.save(out, 'PNG')
    return out.getvalue()


@pytest.mark.asyncio
async def test_sovereign_media_preserves_transparency_and_license(tmp_path, monkeypatch, composition):
    import json
    from PIL import Image
    from src.core.agente.designs import sovereign_prepare
    rec = {'production_id': 'qa-alpha', 'design': 'sovereign-reel',
           'agente_recetas_vistas': list(range(1, sovereign_external.recipe_pages() + 1))}
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(flow, '_download', lambda _url: _image_bytes(True))
    row = {'id': 'new-image-a', 'url': 'https://example.com/image.png?secret=removed',
           'muestra': 'Image', 'licencia': 'CC0', 'credito': 'Author'}
    result = await flow.deliver_media(None, rec, [row], finalize=False)
    assert result['guardadas'] == ['new-image-a']
    directory = tmp_path / 'assets' / 'media'
    assert Image.open(directory / 'new-image-a.jpg').mode == 'RGB'
    png = Image.open(directory / 'new-image-a.rgba.png')
    assert png.mode == 'RGBA' and png.getpixel((0, 0))[3] == 0 and png.getpixel((200, 200))[3] == 255
    record = json.loads((tmp_path / 'licencias.json').read_text())['medios'][0]
    assert record['archivo_alfa'] == 'assets/media/new-image-a.rgba.png'
    assert record['licencia'] == 'CC0' and '?' not in record['url']
    (directory / 'new-image-b.jpg').write_bytes(b'image')
    (tmp_path / 'manifest.json').write_text('{}')
    (tmp_path / 'assets' / 'config.json').write_text('{"audio":null}')
    monkeypatch.setattr(sovereign_prepare, 'validate_compilation', lambda *_: None)
    async def start_post(*_args, **_kwargs):
        return {'ok': True}
    monkeypatch.setattr(flow, 'start_post', start_post)
    await sovereign_external.deliver_legacy_scene(None, rec, composition)
    scene = json.loads((tmp_path / 'assets' / 'scene.json').read_text())
    assert scene['assets']['image_a'] == 'media/new-image-a.rgba.png'
    # Existing native scenes still point at the same JPEG as before.
    await sovereign_external.deliver_legacy_scene(None, rec, components.materialize(composition))
    scene = json.loads((tmp_path / 'assets' / 'scene.json').read_text())
    assert scene['assets']['image_a'] == 'media/new-image-a.jpg'
    # Replacing this ID with an opaque image must not reuse stale alpha.
    monkeypatch.setattr(flow, '_download', lambda _url: _image_bytes(False))
    await flow.deliver_media(None, rec, [row], finalize=False)
    assert not (directory / 'new-image-a.rgba.png').exists()
    record = json.loads((tmp_path / 'licencias.json').read_text())['medios'][0]
    assert 'archivo_alfa' not in record


@pytest.mark.asyncio
async def test_alpha_staging_failure_preserves_existing_media(tmp_path):
    from src.core.agente.designs import sovereign_image
    dest = tmp_path / 'photo.jpg'
    alpha = tmp_path / 'photo.rgba.png'
    dest.write_bytes(b'previous jpeg')
    alpha.write_bytes(b'previous alpha')
    with pytest.raises(Exception):
        await sovereign_image.save(b'not an image', dest)
    assert dest.read_bytes() == b'previous jpeg'
    assert alpha.read_bytes() == b'previous alpha'
    assert not list(tmp_path.glob('.sovereign-image-*'))


def _make_clip(path):
    import subprocess
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    'testsrc=size=400x400:rate=10:duration=4', '-an', '-c:v', 'libx264',
                    '-pix_fmt', 'yuv420p', '-threads', '1', str(path)], check=True, capture_output=True)


def _with_video(composition):
    composition['clips'] = {'clip_a': 'new-clip-a'}
    composition['shots'][0]['layers'].append({'component': 'sovereign-reel.layers.video', 'data': {
        'asset': 'clip_a', 'source_in': 0.5, 'source_out': 2.5, 't0': 1, 't1': 3,
        'fit': 'contain', 'audio': 'mute',
    }})
    return composition


def test_video_component_materializes_timing_and_validates_references(composition):
    _with_video(composition)
    native = components.materialize(composition)
    assert native['video_assets'] == ['clip_a']
    assert native['assets']['clip_a'] == 'new-clip-a'
    assert native['shots'][0]['layers'][-1] == {'type': 'image', 'asset': 'clip_a',
        't0': 1, 't1': 3, 'fit': 'contain', 'video': {'source_in': 0.5, 'source_out': 2.5}, 'endExclusive': True}
    invalid = copy.deepcopy(composition)
    invalid['shots'][0]['layers'][-1]['data']['source_out'] = 1.5
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(invalid)
    assert caught.value.field == 'shots[0].layers[3].data.source_out'
    invalid = copy.deepcopy(composition)
    invalid['clips']['image_a'] = 'other-clip'
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(invalid)
    assert caught.value.field == 'clips'
    invalid = copy.deepcopy(composition)
    invalid['shots'][0]['layers'][-1]['data']['audio'] = 'keep'
    with pytest.raises(components.ComponentError):
        components.materialize(invalid)


@pytest.mark.asyncio
async def test_real_video_is_validated_before_scene_is_saved(tmp_path, monkeypatch, composition):
    import json
    root = tmp_path
    media = root / 'assets/media'
    media.mkdir(parents=True)
    for name in ('new-image-a.jpg', 'new-image-b.jpg'):
        (media / name).write_bytes(b'image')
    _make_clip(media / 'new-clip-a.mp4')
    (root / 'assets/config.json').write_text('{"audio":null}')
    (root / 'manifest.json').write_text('{}')
    monkeypatch.setattr(flow, 'root_of', lambda *_: root)
    async def start_post(*_args, **_kwargs):
        return {'ok': True}
    monkeypatch.setattr(flow, 'start_post', start_post)
    _with_video(composition)
    assert (await sovereign_external.deliver_legacy_scene(None, {}, composition))['ok']
    scene_path = root / 'assets/scene.json'
    saved = scene_path.read_bytes()
    scene = json.loads(saved)
    assert scene['assets']['clip_a'] == 'media/new-clip-a.mp4'
    assert scene['shots'][0]['layers'][-1]['video']['source_out'] == 2.5
    composition['shots'][0]['layers'][-1]['data']['source_out'] = 5
    with pytest.raises(flow.StageError) as caught:
        await sovereign_external.deliver_legacy_scene(None, {}, composition)
    assert caught.value.fields[0]['campo'] == 'shots[0].layers[3].data.source_out'
    assert scene_path.read_bytes() == saved
    (media / 'new-clip-a.mp4').unlink()
    with pytest.raises(flow.StageError):
        await sovereign_external.deliver_legacy_scene(None, {}, composition)
    assert scene_path.read_bytes() == saved


def test_image_variants_and_multiline_title_use_new_project_data(composition):
    from src.core.agente.designs.native_asset_plan import plan
    from src.core.agente.designs.sovereign_prepare import validate_compilation
    composition['shots'][0]['layers'] += [
        {'component': 'sovereign-reel.layers.image-portrait', 'data': {'asset': 'image_a', 'mask': {'soft': 0.3}}},
        {'component': 'sovereign-reel.layers.image-ink', 'data': {'asset': 'image_b', 'reveal_duration': 1.1,
                                                                  'ink': {'color': '#0044aa'}}},
        {'component': 'sovereign-reel.layers.text-title', 'data': {'id': 'new-title', 't0': 0.2,
            'stagger': 0.4, 'lines': [{'text': 'NUEVO TÍTULO'}, {'text': 'Otra historia', 'color': '#ffcc00'}]}},
    ]
    native = components.materialize(composition)
    portrait, ink, title_a, title_b = native['shots'][0]['layers'][-4:]
    assert portrait['type'] == 'image' and portrait['sat'] == 0 and portrait['mask']['soft'] == 0.3
    assert portrait['mask']['rx'] == 0.55
    assert ink['type'] == 'image' and ink['ink']['color'] == '#0044aa'
    assert ink['anim'][-1]['t'] == 1.1 and ink['anim'][-1]['reveal'] == 1
    assert title_a['id'] == 'new-title-1' and title_b['id'] == 'new-title-2'
    assert title_a['text'] == 'NUEVO TÍTULO' and title_b['text'] == 'Otra historia'
    assert title_a['t0'] == 0.2 and title_b['t0'] == pytest.approx(0.6)
    assert all(components.public_contract(name) for name in ('layers.image-portrait', 'layers.image-ink', 'layers.text-title'))
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as directory:
        source = Path(directory) / 'example.jpg'
        source.write_bytes(b'image')
        scene, _ = plan(Path.cwd() / 'src/templates', 'sovereign-reel', native, lambda _: source,
                        allow_plain_text=True)
        validate_compilation(Path.cwd() / 'src/templates', scene)


def test_variant_timings_and_missing_images_are_rejected(composition):
    composition['shots'][0]['layers'].append({'component': 'sovereign-reel.layers.image-ink',
                                              'data': {'asset': 'image_a', 'reveal_duration': 10}})
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'shots[0].layers[3].data.reveal_duration'
    composition['shots'][0]['layers'][-1] = {'component': 'sovereign-reel.layers.image-portrait',
                                              'data': {'asset': 'missing'}}
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'shots[0].layers[3].data.asset'
    composition['shots'][0]['layers'][-1] = {'component': 'sovereign-reel.layers.text-title',
        'data': {'t0': 4, 'stagger': 1, 'lines': [{'text': 'Uno'}, {'text': 'Dos'}]}}
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'shots[0].layers[3].data.stagger'


@pytest.mark.parametrize('kind,options,expected', [
    ('cover-pillar', {'color': '#112233'}, 'pillar'),
    ('cover-cloth', {'color': '#334499'}, 'flag'),
    ('cover-flag', {'cloth': {'stripes': ['#123456', '#f0f0f0']}}, 'flag'),
    ('cover-waves', {'asset': 'image_a'}, 'image'),
])
def test_cover_transitions_have_declared_sources_and_safe_switch(composition, kind, options, expected):
    from src.core.agente.designs.native_asset_plan import plan
    from src.core.agente.designs.sovereign_prepare import validate_compilation
    from tempfile import TemporaryDirectory
    composition['transitions'][0]['component'] = 'sovereign-reel.transitions.' + kind
    composition['transitions'][0]['data'].update(options, switch=0.4, direction='reverse')
    native = components.materialize(composition)
    transition = native['transitions'][0]
    assert transition['type'] == 'cover' and transition['switch'] == 0.4
    assert transition['layers'][0]['type'] == expected
    assert transition['layers'][0]['anim'][1]['t'] == pytest.approx(0.4)
    contract = components.public_contract('transitions.' + kind)
    assert contract['id'] == 'sovereign-reel.transitions.' + kind
    assert contract['example']['component'] == contract['id']
    with TemporaryDirectory() as directory:
        source = Path(directory) / 'example.jpg'
        source.write_bytes(b'image')
        scene, _ = plan(Path.cwd() / 'src/templates', 'sovereign-reel', native, lambda _: source,
                        allow_plain_text=True)
        validate_compilation(Path.cwd() / 'src/templates', scene)


def test_flag_and_pillar_accept_neutral_custom_data(composition):
    composition['shots'][0]['layers'] += [
        {'component': 'sovereign-reel.layers.pillar', 'data': {'color': '#112233', 'w': 2}},
        {'component': 'sovereign-reel.layers.flag', 'data': {'w': 4, 'cloth': {
            'stripes': ['#0044bb', '#ffffff'], 'canton': {'color': '#112244', 'stars': {'rows': 3, 'cols': 4}}}}},
    ]
    native = components.materialize(composition)
    assert native['shots'][0]['layers'][-2]['type'] == 'pillar'
    flag = native['shots'][0]['layers'][-1]
    assert flag['type'] == 'flag' and flag['cloth']['canton']['stars']['cols'] == 4
    invalid = copy.deepcopy(composition)
    invalid['shots'][0]['layers'][-1]['data']['cloth']['ratio'] = 0.001
    with pytest.raises(components.ComponentError):
        components.materialize(invalid)
    composition['transitions'][0]['component'] = 'sovereign-reel.transitions.cover-waves'
    composition['transitions'][0]['data']['asset'] = 'missing'
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'transitions[0].data.asset'


def test_reusable_frames_portals_and_cameras_compile(composition, tmp_path):
    from src.core.agente.designs.native_asset_plan import plan
    from src.core.agente.designs.sovereign_prepare import validate_compilation
    first = composition['shots'][0]
    first['layers'][1]['data']['id'] = 'frame-image'
    first['layers'] += [
        {'component': 'sovereign-reel.layers.quad', 'data': {'asset': 'image_a',
            'corners': [[-3, -2], [3, -2], [3, 2], [-3, 2]]}},
        {'component': 'sovereign-reel.layers.quad-frame', 'data': {'asset': 'image_b',
            'parent': 'frame-image', 'rel': [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]}},
        {'component': 'sovereign-reel.layers.portal', 'data': {'shot': 'b', 't0': 3.5, 't1': 4.5, 'w': 3, 'h': 2}},
    ]
    first['camera_components'] = [
        {'component': 'sovereign-reel.camera.parallax', 'data': {'keys': [{'t': 0, 'x': 0}, {'t': 2, 'x': 1}]}},
        {'component': 'sovereign-reel.camera.shake', 'data': {'events': [{'at': 2, 'amp': 0.1, 'dur': 0.3}]}},
    ]
    native = components.materialize(composition)
    assert [layer['type'] for layer in native['shots'][0]['layers'][-3:]] == ['quad', 'quad', 'portal']
    assert native['shots'][0]['camera']['keys'][1]['x'] == 1
    assert native['shots'][0]['camera']['shake'][0]['amp'] == 0.1
    assert any(item['id'] == 'sovereign-reel.camera.shake' for item in native['component_provenance']['components'])
    source = tmp_path / 'image.jpg'
    source.write_bytes(b'image')
    planned, _ = plan(Path.cwd() / 'src/templates', 'sovereign-reel', native, lambda _: source, allow_plain_text=True)
    validate_compilation(Path.cwd() / 'src/templates', planned)


def test_quad_and_parent_relationships_are_checked(composition):
    first = composition['shots'][0]
    first['layers'].append({'component': 'sovereign-reel.layers.quad', 'data': {'asset': 'image_a',
        'corners': [[0, 0], [1, 1], [0, 1], [1, 0]]}})
    with pytest.raises(components.ComponentError, match='cuadrilátero'):
        components.materialize(composition)
    first['layers'][-1] = {'component': 'sovereign-reel.layers.quad-frame', 'data': {'asset': 'image_a',
        'parent': 'missing', 'rel': [[0, 0], [1, 0], [1, 1], [0, 1]]}}
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'shots[0].layers[3].data.parent'


def test_portals_reject_cycles_missing_sources_and_video_sources(composition):
    first, second = composition['shots']
    first['layers'].append({'component': 'sovereign-reel.layers.portal',
                            'data': {'shot': 'b', 't0': 3.5, 't1': 4.5}})
    second['layers'].append({'component': 'sovereign-reel.layers.portal',
                             'data': {'shot': 'a', 't0': 0, 't1': 1}})
    with pytest.raises(components.ComponentError, match='ciclos'):
        components.materialize(composition)
    second['layers'].pop()
    first['layers'][-1]['data']['shot'] = 'missing'
    with pytest.raises(components.ComponentError, match='no existe'):
        components.materialize(composition)
    first['layers'].pop()
    _with_video(composition)
    second['layers'].append({'component': 'sovereign-reel.layers.portal',
                             'data': {'shot': 'a', 't0': 0, 't1': 1}})
    with pytest.raises(components.ComponentError, match='clips de video'):
        components.materialize(composition)


def test_camera_component_times_are_bounded(composition):
    composition['shots'][0]['camera_components'] = [
        {'component': 'sovereign-reel.camera.shake', 'data': {'events': [{'at': 4.4, 'amp': 0.2, 'dur': 0.5}]}}
    ]
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'shots[0].camera_components[0].data.events'
    composition['shots'][0]['camera_components'] = [
        {'component': 'sovereign-reel.camera.parallax', 'data': {'keys': [{'t': 2}, {'t': 1}]}}
    ]
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'shots[0].camera_components[0].data.keys'


def test_valid_component_is_rejected_when_used_in_wrong_location(composition):
    composition['shots'][0]['layers'][0] = {'component': 'sovereign-reel.finish.clean', 'data': {}}
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(composition)
    assert caught.value.field == 'shots[0].layers[0].component'


def test_every_public_example_satisfies_its_advertised_schema():
    from jsonschema import Draft202012Validator
    for ident in components.CONTRACTS:
        contract = components.public_contract(ident)
        Draft202012Validator(contract['data_schema']).validate(contract['example']['data'])


# ---------------------------------------------------------------- componentes del frente (sovereign-oriente)
import json as _json

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures/sovereign/oriente-components.json'


def _front():
    prefix = components.PREFIX
    return {
        'component_schema': components.SCHEMA_ID, 'engine': 'sovereign', 'duration': 6,
        'assets': {'bomber': 'bomber-a', 'statue': 'statue-a', 'token': 'token-a', 'view': 'view-a'},
        'finish': {'component': prefix + 'finish.cortometraje', 'data': {'gate': 0.45, 'leak': 0.12}},
        'shots': [
            {'id': 'a', 't0': 0, 't1': 3.3, 'camera': {'keys': [{'t': 0, 'zoom': 4}, {'t': 3, 'zoom': 1}], 'shake': [{'at': 0.3, 'amp': 0.1, 'dur': 0.3}]},
             'finish': {'warmth': 0.3}, 'drift': {'x': 0.04},
             'layers': [
                 {'component': prefix + 'layers.lens', 'data': {'shot': 'b', 'time': 'local', 'lenses': [{'x': -2.5, 'y': -1, 'r': 1.4}]}},
                 {'component': prefix + 'layers.extrude', 'data': {'text': '大東亞新秩序', 'font': 'SovereignCJK', 'h': 2.2,
                                                                  'anim': [{'t': 0, 'o': 0, 's': 1.2}, {'t': 0.4, 'o': 1, 's': 1}],
                                                                  'portrait': {'h': 1.3}}},
                 {'component': prefix + 'layers.squadron', 'data': {'asset': 'bomber', 'groups': [{'from': [9, -2], 'to': [-4, -3], 'dur': 2}]}},
                 {'component': prefix + 'layers.bombs', 'data': {'emitters': [{'from': [9, -2], 'to': [-4, -3], 'dur': 2, 'at': 0.4}]}},
             ]},
            {'id': 'b', 't0': 3, 't1': 6, 'layers': [
                {'component': prefix + 'layers.crumble', 'data': {'asset': 'statue', 'fit': 'rect', 'h': 8, 'region': [0, 0, 1, 0.8], 'at': 1}},
                {'component': prefix + 'layers.flames', 'data': {'sources': [[0, 1, 2, 3]]}},
                {'component': prefix + 'layers.water', 'data': {'y': 3, 'h': 3}},
                {'component': prefix + 'layers.mapboard', 'data': {'bbox': [[104, 36], [144, 55]],
                                                                   'tokens': [{'asset': 'token', 'at': [125.3, 43.9]}]}},
            ]},
        ],
        'transitions': [
            {'component': prefix + 'transitions.crossfade', 'data': {'from': None, 'to': 'a', 't0': 0, 't1': 0.4, 'color': '#000000'}},
            {'component': prefix + 'transitions.glitch', 'data': {'from': 'a', 'to': 'b', 't0': 3, 't1': 3.3, 'ease': 'linear'}},
        ],
    }


def test_front_components_materialize():
    native = components.materialize(_front())
    a, b = native['shots']
    assert [layer['type'] for layer in a['layers']] == ['lens', 'extrude', 'squadron', 'bombs']
    assert [layer['type'] for layer in b['layers']] == ['crumble', 'flames', 'water', 'mapboard']
    assert a['layers'][1]['portrait'] == {'h': 1.3} and a['finish'] == {'warmth': 0.3}
    assert native['finish'] == {'look': 'cortometraje', 'gate': 0.45, 'leak': 0.12}
    assert native['transitions'][0]['from'] is None and native['transitions'][1]['type'] == 'glitch'


@pytest.mark.parametrize('mutation,field', [
    (lambda x: x['shots'][0]['layers'][2]['data'].update(asset='absent'), 'shots[0].layers[2].data.asset'),
    (lambda x: x['shots'][1]['layers'][3]['data']['tokens'][0].update(asset='absent'), 'shots[1].layers[3].data.tokens[0].asset'),
    (lambda x: x['shots'][0]['layers'][0]['data'].update(asset='view'), 'shots[0].layers[0].data'),
    (lambda x: x['shots'][0]['layers'][0]['data'].update(shot='a'), 'shots[0].layers[0].data.shot'),
    (lambda x: x['shots'][0]['layers'][0]['data'].update(shot='absent'), 'shots[0].layers[0].data.shot'),
    (lambda x: x['shots'][0]['layers'][0]['data'].update(time='global'), 'shots[0].layers[0].data.shot'),
    (lambda x: x['shots'][0]['layers'][1]['data']['anim'].reverse(), 'shots[0].layers[1].data.anim'),
    (lambda x: x['shots'][0]['layers'][1]['data']['anim'][1].update(t=9), 'shots[0].layers[1].data.anim'),
    (lambda x: x['shots'][0]['layers'][1]['data'].update(font='Arial'), 'shots[0].layers[1].data.font'),
    (lambda x: x['transitions'][0]['data'].update(to=None), 'transitions[0].data'),
])
def test_front_components_report_location(mutation, field):
    scene = _front()
    mutation(scene)
    with pytest.raises(components.ComponentError) as caught:
        components.materialize(scene)
    assert caught.value.field == field


def test_front_contracts_are_public():
    for name in ('layers.extrude', 'layers.flames', 'layers.bombs', 'layers.water', 'layers.lens', 'layers.crumble',
                 'layers.mapboard', 'layers.squadron', 'layers.sunburst', 'transitions.glitch', 'transitions.cut', 'finish.cortometraje'):
        contract = components.public_contract(components.PREFIX + name)
        assert contract and contract['id'] == components.PREFIX + name
        assert not list(__import__('jsonschema').Draft202012Validator(contract['data_schema']).iter_errors(contract['example']['data']))


def test_full_reference_video_is_expressible():
    """El video sovereign-oriente completo (25 planos, 27 transiciones) entra por el contrato de componentes."""
    native = components.materialize(_json.loads(FIXTURE.read_text(encoding='utf-8')))
    assert len(native['shots']) == 25 and len(native['transitions']) == 27
    types = {layer['type'] for shot in native['shots'] for layer in shot['layers']}
    assert {'extrude', 'flames', 'bombs', 'water', 'lens', 'crumble', 'mapboard', 'squadron'} <= types
    assert {t['type'] for t in native['transitions']} >= {'glitch', 'cut', 'cover', 'whip', 'zoomflash'}


def test_chroma_pieces_get_alpha_on_ingest(tmp_path):
    """Las piezas generadas sobre verde #00FF00 se recortan al entrar por la etapa de medios."""
    import io
    from PIL import Image, ImageDraw
    from src.core.agente.designs import sovereign_image
    green = Image.new('RGB', (600, 500), (0, 255, 0))
    ImageDraw.Draw(green).ellipse((150, 100, 450, 400), fill=(180, 40, 30))
    plain = Image.new('RGB', (600, 500), (120, 140, 90))
    assert sovereign_image.is_chroma(green) and not sovereign_image.is_chroma(plain)
    buf = io.BytesIO(); green.save(buf, 'PNG')
    assert sovereign_image._stage(buf.getvalue(), tmp_path) is True
    keyed = Image.open(tmp_path / 'image.png')
    assert keyed.getpixel((5, 5))[3] == 0 and keyed.getpixel((300, 250))[3] == 255
    buf = io.BytesIO(); plain.save(buf, 'PNG')
    assert sovereign_image._stage(buf.getvalue(), tmp_path / '..' / tmp_path.name) is False


def test_full_reference_video_passes_native_scene_schema():
    """El esquema nativo (preflight antes de compilar) acepta todas las capas y transiciones del contrato."""
    from src.core.agente.designs.native_scene_preflight import validate
    native = components.materialize(_json.loads(FIXTURE.read_text(encoding="utf-8")))
    for alias in native["assets"]:
        native["assets"][alias] = f"media/{alias}.png"
    result = validate(Path.cwd() / "src/templates", "sovereign-reel", native)
    assert result["valid"], result

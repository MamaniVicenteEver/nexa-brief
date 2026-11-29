import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from src.core.agente import flow


@pytest.mark.asyncio
async def test_image_limit_applies_across_calls_and_sources_drop_query_tokens(monkeypatch, tmp_path):
    media = tmp_path / 'assets/media'
    media.mkdir(parents=True)
    (media / 'existing.jpg').write_bytes(b'old')
    policy = SimpleNamespace(media_limits=lambda: {'imagenes_min': 1, 'imagenes_max': 2, 'imagenes_por_llamada': 12})
    monkeypatch.setattr(flow, 'adapter', lambda _rec: policy)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(flow, '_download', lambda _url: b'image')
    async def save(data, dest): dest.write_bytes(data)
    monkeypatch.setattr(flow, '_save_image_atomically', save)
    producer = SimpleNamespace(_update=AsyncMock())
    rows = [{'id': ident, 'url': 'https://example.com/p.jpg?token=secret', 'muestra': 'Una imagen',
             'licencia': 'Libre', 'credito': 'Autor'} for ident in ('new-one', 'new-two')]
    result = await flow.deliver_media(producer, {'production_id': 'job'}, rows, finalize=False)
    assert result['guardadas'] == ['new-one']
    assert result['rechazadas'][0]['campo'] == 'imagenes[1]'
    assert result['total_imagenes'] == 2
    credits = (media / 'CREDITS.md').read_text()
    licenses = json.loads((tmp_path / 'licencias.json').read_text())
    assert 'secret' not in credits and 'secret' not in str(licenses)
    assert licenses['medios'][0]['url'] == 'https://example.com/p.jpg'


@pytest.mark.asyncio
async def test_simultaneous_deliveries_cannot_exceed_image_limit(monkeypatch, tmp_path):
    import asyncio
    policy = SimpleNamespace(media_limits=lambda: {'imagenes_min': 1, 'imagenes_max': 1, 'imagenes_por_llamada': 12})
    monkeypatch.setattr(flow, 'adapter', lambda _rec: policy)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(flow, '_download', lambda _url: b'image')
    async def save(data, dest):
        await asyncio.sleep(0.02)
        dest.write_bytes(data)
    monkeypatch.setattr(flow, '_save_image_atomically', save)
    producer = SimpleNamespace(_update=AsyncMock())
    def item(ident):
        return {'id': ident, 'url': 'https://example.com/p.jpg', 'muestra': 'Una imagen',
                'licencia': 'Libre', 'credito': 'Autor'}
    rec = {'production_id': 'parallel-limit-test'}
    results = await asyncio.gather(
        flow.deliver_media(producer, rec, [item('first')], finalize=False),
        flow.deliver_media(producer, rec, [item('second')], finalize=False), return_exceptions=True)
    assert sum(isinstance(value, flow.StageError) for value in results) == 1
    assert len(list((tmp_path / 'assets/media').glob('*.jpg'))) == 1


@pytest.mark.asyncio
async def test_research_rejects_extra_sources_without_silent_truncation(monkeypatch, tmp_path):
    module = SimpleNamespace(research_limits=lambda: {'markdown_min_chars': 1, 'markdown_max_chars': 100,
                                                        'fuentes_min': 1, 'fuentes_max': 2})
    monkeypatch.setattr(flow, 'adapter', lambda _rec: module)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    sources = [{'titulo': f'Fuente {i}', 'url': f'https://example.com/{i}'} for i in range(3)]
    with pytest.raises(flow.StageError) as error:
        rec = {'production_id': 'job', 'agente_stage': 'investigacion', 'agente_wait': 'input'}
        await flow.deliver_research(SimpleNamespace(_update=AsyncMock(), get=lambda _: rec), rec, 'hechos', sources)
    assert any(field['campo'] == 'fuentes' for field in error.value.fields)
    assert not (tmp_path / 'research.json').exists()

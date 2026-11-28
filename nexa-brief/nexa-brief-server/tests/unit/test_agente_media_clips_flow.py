import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from src.core.agente import flow, clip_media
from src.core.agente.flow import StageError

class Producer:
    def __init__(self, base): self.base = base; self.updates = []
    def _root(self, rec): return self.base
    async def _update(self, pid, **kw): self.updates.append(kw)

@pytest.fixture
def setup(tmp_path, monkeypatch):
    root = tmp_path / 'v'
    root.mkdir()
    producer = Producer(tmp_path)
    rec = {'video_id': 'v', 'production_id': 'p'}
    monkeypatch.setattr(flow, 'adapter', lambda rec: SimpleNamespace(media_limits=lambda: {'imagenes_min': 4, 'imagenes_por_llamada': 12, 'clips_max': 2, 'clips_por_llamada': 12}))
    async def prepare(url, target): target.write_bytes(b'clip')
    monkeypatch.setattr(clip_media, 'prepare', prepare)
    return root, producer, rec


def clip(id='clip-1'):
    return {'id': id, 'url': 'https://videos.pexels.com/test?signature=secret', 'muestra': 'una persona en oficina', 'licencia': 'uso libre', 'credito': 'Autor'}


def test_clips_are_recorded_and_signed_urls_are_not_exposed(setup):
    root, producer, rec = setup
    result = asyncio.run(flow.deliver_media(producer, rec, [], [clip()]))
    assert result['clips_guardados'] == ['clip-1']
    assert result['etapa'] == 'medios'
    assert (root / 'assets/media/clip-1.mp4').read_bytes() == b'clip'
    records = json.loads((root / 'licencias.json').read_text())['medios']
    assert records[0]['archivo'].endswith('clip-1.mp4')
    assert 'signature=' not in records[0]['url']
    assert 'signature=' not in (root / 'assets/media/CREDITS.md').read_text()


def test_clip_cannot_override_image_or_exceed_maximum(setup):
    root, producer, rec = setup
    media = root / 'assets/media'
    media.mkdir(parents=True)
    (media / 'clip-1.jpg').write_bytes(b'image')
    with pytest.raises(StageError):
        asyncio.run(flow.deliver_media(producer, rec, [], [clip()]))
    (media / 'clip-2.mp4').write_bytes(b'x')
    (media / 'clip-3.mp4').write_bytes(b'x')
    with pytest.raises(StageError):
        asyncio.run(flow.deliver_media(producer, rec, [], [clip('clip-4')]))

import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from src.core.agente import clip_media


def test_allowed_hosts_must_resolve_to_public_addresses():
    with patch.object(clip_media.socket, 'getaddrinfo', return_value=[(0, 0, 0, '', ('8.8.8.8', 443))]):
        assert clip_media.permitted('https://videos.pexels.com/a.mp4')
        assert clip_media.permitted('https://cdn.pixabay.com/video/a.mp4')
        assert not clip_media.permitted('https://pixabay.com.evil.test/a.mp4')
        assert not clip_media.permitted('https://u:p@videos.pexels.com/a.mp4')
    with patch.object(clip_media.socket, 'getaddrinfo', return_value=[(0, 0, 0, '', ('127.0.0.1', 443))]):
        assert not clip_media.permitted('https://videos.pexels.com/a.mp4')


def test_reject_redirect_outside_allowlist(tmp_path, monkeypatch):
    monkeypatch.setattr(clip_media, 'permitted', lambda url: url.startswith('https://videos.pexels.com/'))
    transport = httpx.MockTransport(lambda req: httpx.Response(302, headers={'location': 'http://127.0.0.1/private'}))
    with pytest.raises(ValueError):
        asyncio.run(clip_media.download('https://videos.pexels.com/test', tmp_path / 'raw', transport=transport))
    assert not (tmp_path / 'raw').exists()


def test_rejects_overlarge_clip_without_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(clip_media, 'permitted', lambda url: True)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, headers={'content-length': str(clip_media.MAX_BYTES + 1)}))
    with pytest.raises(ValueError):
        asyncio.run(clip_media.download('https://videos.pexels.com/test', tmp_path / 'raw', transport=transport))
    assert not (tmp_path / 'raw').exists()


def test_valid_clip_is_prepared_in_isolation_and_committed_only_after_success(tmp_path, monkeypatch):
    async def download(url, path, **kwargs):
        path.write_bytes(b'\x00\x00\x00\x18ftypmp42')
    async def command(argv, timeout):
        if argv[0] == 'ffprobe':
            return json.dumps({'streams': [{'width': 1920, 'height': 1080, 'r_frame_rate':'30/1'}], 'format': {'duration': 15}}).encode()
        Path(argv[-1]).write_bytes(b'prepared')
        assert '-g' in argv and argv[argv.index('-g') + 1] == '6'
        return b''
    from contextlib import asynccontextmanager
    @asynccontextmanager
    async def slot():
        yield
    monkeypatch.setattr(clip_media, 'download', download)
    monkeypatch.setattr(clip_media, '_command', command)
    monkeypatch.setattr(clip_media, 'preparation_slot', slot)
    target = tmp_path / 'clip.mp4'
    asyncio.run(clip_media.prepare('https://videos.pexels.com/test', target))
    assert target.read_bytes() == b'prepared'


def test_heavy_preparation_lease_is_released_on_failure(monkeypatch):
    from src.core import task_ownership
    from src.core.explainer import runtime
    states = []
    class Lease:
        def __init__(self, *args): states.append('create')
        def acquire(self): states.append('acquire'); return True
        def release(self): states.append('release')
    monkeypatch.setattr(task_ownership, 'TaskLease', Lease)
    monkeypatch.setattr(runtime, 'available_memory_mib', lambda: 100000)
    async def run():
        async with clip_media.preparation_slot():
            raise RuntimeError('falló')
    with pytest.raises(RuntimeError):
        asyncio.run(run())
    assert states == ['create', 'acquire', 'release']

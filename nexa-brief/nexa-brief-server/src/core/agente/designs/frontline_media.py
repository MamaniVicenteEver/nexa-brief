"""Medios de Frontline: recortes con alfa, clips de archivo con punto de entrada y pulsos de música.

Lo que antes se hacía a mano para un episodio (recortar figuras, cortar un
fragmento de una película de archivo, quitar bandas negras, medir los golpes
de la música) queda aquí como pasos del servidor que el flujo MCP llama.
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import ipaddress
import json
import os
import re
import socket
import tempfile
from fractions import Fraction
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

from src.core.agente import clip_media

IMAGE_SUFFIXES = ('.jpg', '.png')
CUTOUT_PREFIX = 'cut-'
CLIP_PREFIX = 'vid-'
# Bancos de stock ya admitidos más archivos públicos con licencias por archivo.
CLIP_HOSTS = (*clip_media.HOSTS, 'upload.wikimedia.org', 'archive.org')
MAX_SOURCE_BYTES = 900 * 1024 * 1024
MAX_SOURCE_SECONDS = 4 * 3600
MAX_WINDOW = 20.0
MIN_WINDOW = 0.5
INDEX = 'work/media-index.json'


class MediaError(ValueError):
    """Mensaje que se puede devolver al cliente sin datos internos."""


# ── imágenes ────────────────────────────────────────────────────────────────

def _transparent(image) -> bool:
    if image.mode not in ('RGBA', 'LA', 'PA') and not (image.mode == 'P' and 'transparency' in image.info):
        return False
    alpha = image.convert('RGBA').getchannel('A')
    clear = sum(alpha.histogram()[:16])
    return clear >= 0.03 * image.width * image.height


def _remove_background(image):
    try:
        from rembg import remove
    except ImportError as exc:
        raise MediaError('cut- IDs need a PNG or WebP with a transparent background') from exc
    return remove(image.convert('RGB')).convert('RGBA')


def _encode(data: bytes, mid: str) -> tuple[bytes, str, dict]:
    from PIL import Image
    image = Image.open(io.BytesIO(data))
    if image.width * image.height > 80_000_000:
        raise MediaError('image is too large')
    image.load()
    if mid.startswith(CUTOUT_PREFIX):
        if not _transparent(image):
            image = _remove_background(image)
        image = image.convert('RGBA')
        if image.getchannel('A').getbbox() is None:
            raise MediaError('the cutout is empty')
        image.thumbnail((2048, 2048))
        if max(image.size) < 300:
            raise MediaError('cutout is too small (minimum 300 px on the long side)')
        out, suffix, fmt, options = io.BytesIO(), '.png', 'PNG', {'optimize': True}
    else:
        image = image.convert('RGB')
        image.thumbnail((2400, 2400))
        if min(image.size) < 400:
            raise MediaError('image is too small (minimum 400 px per side)')
        out, suffix, fmt, options = io.BytesIO(), '.jpg', 'JPEG', {'quality': 88}
    image.save(out, fmt, **options)
    return out.getvalue(), suffix, {'kind': 'cutout' if suffix == '.png' else 'image',
                                    'size': list(image.size), 'alpha': suffix == '.png'}


async def save_image(data: bytes, media_dir: Path, mid: str) -> Path:
    """Guarda una imagen; los ID cut- conservan o crean el canal alfa."""
    if mid.startswith(CLIP_PREFIX):
        raise MediaError('vid- IDs are reserved for clips')
    if mid.startswith(CUTOUT_PREFIX):
        async with clip_media.preparation_slot():
            encoded, suffix, info = await asyncio.to_thread(_encode, data, mid)
    else:
        encoded, suffix, info = await asyncio.to_thread(_encode, data, mid)
    dest = media_dir / f'{mid}{suffix}'
    fd, name = tempfile.mkstemp(prefix='.image-', suffix='.tmp', dir=media_dir)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(encoded)
        os.replace(name, dest)
    finally:
        Path(name).unlink(missing_ok=True)
    for other in IMAGE_SUFFIXES:
        if other != suffix:
            (media_dir / f'{mid}{other}').unlink(missing_ok=True)
    _index_update(media_dir.parent.parent, mid, info)
    return dest


def image_ids(media_dir: Path) -> set[str]:
    return {path.stem for path in media_dir.iterdir()
            if path.suffix in IMAGE_SUFFIXES and '.' not in path.stem} if media_dir.is_dir() else set()


# ── índice de medios para la etapa de escenas ──────────────────────────────

def _index_update(root: Path, mid: str, info: dict) -> None:
    path = root / INDEX
    try:
        index = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        index = {}
    index[mid] = info
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.index-', dir=path.parent)
    with os.fdopen(fd, 'w', encoding='utf-8') as handle:
        json.dump(index, handle, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(name, path)


def media_index(root: Path) -> dict:
    """Imágenes, recortes y clips disponibles con tamaño y duración."""
    media = root / 'assets/media'
    try:
        known = json.loads((root / INDEX).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        known = {}
    result = {'images': [], 'cutouts': [], 'clips': []}
    if not media.is_dir():
        return result
    for path in sorted(media.iterdir()):
        mid = path.stem
        if '.' in mid or path.name.startswith('.'):
            continue
        info = known.get(mid, {})
        if path.suffix == '.jpg':
            result['images'].append({'id': mid, 'size': info.get('size')})
        elif path.suffix == '.png' and mid.startswith(CUTOUT_PREFIX):
            result['cutouts'].append({'id': mid, 'size': info.get('size')})
        elif path.suffix == '.mp4':
            result['clips'].append({'id': mid, 'seconds': info.get('seconds'), 'size': info.get('size'),
                                    'subject': info.get('subject')})
    return result


ART_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp', '.mp4')


def _video_size(path: Path) -> list[int] | None:
    import subprocess
    try:
        raw = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                              'stream=width,height', '-of', 'json', str(path)],
                             capture_output=True, timeout=30, check=True).stdout
        stream = json.loads(raw)['streams'][0]
        return [int(stream['width']), int(stream['height'])]
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return None


def write_art_index(root: Path) -> dict:
    """_art.json del compilador: cada medio con su archivo y tamaño real.

    Sin tamaños el compilador supone 16:9 y deforma recortes verticales; además
    los clips vid- solo llegan al reproductor si figuran en este índice.
    """
    from PIL import Image
    media = root / 'assets/media'
    known = {}
    try:
        known = json.loads((root / INDEX).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pass
    index = {}
    for path in sorted(media.iterdir()):
        if path.name.startswith(('.', '_')) or path.suffix.lower() not in ART_SUFFIXES or '.' in path.stem:
            continue
        size = (known.get(path.stem) or {}).get('size')
        if not size:
            if path.suffix == '.mp4':
                size = _video_size(path)
            else:
                try:
                    with Image.open(path) as image:
                        size = list(image.size)
                except OSError:
                    continue
        index[path.stem] = {'file': path.name, 'size': size}
    fd, name = tempfile.mkstemp(prefix='.art-', dir=media)
    with os.fdopen(fd, 'w', encoding='utf-8') as handle:
        json.dump(index, handle, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(name, media / '_art.json')
    return index


# ── clips de archivo ───────────────────────────────────────────────────────

def permitted(url: str) -> bool:
    try:
        parts = urlsplit(url)
        host = (parts.hostname or '').lower()
        if parts.scheme != 'https' or parts.username or parts.password or parts.port not in (None, 443):
            return False
        if not any(host == allowed or host.endswith('.' + allowed) for allowed in CLIP_HOSTS):
            return False
        addresses = {row[4][0] for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        return bool(addresses) and all(ipaddress.ip_address(a).is_global for a in addresses)
    except (OSError, ValueError):
        return False


async def _download(url: str, path: Path, *, transport=None) -> None:
    headers = {'User-Agent': 'nexa-brief-archive-media/1.0 (archival documentary research)'}
    async with httpx.AsyncClient(timeout=httpx.Timeout(90, connect=10), follow_redirects=False,
                                 trust_env=False, transport=transport, headers=headers) as client:
        for _ in range(5):
            if not await asyncio.to_thread(permitted, url):
                raise MediaError('clip host is not allowed')
            async with client.stream('GET', url) as response:
                if response.is_redirect:
                    location = response.headers.get('location')
                    if not location:
                        raise MediaError('invalid redirect')
                    url = urljoin(url, location)
                    continue
                if response.status_code == 429:
                    raise MediaError('the archive is rate limiting downloads; submit the clip again later')
                response.raise_for_status()
                length = response.headers.get('content-length')
                if length and (not length.isdigit() or int(length) > MAX_SOURCE_BYTES):
                    raise MediaError('source video is too large')
                size = 0
                with path.open('wb') as target:
                    async for chunk in response.aiter_bytes(1 << 17):
                        size += len(chunk)
                        if size > MAX_SOURCE_BYTES:
                            raise MediaError('source video is too large')
                        target.write(chunk)
                if not size:
                    raise MediaError('empty source video')
                return
    raise MediaError('too many redirects')


def _container(path: Path) -> str:
    with path.open('rb') as handle:
        head = handle.read(12)
    if head[4:8] == b'ftyp':
        return 'mov'
    if head[:4] == b'\x1a\x45\xdf\xa3':
        return 'matroska'
    if head[:4] == b'OggS':
        return 'ogg'
    raise MediaError('only MP4, WebM or Ogg video is accepted')


async def _source(url: str, cache: Path) -> Path:
    """Una película larga se descarga una vez por episodio y sirve para varios cortes."""
    cache.mkdir(parents=True, exist_ok=True)
    clean = urlsplit(url)._replace(fragment='').geturl()
    path = cache / (hashlib.sha256(clean.encode()).hexdigest()[:32] + '.src')
    if path.is_file() and path.stat().st_size:
        return path
    from src.core.explainer import runtime
    async with runtime.named_lock(f'frontline-source-{path.name}'):
        if path.is_file() and path.stat().st_size:
            return path
        fd, name = tempfile.mkstemp(prefix='.source-', dir=cache)
        os.close(fd)
        try:
            await _download(clean, Path(name))
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)
    return path


_CROP = re.compile(r'crop=(\d+):(\d+):(\d+):(\d+)')


async def _black_bars(source: Path, fmt: str, start: float, seconds: float, width: int, height: int) -> str | None:
    """Detecta bandas negras de pantalla (películas 4:3 dentro de 16:9) para recortarlas."""
    proc = await asyncio.create_subprocess_exec(
        'ffmpeg', '-hide_banner', '-protocol_whitelist', 'file,pipe', '-ss', f'{start:.3f}', '-f', fmt, '-i', str(source),
        '-t', f'{min(seconds, 6):.3f}', '-an', '-vf', 'cropdetect=limit=24:round=2:reset=0', '-f', 'null', '-',
        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        start_new_session=True)
    try:
        _out, err = await asyncio.wait_for(proc.communicate(), timeout=120)
    except BaseException:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
        raise
    found = _CROP.findall(err.decode(errors='replace'))
    if not found:
        return None
    w, h, x, y = map(int, found[-1])
    if w < 200 or h < 200 or (w >= width * 0.96 and h >= height * 0.96):
        return None
    return f'crop={w}:{h}:{x}:{y}'


async def prepare_clip(item: dict, target: Path, *, cache: Path) -> dict:
    """Corta un fragmento de hasta 20 s desde un archivo público y lo deja listo para el motor."""
    url = item.get('url')
    if not isinstance(url, str):
        raise MediaError('url is required')
    start = float(item.get('desde_s') or 0)
    end = item.get('hasta_s')
    end = float(end) if end is not None else start + MAX_WINDOW
    if start < 0 or not MIN_WINDOW <= end - start <= MAX_WINDOW:
        raise MediaError('choose a window of 0.5 to 20 seconds with start_seconds before end_seconds')
    source = await _source(url, cache)
    fmt = _container(source)
    raw = await clip_media._command(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe', '-f', fmt,
                                     '-select_streams', 'v:0',
                                     '-show_entries', 'stream=width,height,r_frame_rate,avg_frame_rate:format=duration',
                                     '-of', 'json', source], 60)
    info = json.loads(raw)
    streams = info.get('streams') or []
    if not streams:
        raise MediaError('the video has no picture')
    width, height = int(streams[0].get('width', 0)), int(streams[0].get('height', 0))
    duration = float((info.get('format') or {}).get('duration') or 0)
    rate = float(Fraction(str(streams[0].get('avg_frame_rate') or streams[0].get('r_frame_rate') or '0')))
    if min(width, height) < 240 or max(width, height) > 4096 or not 1 <= duration <= MAX_SOURCE_SECONDS:
        raise MediaError('unsupported video dimensions or duration')
    if not 1 <= rate <= 120:
        rate = 24.0
    if end > duration:
        raise MediaError(f'the source lasts {duration:.1f} s; choose a window inside it')
    seconds = end - start
    filters = []
    crop = await _black_bars(source, fmt, start, seconds, width, height)
    if crop:
        filters.append(crop)
    filters += ["scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
                'fps=30', 'format=yuv420p']
    with tempfile.TemporaryDirectory(prefix='.clip-', dir=target.parent) as temporary:
        result = Path(temporary) / 'clip.mp4'
        async with clip_media.preparation_slot():
            await clip_media._command(['ffmpeg', '-hide_banner', '-v', 'error', '-y', '-protocol_whitelist', 'file,pipe',
                                       '-ss', f'{start:.3f}', '-f', fmt, '-i', source, '-t', f'{seconds:.3f}', '-an',
                                       '-vf', ','.join(filters), '-c:v', 'libx264', '-preset', 'fast', '-crf', '18',
                                       '-g', '6', '-keyint_min', '6', '-sc_threshold', '0',
                                       '-movflags', '+faststart', '-threads', '2', result], 600)
        if not result.is_file() or not result.stat().st_size:
            raise MediaError('the clip was not produced')
        probe = json.loads(await clip_media._command(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                                      '-show_entries', 'stream=width,height:format=duration',
                                                      '-of', 'json', result], 30))
        result.replace(target)
    stream = (probe.get('streams') or [{}])[0]
    meta = {'kind': 'clip', 'seconds': round(float((probe.get('format') or {}).get('duration') or seconds), 3),
            'size': [stream.get('width'), stream.get('height')], 'source_in': round(start, 3),
            'source_seconds': round(duration, 1), 'cropped': bool(crop),
            'subject': str(item.get('muestra') or '')[:300]}
    _index_update(target.parent.parent.parent, target.stem, meta)
    return meta


# ── pulsos de la música ────────────────────────────────────────────────────

_RMS = re.compile(r'lavfi\.astats\.Overall\.RMS_level=(-?[\d.]+|-inf)')


def onsets_from_levels(levels: list[float], hop: float, *, rise_db: float = 6.0, look: int = 6,
                       gap: float = 0.25) -> list[float]:
    """Solo golpes fuertes: subida de al menos rise_db sobre los cuadros anteriores.

    Medido con la pista orquestal de referencia: los cortes de un montaje no siempre
    caen en subidas de energía, así que el ajuste de cortes es opcional.
    """
    levels = [max(value, -90.0) for value in levels]
    rises = [0.0] * len(levels)
    for i in range(look, len(levels)):
        rises[i] = levels[i] - sum(levels[i - look:i]) / look
    peaks = [(i * hop, rises[i]) for i in range(1, len(rises) - 1)
             if rises[i] >= rise_db and rises[i] >= rises[i - 1] and rises[i] > rises[i + 1]]
    chosen: list[float] = []
    for t, _rise in sorted(peaks, key=lambda peak: -peak[1]):
        if all(abs(t - other) >= gap for other in chosen):
            chosen.append(t)
    return sorted(round(t, 3) for t in chosen)


async def onsets(path: Path, cache_dir: Path) -> list[float]:
    """Tiempos de golpe de una pista; se guardan para no volver a medirla."""
    digest = hashlib.sha256(f'{path.resolve()}:{path.stat().st_size}:{path.stat().st_mtime_ns}'.encode()).hexdigest()[:24]
    cached = cache_dir / f'onsets-{digest}.json'
    if cached.is_file():
        return json.loads(cached.read_text())
    hop = 0.02
    proc = await asyncio.create_subprocess_exec(
        'ffmpeg', '-hide_banner', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', '22050',
        '-af', f'highpass=f=40,asetnsamples=n={round(22050 * hop)}:p=0,astats=metadata=1:reset=1,'
               'ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-',
        '-f', 'null', '-', stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL, start_new_session=True)
    try:
        out, _err = await asyncio.wait_for(proc.communicate(), timeout=180)
    except BaseException:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
        raise
    levels = [(-200.0 if value == '-inf' else float(value)) for value in _RMS.findall(out.decode(errors='replace'))]
    times = onsets_from_levels(levels, hop)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(times))
    return times


def snap_boundaries(seconds: list[float], beats: list[float], *, offset: float, minimum: list[float],
                    reach: float = 0.12) -> tuple[list[float], int]:
    """Lleva cada corte al golpe más cercano sin cambiar la duración total."""
    edges, total = [], 0.0
    for value in seconds:
        total += value
        edges.append(total)
    moved = 0
    previous = 0.0
    for i in range(len(edges) - 1):
        edge = edges[i]
        song = edge + offset
        near = min(beats, key=lambda beat: abs(beat - song), default=None)
        if near is not None and abs(near - song) <= reach:
            candidate = near - offset
            if candidate - previous >= minimum[i] and edges[i + 1] - candidate >= minimum[i + 1]:
                moved += candidate != edge
                edges[i] = candidate
        previous = edges[i]
    out, previous = [], 0.0
    for edge in edges:
        out.append(round(edge - previous, 4))
        previous = edge
    return out, moved

"""Descarga acotada y preparación de clips de bancos de stock para el asistente."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import signal
from contextlib import asynccontextmanager
import socket
import tempfile
from fractions import Fraction
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

MAX_BYTES = 200 * 1024 * 1024
HOSTS = ('videos.pexels.com', 'pixabay.com')


def permitted(url: str) -> bool:
    try:
        p = urlsplit(url)
        host = (p.hostname or '').lower()
        if p.scheme != 'https' or p.username or p.password or p.port not in (None, 443):
            return False
        if not any(host == allowed or host.endswith('.' + allowed) for allowed in HOSTS):
            return False
        addresses = {a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        return bool(addresses) and all(ipaddress.ip_address(a).is_global for a in addresses)
    except (OSError, ValueError):
        return False


async def download(url: str, path: Path, *, transport=None) -> None:
    async with httpx.AsyncClient(timeout=httpx.Timeout(45, connect=8), follow_redirects=False,
                                 trust_env=False, transport=transport,
                                 headers={'User-Agent': 'nexa-brief-host-media/1.0'}) as client:
        for _ in range(4):
            if not await asyncio.to_thread(permitted, url):
                raise ValueError('proveedor de clip no permitido')
            async with client.stream('GET', url) as response:
                if response.is_redirect:
                    location = response.headers.get('location')
                    if not location:
                        raise ValueError('redirección inválida')
                    url = urljoin(url, location)
                    continue
                response.raise_for_status()
                length = response.headers.get('content-length')
                if length and (not length.isdigit() or int(length) > MAX_BYTES):
                    raise ValueError('clip demasiado grande')
                size = 0
                with path.open('wb') as target:
                    async for chunk in response.aiter_bytes(65536):
                        size += len(chunk)
                        if size > MAX_BYTES:
                            raise ValueError('clip demasiado grande')
                        target.write(chunk)
                if size == 0:
                    raise ValueError('clip vacío')
                return
    raise ValueError('demasiadas redirecciones')


@asynccontextmanager
async def preparation_slot():
    """Comparte el presupuesto de herramientas pesadas sin bloquear el bucle de la API."""
    from src.config.settings import settings
    from src.core.explainer.runtime import available_memory_mib
    from src.core.task_ownership import TaskLease
    lease = TaskLease('explainer-resource', 'heavy-preparation')
    try:
        while True:
            available = available_memory_mib()
            if (available is None or available >= settings.explainer_visual_min_available_mib) and lease.acquire():
                break
            await asyncio.sleep(0.5)
        yield
    finally:
        lease.release()


async def _command(args, timeout: int) -> bytes:
    proc = await asyncio.create_subprocess_exec(*map(str, args), stdin=asyncio.subprocess.DEVNULL,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                start_new_session=True)
    try:
        stdout, _stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await proc.wait()
        raise
    if proc.returncode:
        raise ValueError('clip no válido o no se pudo preparar')
    return stdout


async def prepare(url: str, target: Path) -> None:
    """Descarga un clip, valida su vídeo y lo recorta a 20 s con saltos de cuadro cortos."""
    with tempfile.TemporaryDirectory(prefix='.clip-', dir=target.parent) as temporary:
        temp = Path(temporary)
        source, result = temp / 'input', temp / 'clip.mp4'
        await download(url, source)
        with source.open('rb') as file:
            if file.read(8)[4:8] != b'ftyp':
                raise ValueError('solo se admiten clips MP4')
        raw = await _command(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe', '-f', 'mov',
                              '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration',
                              '-of', 'json', source], 30)
        info = json.loads(raw)
        streams = info.get('streams') or []
        duration = float((info.get('format') or {}).get('duration') or 0)
        if not streams:
            raise ValueError('el clip no tiene imagen')
        width, height = int(streams[0].get('width', 0)), int(streams[0].get('height', 0))
        rate = float(Fraction(str(streams[0].get('r_frame_rate') or '0')))
        if min(width, height) < 400 or max(width, height) > 4096 or not 8 <= duration <= 3600 or not 1 <= rate <= 120:
            raise ValueError('dimensiones, duración o tasa de cuadros no admitidas')
        async with preparation_slot():
            await _command(['ffmpeg', '-hide_banner', '-v', 'error', '-y', '-protocol_whitelist', 'file,pipe',
                            '-f', 'mov', '-i', source, '-t', '20', '-an', '-vf', "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,fps=30",
                            '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-g', '6', '-keyint_min', '6',
                            '-sc_threshold', '0', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-threads', '2', result], 600)
        if not result.is_file() or not result.stat().st_size:
            raise ValueError('clip no generado')
        result.replace(target)

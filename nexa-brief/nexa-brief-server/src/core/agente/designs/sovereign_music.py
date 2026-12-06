"""Prepare a job-local soundtrack from an existing library asset."""
from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

from src.core.library import asset_library
from src.config.exceptions import AssetNotFoundError


class MusicError(ValueError):
    pass


def prepare(root: Path, spec: dict, duration: float) -> tuple[Path, dict, bool]:
    """Return a verified soundtrack, its metadata and whether it was created now."""
    asset_id = spec['asset_id']
    try:
        entry = asset_library.get_music_entry(asset_id)
        source = asset_library.resolve_music_path(asset_id)
    except (OSError, ValueError, LookupError, AssetNotFoundError) as exc:
        raise MusicError('La música no está disponible en la biblioteca') from exc
    if not isinstance(source, Path) or not source.is_file():
        raise MusicError('La música no está disponible en la biblioteca')
    asset_dir = root / 'assets'
    if asset_dir.is_symlink() or not asset_dir.is_dir():
        raise MusicError('La carpeta de medios no está disponible')
    h = hashlib.sha256()
    with source.open('rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            h.update(block)
    source_hash = h.hexdigest()
    start = spec.get('start', 0)
    end = spec.get('end', duration)
    source_offset = spec.get('source_offset', 0)
    volume = spec.get('volume', 1)
    key_data = f'{source_hash}:{duration}:{start}:{end}:{source_offset}:{volume}:mp3-v2'
    key = hashlib.sha256(key_data.encode()).hexdigest()[:24]
    target = asset_dir / f'music-{key}.mp3'
    if target.is_symlink():
        raise MusicError('El archivo de música no es válido')
    created = False
    if not target.is_file():
        fd, name = tempfile.mkstemp(prefix='.music-', suffix='.mp3', dir=asset_dir)
        os.close(fd)
        tmp = Path(name)
        try:
            result = subprocess.run([
                'ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(source), '-vn',
                '-af', (f'atrim=start={source_offset}:duration={end - start},asetpts=PTS-STARTPTS,'
                        f'volume={volume},aresample=48000,adelay={round(start * 48000)}S:all=1,asetpts=N/SR/TB,apad=whole_dur={duration}'),
                '-ar', '48000', '-t', str(duration),
                '-c:a', 'libmp3lame', '-b:a', '192k', str(tmp),
            ], capture_output=True, timeout=120, check=False)
            if result.returncode or not tmp.stat().st_size:
                raise MusicError('No se pudo preparar la música')
            try:
                os.link(tmp, target)
                created = True
            except FileExistsError:
                if target.is_symlink() or not target.is_file():
                    raise MusicError('El archivo de música no es válido')
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise MusicError('No se pudo preparar la música') from exc
        finally:
            tmp.unlink(missing_ok=True)
    try:
        probe = subprocess.run([
            'ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
            'stream=codec_type:format=duration', '-of', 'json', str(target),
        ], capture_output=True, text=True, timeout=30, check=False)
        details = __import__('json').loads(probe.stdout)
        valid_duration = float(details.get('format', {}).get('duration', 0))
        if probe.returncode or not details.get('streams') or abs(valid_duration - duration) > 0.15:
            raise MusicError('La pista preparada no tiene la duración esperada')
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        if created:
            target.unlink(missing_ok=True)
        raise MusicError('No se pudo verificar la música preparada') from exc
    metadata = {'asset_id': asset_id, 'source_sha256': source_hash,
                'start': start, 'end': end, 'source_offset': source_offset, 'volume': volume,
                'track_name': getattr(entry, 'track_name', ''),
                'artist': getattr(entry, 'artist', ''),
                'license_note': getattr(entry, 'license_note', '')}
    return target, metadata, created

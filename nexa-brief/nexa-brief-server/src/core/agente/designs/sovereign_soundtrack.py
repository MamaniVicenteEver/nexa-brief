"""Sovereign · pistas de la biblioteca para la IA: título, autor, licencia, duración y golpes medidos.

La IA no puede escuchar la música. El servidor la analiza (flujo espectral) y le da el pulso y los golpes para que
corte los planos en ellos. Solo lectura de la biblioteca; el resultado se guarda en memoria por pista.
"""
from __future__ import annotations

import subprocess
from functools import lru_cache

import numpy as np

from src.core.library import asset_library

SR = 22050
HOP = 256
UNVERIFIED = ('sin verificar', 'unknown', 'solo pruebas', 'desconocid')
MOODS = ('epic', 'instrumental', 'anthem', 'march', 'himno', 'marcha', 'soviet', 'orchestral', 'cinemat', 'heroic')


def _decode(path) -> np.ndarray:
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, timeout=120, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


@lru_cache(maxsize=64)
def _analyze(path: str, mtime: float) -> dict:
    x = _decode(path)
    n = 1024
    win = np.hanning(n)
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::HOP] * win
    spec = np.log1p(np.abs(np.fft.rfft(frames, axis=1)) * 10)
    flux = np.maximum(0, np.diff(spec, axis=0)).sum(1)
    t = (np.arange(len(flux)) + 1) * HOP / SR
    f = np.convolve(flux, np.ones(5) / 5, 'same')
    thr = np.convolve(f, np.ones(86) / 86, 'same') * 1.6 + f.std() * 0.3
    peaks = []
    for i in range(2, len(f) - 2):
        if f[i] > thr[i] and f[i] == f[max(0, i - 6):i + 7].max():
            if not peaks or t[i] - peaks[-1][0] > 0.25:
                peaks.append((round(float(t[i]), 2), float(f[i])))
    centered = f - f.mean()
    ac = np.correlate(centered, centered, 'full')[len(f) - 1:]
    lag = np.arange(len(ac)) * HOP / SR
    window = (lag > 0.3) & (lag < 1.0)
    beat = float(lag[window][ac[window].argmax()]) if window.any() else 0.0
    strong = sorted(p[0] for p in sorted(peaks, key=lambda p: -p[1])[:24])
    return {'duracion_s': round(len(x) / SR, 2), 'pulso_bpm': round(60 / beat) if beat else None,
            'golpes_fuertes': strong, 'golpes': [p[0] for p in peaks][:220]}


def beats(asset_id: str) -> dict:
    path = asset_library.resolve_music_path(asset_id)
    return _analyze(str(path), path.stat().st_mtime)


def options(limit: int = 14) -> list[dict]:
    """Pistas adecuadas para un tráiler de poderío (épicas, himnos, marchas) de 40 a 140 s."""
    rows, seen = [], set()
    for entry in asset_library.list_music():
        name = (entry.track_name or '').split('(')[0].strip().lower()
        if name in seen:
            continue
        text = f'{entry.tags} {entry.genre} {entry.description} {entry.track_name}'.lower()
        if not 40 <= (entry.duration_seconds or 0) <= 140:
            continue
        if entry.category not in {'soundtrack', 'stock'} and not any(m in text for m in MOODS):
            continue
        note = entry.license_note or ''
        seen.add(name)
        rows.append({'asset_id': entry.asset_id, 'titulo': entry.track_name, 'artista': entry.artist,
                     'duracion_s': entry.duration_seconds, 'licencia': note[:240],
                     'publicable': not any(u in note.lower() for u in UNVERIFIED),
                     'estilo': entry.tags or entry.genre or ''})
    rows.sort(key=lambda r: (not any(m in (r['estilo'] + r['titulo']).lower() for m in MOODS), not r['publicable'], r['titulo']))
    return rows[:limit]


def with_beats(asset_id: str) -> dict:
    """Ficha completa de una pista con sus golpes (para la etapa de escenas)."""
    entry = asset_library.get_music_entry(asset_id)
    note = entry.license_note or ''
    return {'asset_id': entry.asset_id, 'titulo': entry.track_name, 'artista': entry.artist, 'licencia': note[:240],
            'publicable': not any(u in note.lower() for u in UNVERIFIED), **beats(asset_id)}

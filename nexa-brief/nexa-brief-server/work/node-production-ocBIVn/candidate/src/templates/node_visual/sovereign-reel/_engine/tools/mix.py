#!/usr/bin/env python3
"""Sovereign · mezcla la banda sonora de un video desde scene.json (bloque "audio") → assets/song.mp3.

  python3 mix.py <proyecto>            (lee <proyecto>/assets/scene.json)
  python3 mix.py <proyecto> --wav      (además deja assets/song.wav para revisar)

scene.json:
  "audio": {
    "out": "assets/song.mp3",                                  (relativo al proyecto)
    "music": {"src": "audio/music.wav", "offset": 5.35,        (src relativo a assets/; offset = s de la música en t=0)
              "gain_db": -1, "fade_in": 0, "fade_out": 0.6},
    "sfx": [{"id": "boom", "at": 51.97, "gain_db": -10, "pan": 0, ...parámetros del efecto},
            {"src": "audio/otro.wav", "at": 12.0, "gain_db": -12}]   (archivo propio en lugar de sintetizado)
  }
Cambiar la música o los efectos es editar ese bloque y volver a correr mix.py. Necesita ffmpeg y numpy.
"""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sfx as SFX

SR = 48000


def decode(path, start=0.0, dur=None):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(max(0.0, start)), '-i', str(path)] + (['-t', str(dur)] if dur else []) + ['-f', 'f32le', '-ac', '2', '-ar', str(SR), '-']
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype='<f4').reshape(-1, 2).copy()


def db(g): return 10 ** (g / 20)


def place(bus, clip, at, gain, pan=0.0):
    s = int(round(at * SR))
    if s >= len(bus): return
    if s < 0: clip, s = clip[-s:], 0
    clip = clip[:len(bus) - s] * gain
    if pan: clip = clip * np.array([min(1, 1 - pan), min(1, 1 + pan)], dtype=np.float32)
    bus[s:s + len(clip)] += clip


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('project'); ap.add_argument('--wav', action='store_true'); ap.add_argument('--scene', default='assets/scene.json')
    a = ap.parse_args()
    proj = Path(a.project); scene = json.loads((proj / a.scene).read_text()); assets = (proj / a.scene).parent
    A = scene.get('audio') or {}; dur = float(scene['duration'])
    bus = np.zeros((int(np.ceil(dur * SR)), 2), dtype=np.float32)
    m = A.get('music')
    if m:
        off = float(m.get('offset', 0)); lead = max(0.0, -off)
        music = decode(assets / m['src'], max(0.0, off), dur)
        fi, fo = float(m.get('fade_in', 0)), float(m.get('fade_out', 0))
        env = np.ones(len(music), dtype=np.float32); t = np.arange(len(music)) / SR + lead
        if fi > 0: env *= np.clip(t / fi, 0, 1)
        if fo > 0: env *= np.clip((dur - t) / fo, 0, 1)
        place(bus, music * env[:, None], lead, db(m.get('gain_db', 0)))
    for i, e in enumerate(A.get('sfx', [])):
        if 'src' in e: clip = decode(assets / e['src'])
        else: clip = SFX.make(e['id'], seed=e.get('seed', i + 1), **{k: v for k, v in e.items() if k not in ('id', 'at', 'gain_db', 'pan', 'seed')})
        place(bus, clip, float(e['at']), db(e.get('gain_db', -12)), float(e.get('pan', 0)))
    peak = float(np.max(np.abs(bus))) or 1.0
    if peak > 0.97: bus = np.tanh(bus / peak * 1.4) / np.tanh(1.4) * 0.97   # limitador suave
    out = proj / A.get('out', 'assets/song.mp3'); out.parent.mkdir(parents=True, exist_ok=True)
    pcm = bus.astype('<f4').tobytes()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'libmp3lame', '-b:a', '192k', str(out)], input=pcm, check=True)
    if a.wav:
        SFX.write_wav(out.with_suffix('.wav'), bus)
    print(f'{out} · {dur:.2f} s · pico previo {20 * np.log10(peak):.1f} dBFS · {len(A.get("sfx", []))} efectos')


if __name__ == '__main__':
    main()

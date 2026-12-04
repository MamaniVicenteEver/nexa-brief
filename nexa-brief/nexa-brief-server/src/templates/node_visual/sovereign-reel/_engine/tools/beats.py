#!/usr/bin/env python3
"""Sovereign · mapa de golpes de una música: dónde cortar los planos.

Uso:
  python3 beats.py <audio> [--offset -3.0] [--json salida.json] [--min-gap 0.25] [--sens 1.4]

Imprime (y opcionalmente guarda en JSON):
- golpes (onsets) en segundos de la MÚSICA y, si se da --offset (el mismo music.offset de scene.json), también en
  segundos del VIDEO (video = música - offset; con offset -3 la música entra en t = 3 s);
- volumen por segundo (dBFS RMS) y tramos fuertes/suaves, para poner los planos lentos en lo suave y la acción
  en lo fuerte;
- el final útil de la música (último segundo por encima de -45 dBFS).

Sin dependencias fuera de numpy y ffmpeg. Determinista.
"""
import argparse, json, subprocess, sys
import numpy as np

SR = 22050
HOP = 512


def decode(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype='<f4').astype(np.float64)


def onset_strength(x):
    n = 2048; win = np.hanning(n)
    frames = 1 + max(0, (len(x) - n) // HOP)
    idx = np.arange(n)[None, :] + HOP * np.arange(frames)[:, None]
    mag = np.abs(np.fft.rfft(x[idx] * win, axis=1))
    logm = np.log1p(mag * 10)
    flux = np.maximum(0, np.diff(logm, axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    return flux / (flux.max() or 1)


def pick(env, min_gap, sens):
    t = np.arange(len(env)) * HOP / SR
    w = int(0.5 * SR / HOP)
    pad = np.pad(env, w, mode='edge')
    local = np.array([np.median(pad[i:i + 2 * w + 1]) for i in range(len(env))])
    thr = local * sens + 0.04
    out = []
    for i in range(1, len(env) - 1):
        if env[i] > thr[i] and env[i] >= env[i - 1] and env[i] >= env[i + 1]:
            if out and t[i] - out[-1][0] < min_gap:
                if env[i] > out[-1][1]: out[-1] = (t[i], env[i])
                continue
            out.append((t[i], env[i]))
    return [(round(a, 2), round(float(b), 3)) for a, b in out]


def loudness(x):
    sec = len(x) // SR
    return [round(float(20 * np.log10(np.sqrt(np.mean(x[i * SR:(i + 1) * SR] ** 2)) + 1e-9)), 1) for i in range(sec)]


def sections(db, thr_quiet):
    out, cur = [], None
    for i, v in enumerate(db):
        kind = 'silencio' if v < -45 else ('suave' if v < thr_quiet else 'fuerte')
        if cur and cur['tipo'] == kind: cur['hasta'] = i + 1
        else:
            cur = {'tipo': kind, 'desde': i, 'hasta': i + 1}; out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('audio'); ap.add_argument('--offset', type=float, default=None); ap.add_argument('--json')
    ap.add_argument('--min-gap', type=float, default=0.25); ap.add_argument('--sens', type=float, default=1.4)
    a = ap.parse_args()
    x = decode(a.audio)
    env = onset_strength(x)
    on = pick(env, a.min_gap, a.sens)
    db = loudness(x)
    loud = [v for v in db if v > -45]
    thr_quiet = float(np.percentile(loud, 30)) if loud else -30
    secs = sections(db, thr_quiet)
    end = max([i + 1 for i, v in enumerate(db) if v > -45] or [len(db)])
    res = {'audio': a.audio, 'duracion': round(len(x) / SR, 2), 'final_util': end, 'umbral_suave_db': round(thr_quiet, 1),
           'golpes_musica': [t for t, _ in on], 'fuerza': [s for _, s in on], 'volumen_db_por_segundo': db, 'tramos': secs}
    if a.offset is not None:
        res['offset'] = a.offset
        res['golpes_video'] = [round(t - a.offset, 2) for t, _ in on]
    print(f"{a.audio}: {res['duracion']} s, final útil ~{end} s, {len(on)} golpes")
    print('golpes (música):', ' '.join(f'{t:.2f}' for t, _ in on))
    if a.offset is not None: print(f'golpes (video, offset {a.offset}):', ' '.join(f'{t:.2f}' for t in res['golpes_video']))
    print('tramos:', ', '.join(f"{s['desde']}-{s['hasta']} s {s['tipo']}" for s in secs))
    fuertes = sorted(on, key=lambda p: -p[1])[:12]
    print('golpes más fuertes (música):', ' '.join(f'{t:.2f}' for t, _ in sorted(fuertes)))
    if a.json: json.dump(res, open(a.json, 'w'), ensure_ascii=False, indent=1); print('→', a.json)


if __name__ == '__main__':
    main(); sys.exit(0)

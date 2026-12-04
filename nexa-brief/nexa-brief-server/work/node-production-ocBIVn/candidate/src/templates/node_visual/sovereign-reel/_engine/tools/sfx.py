#!/usr/bin/env python3
"""Sovereign · efectos de sonido sintetizados (deterministas, sin archivos externos ni licencias).

Cada efecto es una función (sr, **parámetros) -> np.ndarray estéreo float32 [n, 2].
Ids: riser, whoosh, cloth, shot, impact, drone, splash, tear, boom, shatter,
snare (redoble militar), timpani (timbal, con redoble opcional), cymbal (platillo, con crecida), bell (campana), firework.

Uso suelto (escuchar o exportar):  python3 sfx.py <id> salida.wav [--dur 1.0] [--seed 3]
mix.py los usa desde scene.json → audio.sfx: [{"id": "boom", "at": 51.97, "gain_db": -10, ...parámetros}]
"""
import argparse, sys, wave
import numpy as np

SR = 48000


def _rng(seed): return np.random.default_rng(seed)


def _lp(x, cut, sr=SR):
    """Pasa bajos de un polo; cut puede ser escalar o curva (Hz por muestra)."""
    cut = np.broadcast_to(np.asarray(cut, dtype=np.float64), x.shape[:1])
    a = 1.0 - np.exp(-2.0 * np.pi * np.clip(cut, 5, sr * 0.45) / sr)
    y = np.empty_like(x); acc = np.zeros(x.shape[1:])
    for i in range(len(x)):
        acc = acc + a[i] * (x[i] - acc); y[i] = acc
    return y


def _hp(x, cut, sr=SR): return x - _lp(x, cut, sr)


def _env(n, attack, release, sr=SR, curve=3.0):
    t = np.arange(n) / sr
    e = np.minimum(1.0, t / max(attack, 1e-4)) * np.clip(1 - (t - attack) / max(release, 1e-4), 0, 1) ** curve
    e[t < attack] = (t[t < attack] / max(attack, 1e-4)) ** 2
    return e


def _stereo(m, pan=0.0):
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    return np.stack([m * l * 1.414, m * r * 1.414], axis=1)


def _noise(n, seed): return _rng(seed).standard_normal(n)


def whoosh(sr=SR, dur=0.6, seed=1, low=300, high=4200, pan=(-0.6, 0.6)):
    n = int(sr * dur); t = np.linspace(0, 1, n)
    bell = np.sin(np.pi * t) ** 2
    cut = low + (high - low) * bell
    m = _lp(_noise(n, seed)[:, None], cut, sr)[:, 0]
    m = _hp(m[:, None], 120, sr)[:, 0] * bell
    p = np.interp(t, [0, 1], pan)
    return np.stack([m * np.cos((p + 1) * np.pi / 4), m * np.sin((p + 1) * np.pi / 4)], axis=1) * 1.6


def riser(sr=SR, dur=1.4, seed=2, f0=180, f1=1400):
    n = int(sr * dur); t = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** (t ** 1.6)
    tone = np.sin(2 * np.pi * np.cumsum(f) / sr) * 0.35 + np.sin(2 * np.pi * np.cumsum(f * 1.5) / sr) * 0.15
    air = _lp(_noise(n, seed)[:, None], 600 + 5000 * t ** 2, sr)[:, 0]
    m = (tone + air * 0.9) * t ** 2.2
    m[-int(sr * 0.03):] *= np.linspace(1, 0, int(sr * 0.03))
    return _stereo(m)


def cloth(sr=SR, dur=0.55, seed=3, flutter=18):
    n = int(sr * dur); t = np.arange(n) / sr
    m = _lp(_noise(n, seed)[:, None], 1800, sr)[:, 0]
    am = 0.55 + 0.45 * np.sin(2 * np.pi * flutter * t + 3 * np.sin(2 * np.pi * 3.1 * t))
    return _stereo(m * am * _env(n, 0.08, dur - 0.08, sr, 1.5) * 1.8, 0.2)


def shot(sr=SR, dur=0.6, seed=4):
    n = int(sr * dur)
    crack = _noise(n, seed) * _env(n, 0.0015, 0.06, sr, 4)
    body = _lp(_noise(n, seed + 1)[:, None], 900, sr)[:, 0] * _env(n, 0.004, dur, sr, 5) * 2.5
    t = np.arange(n) / sr; thump = np.sin(2 * np.pi * (90 - 40 * t) * t) * _env(n, 0.002, 0.25, sr, 3)
    return _stereo(crack * 0.7 + body + thump * 0.8)


def impact(sr=SR, dur=1.2, seed=5):
    n = int(sr * dur); t = np.arange(n) / sr
    f = 30 + 70 * np.exp(-t * 18)
    sub = np.sin(2 * np.pi * np.cumsum(f) / sr) * _env(n, 0.003, dur, sr, 2.5)
    hit = _lp(_noise(n, seed)[:, None], 2500, sr)[:, 0] * _env(n, 0.002, 0.18, sr, 4)
    return _stereo(sub * 1.1 + hit * 0.8)


def drone(sr=SR, dur=2.6, seed=6, hz=88):
    n = int(sr * dur); t = np.arange(n) / sr
    wob = 1 + 0.01 * np.sin(2 * np.pi * 0.7 * t)
    ph = 2 * np.pi * np.cumsum(hz * wob) / sr
    saw = sum(np.sin(ph * k) / k for k in range(1, 9))
    beat = 0.7 + 0.3 * np.sin(2 * np.pi * 11 * t)
    m = _lp((saw * beat)[:, None], 900, sr)[:, 0] + _lp(_noise(n, seed)[:, None], 400, sr)[:, 0] * 0.4
    e = np.minimum(1, t / (dur * 0.45)) * np.minimum(1, (dur - t) / (dur * 0.35))
    p = np.linspace(0.7, -0.7, n)
    m = m * e * 0.6
    return np.stack([m * np.cos((p + 1) * np.pi / 4), m * np.sin((p + 1) * np.pi / 4)], axis=1) * 1.4


def splash(sr=SR, dur=1.1, seed=7):
    n = int(sr * dur); t = np.arange(n) / sr
    wash = _hp(_lp(_noise(n, seed)[:, None], 5000, sr), 400, sr)[:, 0] * _env(n, 0.02, dur, sr, 2.2)
    r = _rng(seed); bub = np.zeros(n)
    for _ in range(14):
        s = int(r.uniform(0.05, dur * 0.8) * sr); L = int(sr * r.uniform(0.03, 0.08)); f0 = r.uniform(500, 1400)
        tt = np.arange(min(L, n - s)) / sr
        bub[s:s + len(tt)] += np.sin(2 * np.pi * (f0 + 3000 * tt) * tt) * np.exp(-tt * 60) * 0.3
    return _stereo(wash * 1.6 + bub)


def tear(sr=SR, dur=0.7, seed=8):
    n = int(sr * dur); r = _rng(seed)
    gate = np.repeat(r.random(n // 96 + 1) ** 3, 96)[:n]
    m = _hp(_noise(n, seed)[:, None], 1500, sr)[:, 0] * gate * 3
    return _stereo(m * _env(n, 0.03, dur - 0.03, sr, 0.8), -0.2)


def boom(sr=SR, dur=2.4, seed=9):
    n = int(sr * dur); t = np.arange(n) / sr
    f = 26 + 60 * np.exp(-t * 9)
    sub = np.sin(2 * np.pi * np.cumsum(f) / sr) * _env(n, 0.004, dur, sr, 2.0)
    crack = _noise(n, seed) * _env(n, 0.001, 0.05, sr, 4)
    rumble = _lp(_noise(n, seed + 1)[:, None], 350, sr)[:, 0] * _env(n, 0.02, dur, sr, 1.6) * 3
    return _stereo(sub * 1.3 + crack * 0.6 + rumble)


def shatter(sr=SR, dur=1.1, seed=10):
    n = int(sr * dur); r = _rng(seed)
    m = _hp(_noise(n, seed)[:, None], 2500, sr)[:, 0] * _env(n, 0.002, 0.35, sr, 3) * 0.8
    for _ in range(18):
        s = int(r.uniform(0, 0.5) * sr); f = r.uniform(2200, 6500); L = n - s
        tt = np.arange(L) / sr; m[s:] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * r.uniform(9, 22)) * 0.12
    return _stereo(m, 0.1)


def snare(sr=SR, dur=3.0, seed=11, rate=18.0, crescendo=1.0, flam=True):
    """Redoble militar de tambor: golpes a `rate` por segundo con crescendo y golpe final."""
    n = int(sr * dur); r = _rng(seed); m = np.zeros(n)
    hit_n = int(sr * 0.09); tt = np.arange(hit_n) / sr
    for i, t0 in enumerate(np.arange(0, dur - 0.25, 1.0 / rate)):
        g = (0.25 + 0.75 * (t0 / max(dur - 0.25, 1e-3)) ** 1.4) if crescendo else 0.8
        s = int((t0 + r.normal(0, 0.003)) * sr)
        if s < 0 or s + hit_n > n: continue
        noise = r.standard_normal(hit_n) * np.exp(-tt * 55)
        body = np.sin(2 * np.pi * 190 * tt) * np.exp(-tt * 70) * 0.6
        m[s:s + hit_n] += (noise + body) * g * (0.85 + 0.3 * r.random())
    s = int((dur - 0.25) * sr); L = n - s; tt = np.arange(L) / sr  # golpe de cierre
    m[s:] += (r.standard_normal(L) * np.exp(-tt * 18) + np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 25)) * 1.6
    m = _hp(m[:, None], 160, sr)[:, 0]
    return _stereo(m, -0.1)


def timpani(sr=SR, dur=2.2, seed=12, hz=65.0, roll=0.0):
    """Timbal: golpe grave afinado; con `roll` > 0 hace un redoble de esa duración antes del golpe."""
    n = int(sr * dur); t = np.arange(n) / sr; r = _rng(seed)
    f = hz * (1 + 0.06 * np.exp(-t * 12))
    tone = (np.sin(2 * np.pi * np.cumsum(f) / sr) + 0.45 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / sr) + 0.25 * np.sin(2 * np.pi * np.cumsum(f * 1.99) / sr))
    m = np.zeros(n); start = int(min(roll, dur * 0.8) * sr)
    if roll > 0:
        for t0 in np.arange(0, roll, 1 / 14):
            s = int(t0 * sr); L = n - s; g = 0.15 + 0.6 * (t0 / roll) ** 1.5
            m[s:] += tone[:L] * np.exp(-np.arange(L) / sr * 9) * g * 0.5
    L = n - start; e = np.exp(-np.arange(L) / sr * 2.2)
    m[start:] += tone[:L] * e * 1.4 + _lp(r.standard_normal(L)[:, None], 500, sr)[:, 0] * np.exp(-np.arange(L) / sr * 30) * 0.5
    return _stereo(m)


def cymbal(sr=SR, dur=3.2, seed=13, swell=0.0):
    """Platillo de banda: choque brillante; con `swell` > 0 crece en ese tiempo antes del choque."""
    n = int(sr * dur); t = np.arange(n) / sr
    hiss = _hp(_noise(n, seed)[:, None], 3200, sr)[:, 0]
    metal = sum(np.sin(2 * np.pi * f * t + k) for k, f in enumerate((3311, 4127, 5249, 6703, 7919))) * 0.08
    if swell > 0:
        e = np.where(t < swell, (t / swell) ** 2.5, np.exp(-(t - swell) * 1.6))
    else:
        e = np.exp(-t * 1.6) * np.minimum(1, t / 0.002)
    return _stereo((hiss + metal) * e, 0.25)


def bell(sr=SR, dur=4.0, seed=14, hz=220.0):
    """Campana de bronce (tipo campana de la libertad): parciales inarmónicos con batido."""
    n = int(sr * dur); t = np.arange(n) / sr
    parts = ((0.5, 1.0, 1.2), (1.0, 0.8, 1.6), (1.19, 0.6, 2.2), (1.56, 0.5, 2.8), (2.0, 0.45, 3.2), (2.51, 0.3, 4.0), (3.01, 0.22, 5.0))
    m = sum(a * np.sin(2 * np.pi * hz * k * t * (1 + 0.0007 * np.sin(2 * np.pi * 1.3 * t))) * np.exp(-t * d) for k, a, d in parts)
    strike = _hp(_noise(n, seed)[:, None], 2000, sr)[:, 0] * np.exp(-t * 80) * 0.5
    return _stereo((m + strike) * np.minimum(1, t / 0.003))


def firework(sr=SR, dur=2.6, seed=15, whistle=0.7):
    """Fuego artificial: silbido que sube, estallido y crepitar que cae."""
    n = int(sr * dur); t = np.arange(n) / sr; r = _rng(seed); m = np.zeros(n)
    w = int(whistle * sr)
    if w > 0:
        tw = t[:w]; f = 900 + 2600 * (tw / whistle) ** 1.3
        m[:w] += np.sin(2 * np.pi * np.cumsum(f) / sr) * 0.18 * (tw / whistle) + _hp(_noise(w, seed)[:, None], 4000, sr)[:, 0] * 0.08
    L = n - w; tb = np.arange(L) / sr
    pop = _lp(r.standard_normal(L)[:, None], 1800, sr)[:, 0] * np.exp(-tb * 14) * 2.0 + np.sin(2 * np.pi * (70 - 30 * tb) * tb) * np.exp(-tb * 6) * 1.2
    crack = np.zeros(L)
    for _ in range(90):
        s = int(r.uniform(0.15, dur - whistle - 0.05) * sr); k = min(int(sr * 0.006), L - s)
        if k > 0: crack[s:s + k] += r.standard_normal(k) * np.exp(-np.arange(k) / sr * 900) * r.uniform(0.2, 0.7) * np.exp(-s / sr * 0.9)
    m[w:] += pop + _hp(crack[:, None], 1500, sr)[:, 0]
    return _stereo(m, float(r.uniform(-0.5, 0.5)))


SFX = {f.__name__: f for f in (riser, whoosh, cloth, shot, impact, drone, splash, tear, boom, shatter, snare, timpani, cymbal, bell, firework)}


def make(id, sr=SR, **params):
    if id not in SFX: raise SystemExit(f'Efecto desconocido «{id}». Disponibles: {", ".join(SFX)}')
    y = SFX[id](sr=sr, **{k: v for k, v in params.items() if k in SFX[id].__code__.co_varnames})
    peak = np.max(np.abs(y)) or 1.0
    return (y / peak * 0.89).astype(np.float32)   # normalizado a -1 dBFS; la ganancia la pone la mezcla


def write_wav(path, y, sr=SR):
    pcm = (np.clip(y, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(y.shape[1]); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('id'); ap.add_argument('out'); ap.add_argument('--dur', type=float); ap.add_argument('--seed', type=int)
    a = ap.parse_args(); kw = {k: v for k, v in (('dur', a.dur), ('seed', a.seed)) if v is not None}
    write_wav(a.out, make(a.id, **kw)); print(a.out)
    sys.exit(0)

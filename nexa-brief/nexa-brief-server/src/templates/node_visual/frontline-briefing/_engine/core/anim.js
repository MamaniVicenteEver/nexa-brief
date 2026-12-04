// Frontline · animación determinista: easings, fotogramas clave, azar con semilla y ruido.
// Todo depende solo del tiempo t: el mismo t da siempre el mismo cuadro.

export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a, b, k) => a + (b - a) * k;
export const smooth = k => k * k * (3 - 2 * k);
export const DEG = Math.PI / 180;

const back = 1.70158;
export const EASE = {
  linear: k => k,
  in: k => k * k * k,
  out: k => 1 - Math.pow(1 - k, 3),
  inOut: k => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2),
  sine: k => -(Math.cos(Math.PI * k) - 1) / 2,
  expoIn: k => (k === 0 ? 0 : Math.pow(2, 10 * k - 10)),
  expoOut: k => (k === 1 ? 1 : 1 - Math.pow(2, -10 * k)),
  expoInOut: k => (k === 0 ? 0 : k === 1 ? 1 : k < 0.5 ? Math.pow(2, 20 * k - 10) / 2 : (2 - Math.pow(2, -20 * k + 10)) / 2),
  backOut: k => 1 + (back + 1) * Math.pow(k - 1, 3) + back * Math.pow(k - 1, 2),
  backIn: k => (back + 1) * k * k * k - back * k * k,
  slam: k => (k < 0.7 ? EASE.expoIn(k / 0.7) * 1.06 : 1.06 - 0.06 * EASE.out((k - 0.7) / 0.3)),
  step: k => (k < 1 ? 0 : 1),
  smooth,
};
export const ease = (name, k) => (EASE[name] || EASE.inOut)(clamp(k));

// Fotogramas clave: [{t, v, ease}] o [[t, v, ease?]]. v puede ser número o arreglo.
// El ease de una clave gobierna el tramo que TERMINA en ella.
export const isKeys = v => Array.isArray(v) && v.length > 0 && v.every(k => (Array.isArray(k) && k.length >= 2 && k.length <= 3 && typeof k[0] === 'number' && k[1] !== undefined && (k.length < 3 || typeof k[2] === 'string')) || (k && typeof k === 'object' && !Array.isArray(k) && typeof k.t === 'number' && 'v' in k));
// Normaliza un valor que puede ser constante o claves → claves ordenadas o el valor tal cual.
export const K = v => (isKeys(v) ? normKeys(v) : v);
export function normKeys(keys) {
  if (!Array.isArray(keys)) return null;
  return keys.map(k => (Array.isArray(k) ? { t: k[0], v: k[1], ease: k[2] } : k)).sort((a, b) => a.t - b.t);
}
const mix = (a, b, k) => {
  if (Array.isArray(a)) return a.map((x, i) => mix(x, b?.[i] ?? x, k));
  if (a && typeof a === 'object') { const o = {}; for (const key of new Set([...Object.keys(a), ...Object.keys(b || {})])) o[key] = mix(a[key] ?? b[key], b?.[key] ?? a[key], k); return o; }
  if (typeof a === 'number' && typeof b === 'number') return lerp(a, b, k);
  return k < 1 ? a : b;
};
const isKeyObj = k => k && typeof k === 'object' && !Array.isArray(k) && typeof k.t === 'number' && 'v' in k;
export function sample(keys, t, fallback) {
  if (keys == null) return fallback;
  if (!Array.isArray(keys) || !isKeyObj(keys[0])) return keys;
  if (!keys.length) return fallback;
  if (t <= keys[0].t) return keys[0].v;
  const last = keys[keys.length - 1];
  if (t >= last.t) return last.v;
  let i = 1; while (keys[i].t < t) i++;
  const a = keys[i - 1], b = keys[i];
  const k = (t - a.t) / Math.max(1e-6, b.t - a.t);
  return mix(a.v, b.v, ease(b.ease || 'inOut', k));
}
// Curva continua (Catmull-Rom) para cámaras que no frenan en cada clave.
export function sampleSpline(keys, t, fallback) {
  if (!Array.isArray(keys) || keys.length < 3 || !isKeyObj(keys[0])) return sample(keys, t, fallback);
  if (t <= keys[0].t) return keys[0].v;
  const n = keys.length; if (t >= keys[n - 1].t) return keys[n - 1].v;
  let i = 1; while (keys[i].t < t) i++;
  const p0 = keys[Math.max(0, i - 2)].v, p1 = keys[i - 1].v, p2 = keys[i].v, p3 = keys[Math.min(n - 1, i + 1)].v;
  const k = (t - keys[i - 1].t) / Math.max(1e-6, keys[i].t - keys[i - 1].t);
  const cr = (a, b, c, d) => 0.5 * (2 * b + (-a + c) * k + (2 * a - 5 * b + 4 * c - d) * k * k + (-a + 3 * b - 3 * c + d) * k * k * k);
  return Array.isArray(p1) ? p1.map((_, j) => cr(p0[j], p1[j], p2[j], p3[j])) : cr(p0, p1, p2, p3);
}

// Azar determinista (mulberry32) y ruido de valor 1D/2D.
export function rng(seed = 1) {
  let a = (typeof seed === 'string' ? hash(seed) : seed) >>> 0;
  return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
export function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
const h1 = n => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
export function noise1(x) { const i = Math.floor(x), f = x - i; return lerp(h1(i), h1(i + 1), smooth(f)) * 2 - 1; }

// Ventana de vida de una capa: aparece en t0 (fadeIn), desaparece en t1 (fadeOut).
export function life(def, t) {
  const t0 = def.t0 ?? -1e9, t1 = def.t1 ?? 1e9;
  if (t < t0 || t > t1) return 0;
  const fi = def.fadeIn ?? 0, fo = def.fadeOut ?? 0;
  let a = 1;
  if (fi > 0) a = Math.min(a, clamp((t - t0) / fi));
  if (fo > 0) a = Math.min(a, clamp((t1 - t) / fo));
  return a;
}

// Sacudida determinista de cámara: [{at, amp, dur, freq}].
export function shake(list, t, seed = 7) {
  let x = 0, y = 0, r = 0;
  for (const s of list || []) {
    const d = t - s.at; const dur = s.dur ?? 0.5;
    if (d < 0 || d > dur) continue;
    const env = Math.pow(1 - d / dur, 2) * (s.amp ?? 1);
    const f = s.freq ?? 22;
    x += noise1(d * f + seed) * env; y += noise1(d * f + seed + 31.7) * env; r += noise1(d * f * 0.7 + seed + 77.1) * env * 0.4;
  }
  return [x, y, r];
}

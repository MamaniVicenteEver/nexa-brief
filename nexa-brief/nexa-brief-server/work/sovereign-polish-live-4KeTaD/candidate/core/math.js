// Sovereign · matemática determinista: curvas, fotogramas clave, azar con semilla y ruido.
// Nada depende del reloj ni de Math.random: el mismo t siempre da el mismo cuadro.

export const clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
export const lerp = (a, b, t) => a + (b - a) * t;
export const smoothstep = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };

const PI = Math.PI;
export const EASE = {
  linear: t => t,
  inSine: t => 1 - Math.cos(t * PI / 2),
  outSine: t => Math.sin(t * PI / 2),
  inOutSine: t => -(Math.cos(PI * t) - 1) / 2,
  inQuad: t => t * t,
  outQuad: t => 1 - (1 - t) * (1 - t),
  inOutQuad: t => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
  inCubic: t => t * t * t,
  outCubic: t => 1 - Math.pow(1 - t, 3),
  inOutCubic: t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  inExpo: t => (t === 0 ? 0 : Math.pow(2, 10 * t - 10)),
  outExpo: t => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  inOutExpo: t => (t === 0 ? 0 : t === 1 ? 1 : t < 0.5 ? Math.pow(2, 20 * t - 10) / 2 : (2 - Math.pow(2, -20 * t + 10)) / 2),
  outBack: t => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  hold: t => (t < 1 ? 0 : 1),
};
export const ease = (name, t) => (EASE[name] || EASE.inOutSine)(clamp(t));

// Fotogramas clave: [{t, ease?, ...valores}]. Los valores que faltan se heredan del anterior
// (normalizeKeys lo resuelve una sola vez al compilar). Los números se interpolan; el resto salta.
export function normalizeKeys(keys, defaults = {}) {
  if (!Array.isArray(keys) || !keys.length) return null;
  const sorted = [...keys].sort((a, b) => a.t - b.t);
  let prev = { ...defaults };
  return sorted.map(k => { const full = { ...prev, ...k }; prev = full; return full; });
}

export function sampleKeys(keys, t, defaults = {}) {
  if (!keys) return defaults;
  if (t <= keys[0].t) return keys[0];
  const last = keys[keys.length - 1];
  if (t >= last.t) return last;
  let i = 0;
  while (i < keys.length - 2 && keys[i + 1].t <= t) i++;
  const a = keys[i], b = keys[i + 1];
  const u = ease(b.ease || 'inOutSine', (t - a.t) / Math.max(1e-6, b.t - a.t));
  const out = {};
  for (const k in b) {
    if (k === 't' || k === 'ease') continue;
    const va = a[k], vb = b[k];
    if (typeof va === 'number' && typeof vb === 'number') out[k] = va + (vb - va) * u;
    else if (Array.isArray(va) && Array.isArray(vb) && va.length === vb.length) out[k] = va.map((v, j) => (Array.isArray(v) ? v.map((w, m) => w + (vb[j][m] - w) * u) : v + (vb[j] - v) * u));
    else out[k] = u < 1 ? va : vb;
  }
  out.t = t;
  return out;
}

// Pendientes Hermite compartidas a ambos lados de cada clave, sin rebasar
// las posiciones originales. La cámara solo frena al cambiar de sentido.
export function continuousTangents(keys, fields) {
  const spans = keys.slice(1).map((key, i) => key.t - keys[i].t);
  if (spans.some(span => !(span > 0))) throw new Error('La cámara continua necesita tiempos distintos');
  return keys.map((key, i) => Object.fromEntries(fields.map(field => {
    if (i === 0 || i === keys.length - 1) return [field, 0];
    const before = spans[i - 1], after = spans[i];
    const left = (key[field] - keys[i - 1][field]) / before;
    const right = (keys[i + 1][field] - key[field]) / after;
    if (left * right <= 0) return [field, 0];
    const w1 = before + 2 * after, w2 = 2 * before + after;
    return [field, (w1 + w2) / (w1 / left + w2 / right)];
  })));
}

export function sampleContinuousKeys(keys, tangents, t) {
  if (t <= keys[0].t) return keys[0];
  if (t >= keys.at(-1).t) return keys.at(-1);
  const next = keys.findIndex(key => key.t > t);
  const a = keys[next - 1], b = keys[next];
  const length = b.t - a.t, u = (t - a.t) / length;
  const u2 = u * u, u3 = u2 * u;
  return Object.fromEntries(Object.keys(tangents[next]).map(field => [
    field,
    (2 * u3 - 3 * u2 + 1) * a[field] + (u3 - 2 * u2 + u) * length * tangents[next - 1][field]
    + (-2 * u3 + 3 * u2) * b[field] + (u3 - u2) * length * tangents[next][field],
  ]));
}

// Azar con semilla (hash entero, sin estado).
export function hash(n) {
  n = (n | 0) ^ 0x9e3779b9;
  n = Math.imul(n ^ (n >>> 16), 0x85ebca6b);
  n = Math.imul(n ^ (n >>> 13), 0xc2b2ae35);
  n ^= n >>> 16;
  return (n >>> 0) / 4294967296;
}
export const rand = (seed, i, k = 0) => hash((seed * 73856093) ^ (i * 19349663) ^ (k * 83492791));
export function noise1(x, seed = 0) {
  const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
  return lerp(rand(seed, i), rand(seed, i + 1), u) * 2 - 1;
}
export function fbm1(x, seed = 0, oct = 3) {
  let a = 0.5, s = 0, f = 1;
  for (let o = 0; o < oct; o++) { s += a * noise1(x * f, seed + o * 17); f *= 2; a *= 0.5; }
  return s;
}

// Colores: '#rrggbb' | '#rgb' | [r,g,b] (0..1) → [r,g,b,a]
export function rgba(c, alpha = 1) {
  if (Array.isArray(c)) return [c[0], c[1], c[2], c[3] ?? alpha];
  if (typeof c !== 'string') return [1, 1, 1, alpha];
  let h = c.replace('#', '');
  if (h.length === 3) h = h.split('').map(x => x + x).join('');
  const n = parseInt(h.slice(0, 6), 16);
  const a = h.length >= 8 ? parseInt(h.slice(6, 8), 16) / 255 : alpha;
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255, a];
}
export const deg = d => (d * PI) / 180;

// Frontline · base común de capas: valores animados (constante o claves), entradas/salidas y matriz.
import { K, sample, ease, life, clamp, lerp } from '../core/anim.js';
import { layerMatrix } from '../core/place.js';

export const KEYED = ['at', 'offset', 'heading', 'tilt', 'roll', 'scale', 'opacity', 'progress', 'kb', 'color', 'zoom', 'clip'];
export function prep(def) {
  const d = { ...def };
  for (const p of KEYED) if (d[p] !== undefined) d[p] = K(d[p]);
  return d;
}

const mixv = (a, b, k) => (Array.isArray(a) ? a.map((x, i) => lerp(x, b?.[i] ?? x, k)) : typeof a === 'number' && typeof b === 'number' ? lerp(a, b, k) : k < 1 ? a : b);

// Instantánea de transformación en lt, con in/out (from/to) aplicados.
export function snapshot(d, lt, extra = {}) {
  const s = {
    at: sample(d.at, lt, d.at), offset: sample(d.offset, lt, null), heading: sample(d.heading, lt, 0), tilt: sample(d.tilt, lt, 0),
    roll: sample(d.roll, lt, 0), scale: sample(d.scale, lt, 1), opacity: sample(d.opacity, lt, 1), progress: sample(d.progress, lt, 1), ...extra,
  };
  const apply = (spec, k, dir) => {
    if (!spec) return;
    const vals = dir === 'in' ? spec.from : spec.to; if (!vals) return;
    for (const [p, v] of Object.entries(vals)) {
      const base = s[p] ?? (p === 'offset' ? [0, 0, 0] : p === 'scale' || p === 'opacity' || p === 'progress' ? 1 : 0);
      s[p] = dir === 'in' ? mixv(v, base, k) : mixv(base, v, k);
    }
  };
  if (d.in) apply(d.in, ease(d.in.ease || 'out', (lt - (d.in.at ?? d.t0 ?? 0)) / Math.max(1e-4, d.in.dur ?? 0.5)), 'in');
  if (d.out) apply(d.out, ease(d.out.ease || 'in', (lt - (d.out.at ?? 0)) / Math.max(1e-4, d.out.dur ?? 0.5)), 'out');
  s.alpha = life(d, lt) * clamp(s.opacity ?? 1, 0, 1);
  return s;
}

// Actualizador estándar: matriz + opacidad de los materiales.
// reveal = brush | ink | burn: máscara del material de imagen guiada por progress (0..1).
// revealDir [x, y] orienta el pincel; revealSoft suaviza el borde; revealSeed varía el dibujo.
export const MASK_REVEALS = { brush: 1, ink: 2, burn: 3 };
export function maskReveal(d, mats) {
  const kind = MASK_REVEALS[d.reveal];
  if (!kind) return null;
  for (const m of mats) {
    const u = m.uniforms; if (!u?.uReveal) continue;
    u.uRevealKind.value = kind; u.uRevealSeed.value = d.revealSeed ?? 0; u.uRevealSoft.value = d.revealSoft ?? (kind === 1 ? 0.08 : 0.12);
    if (d.revealDir) u.uRevealDir.value.set(d.revealDir[0], d.revealDir[1]);
    if (d.revealEdge) u.uRevealEdge.value.set(d.revealEdge);
  }
  return s => { const p = Math.max(0, Math.min(1, s.progress ?? 1)); for (const m of mats) if (m.uniforms?.uReveal) m.uniforms.uReveal.value = p >= 1 ? -1 : p; };
}

export function standard(world, d, obj, mats = [], { face = d.face } = {}) {
  const mask = maskReveal(d, mats);
  return lt => {
    const s = snapshot(d, lt);
    obj.visible = s.alpha > 0.002;
    if (!obj.visible) return s;
    layerMatrix(world, s, face, obj.matrix); obj.matrixWorldNeedsUpdate = true;
    for (const m of mats) if (m.uniforms?.uOpacity) m.uniforms.uOpacity.value = s.alpha * (m.userData.base ?? 1);
    if (mask) mask(s);
    return s;
  };
}

// Ken Burns: kb = [zoom, x, y] constante o claves → uniform vec4 (escala, escala, dx, dy).
export function kbUniform(m, d, lt) {
  const kb = sample(d.kb, lt, null); if (!kb || !m.uniforms.uUV) return;
  const z = kb[0] ?? 1; m.uniforms.uUV.value.set(z, kb[3] ?? z, kb[1] ?? 0, kb[2] ?? 0); // kb = [zoom, dx, dy, zoomY?]: zoomY recorta una franja sin deformar
}

// Proporción de una textura cargada.
export const aspectOf = tex => tex?.userData?.aspect || (tex?.image ? (tex.image.naturalWidth || tex.image.width) / (tex.image.naturalHeight || tex.image.height) : 1);

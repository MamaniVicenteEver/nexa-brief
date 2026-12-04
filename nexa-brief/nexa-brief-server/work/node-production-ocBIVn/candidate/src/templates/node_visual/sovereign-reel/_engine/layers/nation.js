// Sovereign · capas de insignia y noche: roundel (escarapela de anillos + estrella + barras) y
// searchlight (haces de reflectores que barren el cielo). Ambas son 100 % JSON y deterministas.
import { mul, spriteMatrix } from '../core/mat.js';
import { canvas2d, css } from '../core/assets.js';
import { FS_IMAGE, imageUniforms } from './basic.js';

// ---------------------------------------------------------------- escarapela
function starPath(g, cx, cy, R, r, points = 5, rot = -90) {
  g.beginPath();
  for (let i = 0; i < points * 2; i++) {
    const a = (rot + i * 180 / points) * Math.PI / 180, rr = i % 2 ? r : R;
    g[i ? 'lineTo' : 'moveTo'](cx + Math.cos(a) * rr, cy + Math.sin(a) * rr);
  }
  g.closePath();
}

// spec: rings [{r, color}] de afuera hacia adentro (r en fracción del radio), star {r, inner, points, color, rot},
// bars {w, h, color, outline, outlineWidth} (barras laterales), outline {color, width} del conjunto, wear (desgaste 0..1).
export function roundelCanvas(spec, C) {
  const bars = spec.bars, barW = bars ? (bars.w ?? 1.0) : 0;
  const S = 1024, W = Math.round(S * (1 + barW * 2)), c = canvas2d(W, S), g = c.getContext('2d');
  const cx = W / 2, cy = S / 2, R = S * 0.47;
  const ol = spec.outline;
  if (bars) { // barras detrás del círculo
    const bh = R * (bars.h ?? 0.42), bx0 = cx - R - R * barW * 2, bw = R * 2 + R * barW * 4;
    if (bars.outline) { g.fillStyle = css(C(bars.outline)); const o = R * (bars.outlineWidth ?? 0.09); g.fillRect(bx0 - o, cy - bh / 2 - o, bw + o * 2, bh + o * 2); }
    g.fillStyle = css(C(bars.color || '#ffffff')); g.fillRect(bx0, cy - bh / 2, bw, bh);
  }
  if (ol) { g.beginPath(); g.arc(cx, cy, R + R * (ol.width ?? 0.06), 0, Math.PI * 2); g.fillStyle = css(C(ol.color)); g.fill(); }
  for (const ring of spec.rings || [{ r: 1, color: '@blue' }]) { g.beginPath(); g.arc(cx, cy, R * ring.r, 0, Math.PI * 2); g.fillStyle = css(C(ring.color)); g.fill(); }
  if (bars) { // la barra vuelve a pasar por delante del anillo exterior, como en las insignias de ala
    const bh = R * (bars.h ?? 0.42); g.fillStyle = css(C(bars.color || '#ffffff'));
    g.fillRect(cx - R - R * barW * 2, cy - bh / 2, R * barW * 2 + R * 0.08, bh); g.fillRect(cx + R - R * 0.08, cy - bh / 2, R * barW * 2 + R * 0.08, bh);
  }
  const st = spec.star;
  if (st) { starPath(g, cx, cy, R * (st.r ?? 0.95), R * (st.r ?? 0.95) * (st.inner ?? 0.382), st.points ?? 5, st.rot ?? -90); g.fillStyle = css(C(st.color || '#ffffff')); g.fill(); }
  if (spec.wear) { // desgaste de pintura (determinista)
    g.globalCompositeOperation = 'destination-out';
    let s = 7; const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 260 * spec.wear; i++) { g.globalAlpha = 0.15 + rnd() * 0.35; g.beginPath(); g.ellipse(rnd() * W, rnd() * S, 4 + rnd() * 22, 2 + rnd() * 8, rnd() * 3, 0, Math.PI * 2); g.fill(); }
    g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1;
  }
  return c;
}
export const roundel = {
  prepare(R, L) { const c = roundelCanvas(L, v => R.color(v)); return { tex: R.gl.texture(c), ar: c.width / c.height }; },
  draw(R, L, st, f) {
    const g = R.gl, s = L.size ?? 4;
    g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, spriteMatrix(L.x ?? 0, L.y ?? 0, s * st.ar, s, L.rot || 0)), ...imageUniforms(R, L, f, st.tex) }); g.draw();
  },
};

// ---------------------------------------------------------------- reflectores
const FS_BEAM = `#version 300 es
precision highp float;
uniform vec4 u_color; uniform float u_opacity,u_spread,u_soft,u_fall,u_core,u_haze,u_t; in vec2 v_uv; out vec4 o;
float h(vec2 p){ return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5); }
void main(){
  float u=v_uv.y, v=(v_uv.x-.5)*2.;              // u: 0 en la fuente, 1 en la punta
  float w=mix(.035,1.,u)*u_spread;
  float edge=smoothstep(w,w*(1.-u_soft),abs(v));
  float core=exp(-pow(v/(w*.25),2.))*u_core;
  float fall=pow(1.-u,u_fall)*smoothstep(0.,.02,u);
  float haze=1.-u_haze*h(floor(v_uv*vec2(90.,160.))+floor(u_t*12.));
  float a=(edge+core)*fall*haze*u_color.a*u_opacity;
  o=vec4(u_color.rgb*a,0.);
}`;
// beams: [{x, y, angle (grados, 0 = arriba), sweep: {amp, freq, phase}, length, width}]
export const searchlight = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl, prog = g.program('beam', FS_BEAM), col = R.rgba(L.color || '#fff6dc', L.intensity ?? 0.55);
    g.blend('add');
    for (const [i, b] of (L.beams || [{}]).entries()) {
      const sw = b.sweep || L.sweep || {}, len = b.length ?? L.length ?? 14, wid = b.width ?? L.width ?? 3.2;
      const ang = (b.angle ?? 0) + (sw.amp ?? 12) * Math.sin(f.t * (sw.freq ?? 0.35) * Math.PI * 2 + (sw.phase ?? i * 1.7));
      // la cuadrícula del sprite crece hacia +y; se gira 180° para que el haz suba desde la fuente
      g.use(prog, { u_m: mul(f.M, spriteMatrix(b.x ?? 0, b.y ?? 4.5, wid, len, 180 + ang, 0.5, 0)), u_color: col, u_opacity: f.opacity, u_spread: 1,
        u_soft: L.soft ?? 0.7, u_fall: L.falloff ?? 0.9, u_core: L.core ?? 0.6, u_haze: L.haze ?? 0.12, u_t: f.t });
      g.draw();
    }
    g.blend();
  },
};

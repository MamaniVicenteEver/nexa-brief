// Frontline · partículas deterministas en GPU: humo, nubes para atravesar, cohetes (estelas), nieve y brasas.
// Cada partícula se calcula en el shader solo con uT: nacimiento, velocidad, crecimiento y desvanecido.
import * as THREE from '../vendor/three.module.js';
import { FOG_PARS_VERT, FOG_VERT, FOG_PARS_FRAG, FOG_FRAG } from '../core/glsl.js';
import { rng } from '../core/anim.js';
import { prep, standard } from './common.js';
import { color } from '../core/materials.js';

let puffAtlas = null;
function puffTexture() {
  if (puffAtlas) return puffAtlas;
  const S = 512, c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d'); const r = rng(42);
  for (let q = 0; q < 4; q++) {
    const ox = (q % 2) * S / 2, oy = Math.floor(q / 2) * S / 2, cx = ox + S / 4, cy = oy + S / 4;
    for (let i = 0; i < 26; i++) {
      const a = r() * Math.PI * 2, d = Math.pow(r(), 0.7) * S * 0.11, rad = S * (0.05 + r() * 0.08);
      const x = cx + Math.cos(a) * d, y = cy + Math.sin(a) * d * 0.85;
      const gr = g.createRadialGradient(x, y, 0, x, y, rad); const al = 0.12 + r() * 0.16;
      gr.addColorStop(0, `rgba(255,255,255,${al})`); gr.addColorStop(0.6, `rgba(255,255,255,${al * 0.5})`); gr.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = gr; g.fillRect(x - rad, y - rad, rad * 2, rad * 2);
    }
  }
  puffAtlas = new THREE.CanvasTexture(c); puffAtlas.needsUpdate = true; return puffAtlas;
}

const PRESETS = {
  smoke: { color: '#d9d6d0', shade: '#6d6a66', size: [0.6, 1.4], grow: 0.55, life: [2.2, 3.6], rise: 0.35, speed: 0.12, opacity: 0.85, spread: [0.6, 0.1, 0.6] },
  dark: { color: '#3b3836', shade: '#141312', size: [0.8, 1.8], grow: 0.5, life: [2.5, 4.0], rise: 0.45, speed: 0.1, opacity: 0.9, spread: [0.5, 0.1, 0.5] },
  clouds: { color: '#f1f1ef', shade: '#bdbdba', size: [3, 7], grow: 0.0, life: [1e6, 1e6], rise: 0, speed: 0, opacity: 0.95, spread: [10, 1.5, 10], static: true },
  rockets: { color: '#fff4dc', shade: '#ffffff', size: [0.05, 0.08], grow: 0, life: [0.9, 1.4], rise: 0, speed: 14, opacity: 1, spread: [2, 0.2, 2], stretch: 1.6, glow: true },
  snow: { color: '#ffffff', shade: '#ffffff', size: [0.03, 0.07], grow: 0, life: [4, 6], rise: -1.2, speed: 0.3, opacity: 0.85, spread: [12, 6, 12], round: true },
  embers: { color: '#ffb36b', shade: '#ff7a2a', size: [0.03, 0.06], grow: 0, life: [1.2, 2.2], rise: 1.2, speed: 0.5, opacity: 1, spread: [0.6, 0.2, 0.6], round: true, glow: true },
};

export async function particles(def, world, kind = def.preset || def.type) {
  const d = prep(def); const P = { ...(PRESETS[kind] || PRESETS.smoke), ...(def.style || {}) };
  for (const k of ['color', 'shade', 'size', 'grow', 'life', 'rise', 'speed', 'opacity', 'spread', 'stretch']) if (def[k] !== undefined) P[k] = def[k];
  const r = rng(def.seed ?? 7);
  const parts = [];
  const emit = (at, n, o = {}) => {
    const sp = o.spread || P.spread; const dir = o.dir || def.dir || [0, 0, 0];
    for (let i = 0; i < n; i++) {
      const p0 = [(r() * 2 - 1) * sp[0], (r() * 2 - 1) * sp[1], (r() * 2 - 1) * sp[2]];
      const sv = (o.speed ?? P.speed) * (0.6 + r() * 0.8);
      let v = [(r() * 2 - 1) * sv + dir[0], (r() * 0.5) * sv + dir[1], (r() * 2 - 1) * sv + dir[2]];
      if (o.dir || def.dir) { const j = def.jitter ?? 0.08; v = [dir[0] * (1 + (r() - 0.5) * j), dir[1] * (1 + (r() - 0.5) * j), dir[2] * (1 + (r() - 0.5) * j)]; }
      const life = P.life[0] + r() * (P.life[1] - P.life[0]);
      const size = (o.size || P.size)[0] + r() * ((o.size || P.size)[1] - (o.size || P.size)[0]);
      parts.push({ p0, v, b: P.static ? -1e5 : at + (o.window ?? 0) * r(), life, size, rot: r() * 6.283, rs: (r() - 0.5) * 0.4, atlas: Math.floor(r() * 4), shade: r() });
    }
  };
  for (const b of def.bursts || []) emit(b.at ?? 0, b.n ?? 8, b);
  if (def.rate) { const t0 = def.from ?? 0, t1 = def.to ?? (def.t1 ?? 6); const n = Math.round((t1 - t0) * def.rate); for (let i = 0; i < n; i++) emit(t0 + i / def.rate, 1, {}); }
  if (def.count) emit(def.from ?? 0, def.count, { window: def.window ?? 0 });
  const N = parts.length; if (!N) return null;
  const A = { center: new Float32Array(N * 12), vel: new Float32Array(N * 12), corner: new Float32Array(N * 8), birth: new Float32Array(N * 16) };
  const idx = [];
  parts.forEach((p, i) => {
    const cs = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
    for (let k = 0; k < 4; k++) {
      A.center.set(p.p0, (i * 4 + k) * 3); A.vel.set(p.v, (i * 4 + k) * 3); A.corner.set(cs[k], (i * 4 + k) * 2);
      A.birth.set([p.b, p.life, p.size, p.rot + p.atlas * 10 + p.shade * 0.001], (i * 4 + k) * 4);
    }
    const a = i * 4; idx.push(a, a + 1, a + 2, a, a + 2, a + 3);
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(A.center, 3)); geo.setAttribute('aVel', new THREE.BufferAttribute(A.vel, 3));
  geo.setAttribute('aCorner', new THREE.BufferAttribute(A.corner, 2)); geo.setAttribute('aBirth', new THREE.BufferAttribute(A.birth, 4)); geo.setIndex(idx);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: P.glow ? THREE.AdditiveBlending : THREE.NormalBlending,
    uniforms: { ...world.fog, uT: { value: 0 }, uTex: { value: puffTexture() }, uColor: { value: color(P.color) }, uShade: { value: color(P.shade) }, uOpacity: { value: 1 }, uOp: { value: P.opacity },
      uGrow: { value: P.grow }, uRise: { value: P.rise }, uStretch: { value: P.stretch ?? 0 }, uRound: { value: P.round ? 1 : 0 }, uStatic: { value: P.static ? 1 : 0 }, uFadeIn: { value: def.fadeInPart ?? 0.18 }, uNear: { value: def.nearFade ?? 0 } },
    vertexShader: `${FOG_PARS_VERT} attribute vec3 aVel; attribute vec2 aCorner; attribute vec4 aBirth; uniform float uT, uGrow, uRise, uStretch, uStatic, uFadeIn, uNear;
      varying vec2 vUv; varying float vA; varying float vShade; varying float vRound;
      void main(){
        float age = uT - aBirth.x; float life = aBirth.y; float k = age / life;
        if (uStatic < 0.5 && (age < 0.0 || k > 1.0)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vA = 0.0; return; }
        vec3 p = position + aVel * age + vec3(0.0, uRise * age, 0.0);
        float size = aBirth.z * (1.0 + uGrow * max(age, 0.0));
        vec4 mvPosition = modelViewMatrix * vec4(p, 1.0);
        float rot = fract(aBirth.w) * 1000.0 + aBirth.w;
        float atlas = floor(aBirth.w / 10.0);
        vec2 c = aCorner;
        if (uStretch > 0.0) {
          vec2 vd = (modelViewMatrix * vec4(aVel, 0.0)).xy; float lv = length(vd); vec2 dir = lv > 1e-5 ? vd / lv : vec2(1.0, 0.0);
          vec2 perp = vec2(-dir.y, dir.x); mvPosition.xy += dir * c.x * size * (1.0 + uStretch * lv * 0.12) + perp * c.y * size;
        } else {
          float cr = cos(aBirth.w), sr = sin(aBirth.w); mvPosition.xy += mat2(cr, sr, -sr, cr) * c * size;
        }
        gl_Position = projectionMatrix * mvPosition;
        vUv = (c * 0.5 + 0.5) * 0.5 + vec2(mod(atlas, 2.0), floor(mod(atlas, 4.0) / 2.0)) * 0.5;
        float fin = uStatic > 0.5 ? 1.0 : smoothstep(0.0, uFadeIn, k); float fout = uStatic > 0.5 ? 1.0 : 1.0 - smoothstep(0.55, 1.0, k);
        vA = fin * fout; vShade = fract(aBirth.w * 1000.0); vRound = 0.0;
        if (uNear > 0.0) vA *= smoothstep(uNear * 0.3, uNear, -mvPosition.z);
        ${FOG_VERT}
      }`,
    fragmentShader: `${FOG_PARS_FRAG} uniform sampler2D uTex; uniform vec3 uColor, uShade; uniform float uOpacity, uOp, uRound; varying vec2 vUv; varying float vA; varying float vShade;
      void main(){
        float a;
        if (uRound > 0.5) { vec2 q = fract(vUv * 2.0) * 2.0 - 1.0; a = 1.0 - smoothstep(0.4, 1.0, length(q)); }
        else a = texture2D(uTex, vUv).a;
        vec3 col = mix(uShade, uColor, clamp(0.35 + a * 0.9 + vShade * 0.2, 0.0, 1.0));
        gl_FragColor = vec4(col, a * vA * uOp * uOpacity);
        if (gl_FragColor.a < 0.003) discard;
        ${FOG_FRAG}
      }`,
  });
  if (def.depthTest === false) mat.depthTest = false;
  const mesh = new THREE.Mesh(geo, mat); mesh.frustumCulled = false; mesh.renderOrder = d.order ?? 60;
  const group = new THREE.Group(); group.add(mesh);
  const upd = standard(world, d, group, [mat]);
  return { obj: group, update(lt) { upd(lt); mat.uniforms.uT.value = lt; } };
}

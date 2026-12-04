// Frontline · capas de mapa: territorio (tinta que se expande), flecha de avance (cinta con rieles) y línea de frente (chevrones).
import * as THREE from '../vendor/three.module.js';
import { NOISE, FOG_PARS_VERT, FOG_VERT, FOG_PARS_FRAG, FOG_FRAG } from '../core/glsl.js';
import { R, geoVec } from '../core/place.js';
import { sample, life, DEG, clamp } from '../core/anim.js';
import { prep, snapshot } from './common.js';
import { color } from '../core/materials.js';

function ringsOf(geom) {
  if (!geom) return [];
  if (geom.type === 'Polygon') return geom.coordinates;
  if (geom.type === 'MultiPolygon') return geom.coordinates.flat();
  return [];
}

// ── territory: países (nombre o id ISO numérico) y/o polígonos propios, revelados como tinta desde un origen.
export async function territory(def, world) {
  const d = prep(def), A = world.engine.assets;
  if (world.kind !== 'globe') { console.warn('[frontline] territory solo en globe'); return null; }
  const geo = await A.loadGeo();
  let rings = [];
  for (const c of d.countries || []) { const f = geo.byId.get(String(c)) || geo.byId.get(String(c).toLowerCase()); if (f) rings.push(...ringsOf(f.geometry)); else A.missing.push('country:' + c); }
  for (const p of d.polygons || []) rings.push(p);
  const crop = d.clip; // [w,s,e,n]
  let w = 180, s = 90, e = -180, n = -90;
  for (const r of rings) for (const [lo, la] of r) { if (crop && (lo < crop[0] || lo > crop[2] || la < crop[1] || la > crop[3])) continue; w = Math.min(w, lo); e = Math.max(e, lo); s = Math.min(s, la); n = Math.max(n, la); }
  const m = d.margin ?? 1.5; w -= m; e += m; s -= m; n += m; if (crop) { w = Math.max(w, crop[0]); s = Math.max(s, crop[1]); e = Math.min(e, crop[2]); n = Math.min(n, crop[3]); }
  const mid = (s + n) / 2; const W = d.res ?? 2048; const H = Math.max(64, Math.round(W * (n - s) / ((e - w) * Math.cos(mid * DEG))));
  const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
  const X = lo => (lo - w) / (e - w) * W, Y = la => (n - la) / (n - s) * H;
  g.fillStyle = '#fff'; g.beginPath();
  for (const r of rings) { r.forEach(([lo, la], i) => (i ? g.lineTo(X(lo), Y(la)) : g.moveTo(X(lo), Y(la)))); g.closePath(); }
  g.fill('evenodd');
  for (const r of d.holes || []) { g.globalCompositeOperation = 'destination-out'; g.beginPath(); r.forEach(([lo, la], i) => (i ? g.lineTo(X(lo), Y(la)) : g.moveTo(X(lo), Y(la)))); g.closePath(); g.fill(); g.globalCompositeOperation = 'source-over'; }
  const b = document.createElement('canvas'); b.width = W; b.height = H; const bg = b.getContext('2d');
  bg.filter = `blur(${d.blur ?? Math.max(2, W / 340)}px)`; bg.drawImage(c, 0, 0);
  const tex = new THREE.CanvasTexture(b); tex.needsUpdate = true;
  const origin = d.origin || [(w + e) / 2, (s + n) / 2];
  const corners = [[w, s], [w, n], [e, s], [e, n]].map(([lo, la]) => Math.hypot((lo - origin[0]) * Math.cos(origin[1] * DEG), la - origin[1]));
  const alt = d.alt ?? 0.03;
  const sg = new THREE.SphereGeometry(R + alt, Math.max(16, Math.ceil((e - w) * 3)), Math.max(12, Math.ceil((n - s) * 3)), (w + 90) * DEG, (e - w) * DEG, (90 - n) * DEG, (n - s) * DEG);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4,
    uniforms: { ...world.fog, uMask: { value: tex }, uB: { value: new THREE.Vector4(w, s, e, n) }, uColor: { value: color(d.color || '#9d1a1c') }, uOpacity: { value: 1 },
      uProgress: { value: 1 }, uOrigin: { value: new THREE.Vector2(...origin) }, uMaxD: { value: Math.max(...corners) }, uRough: { value: d.rough ?? 0.35 }, uEdge: { value: d.edge ?? 0.55 }, uFreq: { value: d.freq ?? 1.6 }, uDark: { value: d.dark ?? 0 } },
    vertexShader: `${FOG_PARS_VERT} varying vec3 vObj; void main(){ vObj = position; vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${NOISE} ${FOG_PARS_FRAG} uniform sampler2D uMask; uniform vec4 uB; uniform vec3 uColor; uniform float uOpacity, uProgress, uMaxD, uRough, uEdge, uFreq, uDark; uniform vec2 uOrigin; varying vec3 vObj;
      void main(){
        vec3 nn = normalize(vObj); vec2 ll = vec2(degrees(atan(nn.x, nn.z)), degrees(asin(clamp(nn.y, -1.0, 1.0))));
        vec2 uv = vec2((ll.x - uB.x) / (uB.z - uB.x), (ll.y - uB.y) / (uB.w - uB.y));
        float field = texture2D(uMask, uv).r;
        float nz = fbm2(ll * uFreq), nz2 = fbm2(ll * uFreq * 3.3 + 7.0);
        float e = field + (nz - 0.5) * uRough + (nz2 - 0.5) * uRough * 0.4;
        float a = smoothstep(0.46, 0.52, e);
        float dist = length((ll - uOrigin) * vec2(cos(radians(uOrigin.y)), 1.0)) / max(uMaxD, 0.001);
        float front = uProgress * 1.12 - 0.04 + (nz2 - 0.5) * 0.18 + (nz - 0.5) * 0.12;
        a *= smoothstep(front + 0.005, front - 0.025, dist);
        vec3 col = uColor * (0.78 + 0.34 * nz2) * (1.0 - uDark);
        float band = 1.0 - smoothstep(0.52, 0.64, e);
        col *= 1.0 - uEdge * band * 0.55;
        col *= 1.0 - 0.35 * smoothstep(front - 0.06, front, dist) * step(uProgress, 0.999);
        gl_FragColor = vec4(col, a * uOpacity);
        if (gl_FragColor.a < 0.004) discard;
        ${FOG_FRAG}
      }`,
  });
  const mesh = new THREE.Mesh(sg, mat); mesh.renderOrder = d.order ?? 5;
  return {
    obj: mesh, fixed: true,
    update(lt) { const sn = snapshot(d, lt); mesh.visible = sn.alpha > 0.002; mat.uniforms.uOpacity.value = sn.alpha * (d.alpha ?? 0.92); mat.uniforms.uProgress.value = sn.progress; },
  };
}

// Puntos de un recorrido en 3D según el mundo.
function pathPoints(world, path, alt) {
  if (world.kind === 'globe') return path.map(([lo, la]) => geoVec(lo, la, alt));
  if (world.kind === 'stage') return path.map(p => new THREE.Vector3(p[0], p.length > 2 ? p[1] : alt, p.length > 2 ? p[2] : p[1]));
  return path.map(p => new THREE.Vector3(p[0], p[1], alt));
}
const upOf = (world, p) => (world.kind === 'globe' ? p.clone().normalize() : world.kind === 'stage' ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(0, 0, 1));

// ── arrow: flecha que crece (cinta roja con rieles dorados y punta), sobre el globo, la maqueta o la pantalla.
export async function arrow(def, world) {
  const d = prep(def);
  const alt = d.alt ?? (world.kind === 'globe' ? 0.06 : world.kind === 'stage' ? 0.02 : 0);
  const pts = pathPoints(world, d.path, alt);
  const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal', 0.5);
  const L = curve.getLength(); const N = d.samples ?? 160;
  const W = d.width ?? (world.kind === 'screen' ? 60 : 1); const headLen = d.head?.len ?? W * 1.5, headW = d.head?.width ?? W * 2.1;
  const nv = (N + 4) * 2;
  const pos = new Float32Array(nv * 3), uvA = new Float32Array(nv * 2);
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uvA, 2));
  const idx = []; for (let i = 0; i < N + 3; i++) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } geo.setIndex(idx);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6,
    uniforms: { ...world.fog, uFill: { value: color(d.fill || '#a3191b') }, uRail: { value: color(d.rail || '#d6b25e') }, uRailW: { value: d.railWidth ?? (d.style === 'solid' ? 0 : 0.13) }, uOpacity: { value: 1 }, uFlow: { value: 0 }, uDash: { value: d.dash ?? 0 }, uLen: { value: L / W }, uOutline: { value: d.outline ? 1 : 0 } },
    vertexShader: `${FOG_PARS_VERT} varying vec2 vUv; void main(){ vUv = uv; vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${NOISE} ${FOG_PARS_FRAG} uniform vec3 uFill, uRail; uniform float uRailW, uOpacity, uFlow, uDash, uLen, uOutline; varying vec2 vUv;
      void main(){
        float v = vUv.y; float edge = min(v, 1.0 - v);
        if (uOutline > 0.5 && edge > uRailW) discard; // outline: solo los rieles (flecha de contorno)
        vec3 col = uFill * (0.85 + 0.25 * fbm2(vec2(vUv.x * uLen * 2.0, v * 3.0)));
        float rail = step(edge, uRailW) - step(edge, uRailW * 0.38) * 0.0;
        float inner = step(uRailW * 0.55, edge) * step(edge, uRailW);
        col = mix(col, uRail, step(edge, uRailW) * (1.0 - inner * 0.75));
        if (uDash > 0.0) { float s = fract(vUv.x * uLen / uDash - uFlow); col *= mix(1.0, 0.75, step(0.5, s)); }
        float a = uOpacity * smoothstep(0.0, 0.02, vUv.x);
        gl_FragColor = vec4(col, a);
        ${FOG_FRAG}
      }`,
  });
  const mesh = new THREE.Mesh(geo, mat); mesh.renderOrder = d.order ?? 20; mesh.frustumCulled = false;
  let lastP = -1;
  const build = p => {
    const Lp = Math.max(1e-4, L * p); const hl = Math.min(headLen, Lp * 0.6); const shaft = Lp - hl;
    const ss = []; const ns = N - 1;
    for (let i = 0; i <= ns; i++) ss.push([shaft * i / ns, W / 2]);
    ss.push([shaft, headW / 2], [shaft + hl * 0.5, headW / 4], [Lp, 0.0001], [Lp, 0.0001]);
    let k = 0;
    for (const [sd, hw] of ss.slice(0, N + 4)) {
      const u = clamp(sd / L, 0, 1); const pt = curve.getPointAt(u), T = curve.getTangentAt(u);
      const up = upOf(world, pt); const side = new THREE.Vector3().crossVectors(T, up).normalize();
      const a = pt.clone().addScaledVector(side, hw), b = pt.clone().addScaledVector(side, -hw);
      pos.set([a.x, a.y, a.z], k * 6); pos.set([b.x, b.y, b.z], k * 6 + 3);
      uvA.set([sd / L, 0], k * 4); uvA.set([sd / L, 1], k * 4 + 2);
      k++;
    }
    geo.attributes.position.needsUpdate = true; geo.attributes.uv.needsUpdate = true; geo.computeBoundingSphere();
  };
  return {
    obj: mesh, fixed: world.kind === 'globe',
    update(lt) {
      const sn = snapshot(d, lt); mesh.visible = sn.alpha > 0.002 && sn.progress > 0.001; if (!mesh.visible) return;
      mat.uniforms.uOpacity.value = sn.alpha; mat.uniforms.uFlow.value = lt * (d.flow ?? 0);
      const p = clamp(sn.progress, 0, 1); if (Math.abs(p - lastP) > 1e-4) { build(p); lastP = p; }
      if (world.kind !== 'globe' && d.at) { mesh.matrixAutoUpdate = false; mesh.matrix.makeTranslation(...(Array.isArray(sn.at) ? sn.at : [0, 0, 0])); mesh.matrixWorldNeedsUpdate = true; }
    },
  };
}

// ── front: línea de frente punteada (chevrones negros que aparecen en orden).
export async function front(def, world) {
  const d = prep(def);
  const alt = d.alt ?? (world.kind === 'globe' ? 0.07 : 0.02);
  const pts = pathPoints(world, d.path, alt); const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  const L = curve.getLength(); const step = d.spacing ?? (world.kind === 'screen' ? 40 : 0.6); const n = Math.max(2, Math.floor(L / step));
  const S = d.size ?? step * 0.55;
  const P = [], U = [];
  for (let i = 0; i < n; i++) {
    const u = (i + 0.5) / n; const p = curve.getPointAt(u), T = curve.getTangentAt(u); const up = upOf(world, p); const side = new THREE.Vector3().crossVectors(T, up).normalize();
    const tip = p.clone().addScaledVector(T, S * 0.6), l = p.clone().addScaledVector(T, -S * 0.4).addScaledVector(side, S * 0.55), r = p.clone().addScaledVector(T, -S * 0.4).addScaledVector(side, -S * 0.55), m = p.clone().addScaledVector(T, -S * 0.05);
    for (const q of [tip, l, m, tip, m, r]) { P.push(q.x, q.y, q.z); U.push(u); }
  }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); geo.setAttribute('aU', new THREE.Float32BufferAttribute(U, 1));
  const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide,
    uniforms: { ...world.fog, uColor: { value: color(d.color || '#151515') }, uOpacity: { value: 1 }, uP: { value: 1 } },
    vertexShader: `${FOG_PARS_VERT} attribute float aU; varying float vU; void main(){ vU = aU; vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${FOG_PARS_FRAG} uniform vec3 uColor; uniform float uOpacity, uP; varying float vU; void main(){ if (vU > uP) discard; gl_FragColor = vec4(uColor, uOpacity); ${FOG_FRAG} }` });
  const mesh = new THREE.Mesh(geo, mat); mesh.renderOrder = d.order ?? 22; mesh.frustumCulled = false;
  return { obj: mesh, fixed: true, update(lt) { const sn = snapshot(d, lt); mesh.visible = sn.alpha > 0.002; mat.uniforms.uOpacity.value = sn.alpha; mat.uniforms.uP.value = sn.progress; } };
}
void life; void sample;

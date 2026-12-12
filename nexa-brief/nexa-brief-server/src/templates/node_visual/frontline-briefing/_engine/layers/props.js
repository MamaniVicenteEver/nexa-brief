// Frontline · piezas de utilería 3D y de imprenta: bomba de petróleo (pumpjack), oleoductos (pipes),
// bombas y proyectiles (ordnance), bandera plana (flagplane), periódico (newspaper) y collage de esquirlas (shards).
// Todo se controla por JSON; las medidas van en unidades del mundo (px de diseño en el mundo screen).
import * as THREE from '../vendor/three.module.js';
import { imageMaterial, color } from '../core/materials.js';
import { FOG_PARS_VERT, FOG_VERT, FOG_PARS_FRAG, FOG_FRAG } from '../core/glsl.js';
import { sample, ease, rng, DEG, clamp } from '../core/anim.js';
import { prep, standard, aspectOf } from './common.js';
import { flagCanvas } from './objects.js';
import { distress } from '../core/text.js';

const canvasTex = c => { const t = new THREE.CanvasTexture(c); t.anisotropy = 4; t.needsUpdate = true; return t; };

// Material sólido con luz simple, borde de contorno y niebla del mundo (siluetas y metal gris).
function solidMaterial(fog, { color: c = '#121212', light = 0.55, rim = 0.25, spec = 0.0, ambient = 0.45 } = {}) {
  return new THREE.ShaderMaterial({
    transparent: true,
    uniforms: { ...fog, uColor: { value: color(c) }, uOpacity: { value: 1 }, uLight: { value: light }, uRim: { value: rim }, uSpec: { value: spec }, uAmb: { value: ambient } },
    vertexShader: `${FOG_PARS_VERT} varying vec3 vN; varying vec3 vV;
      void main(){ vN = normalize(normalMatrix * normal); vec4 mvPosition = modelViewMatrix * vec4(position,1.0); vV = -mvPosition.xyz; gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${FOG_PARS_FRAG} uniform vec3 uColor; uniform float uOpacity, uLight, uRim, uSpec, uAmb; varying vec3 vN; varying vec3 vV;
      void main(){
        vec3 n = normalize(vN), v = normalize(vV), l = normalize(vec3(-0.35, 0.8, 0.5));
        float lam = max(dot(n, l), 0.0), rim = pow(1.0 - max(dot(n, v), 0.0), 2.5);
        float sp = pow(max(dot(reflect(-l, n), v), 0.0), 18.0);
        vec3 col = uColor * (uAmb + uLight * lam) + vec3(uRim * rim) * 0.5 + vec3(uSpec * sp);
        gl_FragColor = vec4(col, uOpacity);
        ${FOG_FRAG}
      }`,
  });
}

// ── pumpjack: bomba de varilla («caballito») con balancín, cabeza de caballo, manivela y contrapeso.
// speed = ciclos por segundo, amp = grados del balancín, phase 0..1. rows = {count, dx, dz, jitter} repite la
// máquina en fila con fases distintas. progress (0..1) la hace subir desde el suelo.
export async function pumpjack(def, world) {
  const d = prep(def);
  const mat = solidMaterial(world.fog, { color: d.color || '#0e0e0e', light: d.light ?? 0.25, rim: d.rim ?? 0.12, ambient: 0.9 });
  const rows = d.rows || { count: 1 };
  const group = new THREE.Group();
  const box = (w, h, dd) => new THREE.BoxGeometry(w, h, dd);
  const units = [];
  const r = rng(d.seed ?? 4);
  for (let i = 0; i < (rows.count ?? 1); i++) {
    const unit = new THREE.Object3D(); // Object3D: un Group anidado reiniciaría el orden de dibujo de la capa
    unit.position.set(i * (rows.dx ?? 0) + (r() - 0.5) * (rows.jitter ?? 0), 0, i * (rows.dz ?? -9));
    unit.rotation.y = (rows.yaw ?? 0) * DEG + (r() - 0.5) * (rows.jitterYaw ?? 0) * DEG;
    const add = (geo, x, y, z, rz = 0, parent = unit) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.z = rz; parent.add(m); return m; };
    add(box(8.4, 0.35, 1.6), 0, 0.17, 0);                               // patín
    // poste sansón: caballete en A abierto a lo largo del balancín, con travesaños (silueta de perfil)
    for (const z of [0.45, -0.45]) {
      add(box(0.2, 4.9, 0.2), -0.85, 2.3, z, -0.36);
      add(box(0.2, 4.9, 0.2), 0.85, 2.3, z, 0.36);
      for (const [y, w] of [[1.1, 2.6], [2.3, 1.7], [3.4, 0.9]]) add(box(w, 0.14, 0.14), 0, y, z);
    }
    add(box(0.28, 0.28, 1.4), 0, 4.45, 0);                               // eje
    add(box(0.9, 1.2, 0.9), 2.7, 0.75, 0);                               // reductor
    add(new THREE.CylinderGeometry(0.14, 0.14, 2.2, 6), -3.6, 1.1, 0);  // varilla del pozo
    add(box(0.9, 0.6, 0.9), -3.6, 0.3, 0);                               // cabezal del pozo
    const beam = new THREE.Object3D(); beam.position.set(0, 4.55, 0); unit.add(beam);
    add(box(7.6, 0.3, 0.26), -0.6, 0.12, 0, 0, beam);                    // balancín
    const head = new THREE.Shape(); head.moveTo(0.2, 0.55); head.absarc(0.2, -0.25, 0.8, Math.PI * 0.5, Math.PI * 1.45, false); head.lineTo(0.45, -0.95); head.lineTo(0.45, 0.55); head.closePath();
    const hg = new THREE.ExtrudeGeometry(head, { depth: 0.32, bevelEnabled: false }); hg.translate(0, 0, -0.16);
    add(hg, -4.2, 0.1, 0, 0, beam);                                      // cabeza de caballo
    add(new THREE.CylinderGeometry(0.03, 0.03, 3.4, 4), -5.25, -1.6, 0, 0, beam); // brida
    const crank = new THREE.Object3D(); crank.position.set(2.9, 1.7, 0); unit.add(crank);
    add(box(2.2, 0.36, 0.2), 0.8, 0, 0.7, 0, crank);                     // brazo de manivela
    add(new THREE.CylinderGeometry(0.6, 0.6, 0.22, 14), 1.6, 0, 0.78, 0, crank).rotation.x = Math.PI / 2; // contrapeso
    const pitman = add(box(0.12, 3.0, 0.12), 3.0, 3.0, 0.7);            // biela
    units.push({ unit, beam, crank, pitman, phase: (d.phase ?? 0) + (rows.phaseStep ?? 0.17) * i + r() * (rows.phaseJitter ?? 0.05) });
    group.add(unit);
  }
  const upd = standard(world, d, group, [mat]);
  return {
    obj: group,
    update(lt) {
      const s = upd(lt); if (!group.visible) return;
      const rise = Math.max(0, Math.min(1, s.progress ?? 1));
      for (const u of units) {
        const a = 2 * Math.PI * (lt * (d.speed ?? 0.35) + u.phase);
        u.beam.rotation.z = Math.sin(a) * (d.amp ?? 16) * DEG;
        u.crank.rotation.z = a;
        u.pitman.rotation.z = Math.sin(a) * 0.12;
        u.unit.position.y = -(1 - ease('out', rise)) * 7;
      }
    },
  };
}

// ── pipes: oleoductos paralelos tendidos hacia el fondo (eje -Z). count, spacing, length, radius;
// progress (0..1) los levanta desde franjas planas hasta tubos completos (las franjas rojas de la bandera).
export async function pipes(def, world) {
  const d = prep(def);
  const mat = solidMaterial(world.fog, { color: d.color || '#2a2a2a', light: d.light ?? 1.1, rim: d.rim ?? 0.55, spec: d.spec ?? 0.7, ambient: d.ambient ?? 0.18 });
  const flatMat = new THREE.MeshBasicMaterial({ color: color(d.flatColor || '#8e1b24'), transparent: true });
  const n = d.count ?? 7, sp = d.spacing ?? 2.2, len = d.length ?? 200, rad = d.radius ?? 0.7;
  const group = new THREE.Group(); const tubes = [];
  for (let i = 0; i < n; i++) {
    const x = (i - (n - 1) / 2) * sp;
    const geo = new THREE.CylinderGeometry(rad, rad, len, 28, 1, true); geo.rotateX(Math.PI / 2); geo.translate(0, 0, -len / 2);
    const tube = new THREE.Mesh(geo, mat); tube.position.x = x; group.add(tube);
    const stripe = new THREE.Mesh(new THREE.PlaneGeometry(rad * 2, len), flatMat); stripe.rotation.x = -Math.PI / 2; stripe.position.set(x, 0.01, -len / 2); group.add(stripe);
    tubes.push({ tube, stripe });
  }
  const upd = standard(world, d, group, [mat]);
  return {
    obj: group,
    update(lt) {
      const s = upd(lt); if (!group.visible) return;
      const p = ease('inOut', Math.max(0, Math.min(1, s.progress ?? 1)));
      for (const { tube, stripe } of tubes) {
        tube.scale.set(1, Math.max(0.02, p), 1); tube.position.y = rad * p * 0.9; tube.visible = p > 0.01;
        stripe.material.opacity = 1 - p;
      }
    },
  };
}

// ── ordnance: bomba de aviación, proyectil o fuselaje torneado (perfil de revolución) con aletas.
// kind = bomb | shell | fuselage; length, radius; spin = grados por segundo alrededor de su eje.
const PROFILES = {
  bomb: [[0, 0], [0.38, 0.02], [0.62, 0.08], [0.78, 0.18], [0.9, 0.32], [0.97, 0.5], [1, 0.62], [1, 0.78], [0.9, 0.86], [0.55, 0.93], [0.3, 0.97], [0.3, 1.0]],
  shell: [[0, 0], [0.12, 0.05], [0.35, 0.16], [0.62, 0.3], [0.82, 0.42], [0.94, 0.5], [1, 0.56], [1, 0.95], [0.92, 0.98], [0.92, 1.0]],
  fuselage: [[0, 0], [0.55, 0.03], [0.85, 0.1], [1, 0.22], [1, 0.55], [0.85, 0.75], [0.55, 0.9], [0.25, 1.0]],
};
export async function ordnance(def, world) {
  const d = prep(def); const kind = PROFILES[d.kind] ? d.kind : 'bomb';
  const L = d.length ?? 4, Rr = d.radius ?? L * 0.13;
  const mat = solidMaterial(world.fog, { color: d.color || '#8a8a87', light: d.light ?? 0.55, rim: d.rim ?? 0.3, spec: d.spec ?? 0.25, ambient: 0.42 });
  const pts = PROFILES[kind].map(([rr, y]) => new THREE.Vector2(Math.max(0.001, rr * Rr), (y - 0.5) * L));
  const body = new THREE.Mesh(new THREE.LatheGeometry(pts, 40), mat);
  const spinGroup = new THREE.Object3D(); spinGroup.add(body);
  const fins = d.fins ?? (kind === 'bomb' ? 4 : kind === 'fuselage' ? 1 : 0);
  for (let i = 0; i < fins; i++) {
    const fin = new THREE.Mesh(new THREE.BoxGeometry(0.04 * L, 0.2 * L, Rr * (kind === 'fuselage' ? 2.2 : 1.6)), mat);
    fin.position.set(0, 0.4 * L, 0); fin.rotation.y = i * Math.PI * 2 / Math.max(1, fins);
    fin.translateZ(Rr * (kind === 'fuselage' ? 1.0 : 0.6)); if (kind === 'fuselage') { fin.rotation.y = 0; fin.position.set(0, 0.42 * L, Rr * 1.1); }
    spinGroup.add(fin);
  }
  if (kind === 'fuselage' && d.wings !== false) {
    const wing = new THREE.Mesh(new THREE.BoxGeometry(L * 1.1, L * 0.16, Rr * 0.18), mat); wing.position.set(0, -0.08 * L, 0); spinGroup.add(wing);
  }
  // la pieza se modela vertical (nariz hacia abajo): tilt/heading/roll de la capa la orientan
  const group = new THREE.Group(); group.add(spinGroup);
  const upd = standard(world, d, group, [mat]);
  return { obj: group, update(lt) { upd(lt); if (group.visible) spinGroup.rotation.y = (d.spin ?? 0) * lt * DEG; } };
}

// ── flagplane: bandera plana (sin tela) para suelos y telones; flag = id de catálogo o design propio.
export async function flagplane(def, world) {
  const d = prep(def), A = world.engine.assets; const flags = world.engine.presets?.flags ?? {};
  const preset = flags[d.flag]; const design = preset ? { ...preset.design, ...d.design } : (d.design || {});
  const w = d.w ?? 40, h = d.h ?? (preset?.aspect ? w / preset.aspect : w * 0.53);
  const cv = await flagCanvas(A, design, 1536, Math.round(1536 * h / w));
  if (d.distress) distress(cv.getContext('2d'), cv.width, cv.height, d.distress, d.seed ?? 9);
  const mat = imageMaterial(world.fog, canvasTex(cv), { aspect: w / h, depthWrite: false, gray: d.gray ?? 0, contrast: d.contrast ?? 1, brightness: d.brightness ?? 1 });
  const geo = new THREE.PlaneGeometry(w, h); const pv = d.pivot || 'center';
  geo.translate(pv.includes('left') ? w / 2 : pv.includes('right') ? -w / 2 : 0, pv.includes('bottom') ? h / 2 : pv.includes('top') ? -h / 2 : 0, 0);
  const group = new THREE.Group(); group.add(new THREE.Mesh(geo, mat));
  return { obj: group, update: standard(world, d, group, [mat]) };
}

// ── newspaper: portada de periódico compuesta (cabecera, titular, subtítulos, columnas y fotos).
// photos: [{image, x, y, w, h}] en fracciones de la página; columns = número de columnas de texto.
export async function newspaper(def, world) {
  const d = prep(def), A = world.engine.assets;
  const W = 1400, H = Math.round(W * (d.ratio ?? 1.3)); const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
  const r = rng(d.seed ?? 11); const ink = d.ink || '#1b1a18';
  g.fillStyle = d.paper || '#e6e1d6'; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 2600; i++) { g.fillStyle = `rgba(80,70,55,${r() * 0.06})`; g.fillRect(r() * W, r() * H, 2 + r() * 6, 1 + r() * 3); }
  const font = (id, size) => A.css(id, size);
  g.fillStyle = ink; g.textBaseline = 'top';
  // cabecera
  g.font = font('type', 22); g.fillText(d.dateline || 'VOL. XVII', 40, 24); const right = d.price || '5 CENTS'; g.fillText(right, W - 40 - g.measureText(right).width, 24);
  g.fillRect(40, 56, W - 80, 3);
  if (d.masthead) { g.font = font('slab', 86); const mw = g.measureText(d.masthead).width; g.fillText(d.masthead, (W - mw) / 2, 66); g.fillRect(40, 168, W - 80, 2); }
  const top = d.masthead ? 180 : 70;
  // titular a lo ancho
  const head = String(d.headline || 'HEADLINE').toUpperCase();
  let hs = 170; g.font = font('impact', hs); while (g.measureText(head).width > W - 80 && hs > 40) { hs -= 4; g.font = font('impact', hs); }
  g.fillText(head, (W - g.measureText(head).width) / 2, top); const y0 = top + hs * 1.08; g.fillRect(40, y0, W - 80, 4);
  // subtítulos (dos columnas)
  const subs = d.subheads || [];
  subs.forEach((s, i) => {
    const x = i % 2 ? W * 0.52 : 40, colW = W * 0.46; g.font = font('display', 52);
    let y = y0 + 20; const words = String(s).split(' '); let line = '';
    for (const w of words) { const test = line ? line + ' ' + w : w; if (g.measureText(test).width > colW && line) { g.fillText(line, x, y); y += 58; line = w; } else line = test; }
    if (line) g.fillText(line, x, y);
  });
  const bodyTop = y0 + 20 + 58 * 2 + 30;
  // columnas de texto (líneas grises con palabras simuladas)
  const cols = d.columns ?? 6, gap = 18, cw = (W - 80 - gap * (cols - 1)) / cols;
  for (let k = 0; k < cols; k++) {
    const x = 40 + k * (cw + gap); if (k) g.fillRect(x - gap / 2, bodyTop, 1, H - bodyTop - 40);
    // texto corrido simulado con letras reales (se lee como prensa, sin contenido inventado legible)
    g.font = font(d.bodyFont || 'type', 15); g.fillStyle = ink; const abc = 'etaoinshrdlucmfwypvbgkjqxz';
    for (let y = bodyTop; y < H - 50; y += 19) {
      let line = ''; while (g.measureText(line).width < cw - 14) { let w = ''; const n = 2 + Math.floor(r() * 8); for (let q = 0; q < n; q++) w += abc[Math.floor((r() ** 1.8) * abc.length)]; line += w + ' '; }
      g.globalAlpha = 0.65 + r() * 0.3; g.fillText(line.trim(), x, y); g.globalAlpha = 1;
    }
  }
  // fotos
  for (const p of d.photos || []) {
    const im = await A.loadImage(A.resolve(p.image)); const x = p.x * W, y = p.y * H, w = p.w * W, h = p.h * H;
    g.fillStyle = d.paper || '#e6e1d6'; g.fillRect(x - 8, y - 8, w + 16, h + 16);
    if (im) { const s = Math.max(w / im.naturalWidth, h / im.naturalHeight); g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); g.filter = 'grayscale(1) contrast(1.15)'; g.drawImage(im, x + (w - im.naturalWidth * s) / 2, y + (h - im.naturalHeight * s) / 2, im.naturalWidth * s, im.naturalHeight * s); g.restore(); g.filter = 'none'; }
    g.strokeStyle = ink; g.lineWidth = 2; g.strokeRect(x, y, w, h);
  }
  if (d.distress !== 0) distress(g, W, H, d.distress ?? 0.25, d.seed ?? 11);
  const ww = d.w ?? 1400, hh = ww * H / W;
  const mat = imageMaterial(world.fog, canvasTex(c), { aspect: ww / hh, depthWrite: false, contrast: d.contrast ?? 1.05, brightness: d.brightness ?? 1, gray: 1 });
  const group = new THREE.Group(); group.add(new THREE.Mesh(new THREE.PlaneGeometry(ww, hh), mat));
  return { obj: group, update: standard(world, d, group, [mat]) };
}

// ── shards: esquirlas de vidrio con archivo dentro. shards = [{points:[[x,y]...], image, t, from:{offset,roll,scale}}]
// en px de diseño; tint/gray dan el tono (teal en la referencia). edge dibuja un filo claro.
export async function shards(def, world) {
  const d = prep(def), A = world.engine.assets; const group = new THREE.Group(); const items = [];
  for (const [i, sh] of (d.shards || []).entries()) {
    const pts = sh.points || []; if (pts.length < 3) continue;
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]); const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, bw = x1 - x0, bh = y1 - y0;
    const shape = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x - cx, y - cy)));
    const geo = new THREE.ShapeGeometry(shape); const uv = geo.getAttribute('uv'); const pos = geo.getAttribute('position');
    for (let k = 0; k < pos.count; k++) uv.setXY(k, (pos.getX(k) + bw / 2) / bw, (pos.getY(k) + bh / 2) / bh);
    const tex = sh.image ? await A.texture(sh.image) : null; const ar = aspectOf(tex), sa = bw / bh;
    const mat = imageMaterial(world.fog, tex, { aspect: sa, depthWrite: false, gray: sh.gray ?? d.gray ?? 1, contrast: sh.contrast ?? d.contrast ?? 1.15, brightness: sh.brightness ?? d.brightness ?? 1, tint: sh.tint ?? d.tint, tintAmount: d.tintAmount ?? 1, border: 0 });
    if (tex) { const zx = sa > ar ? 1 : ar / sa, zy = sa > ar ? sa / ar : 1; mat.uniforms.uUV.value.set(zx * (sh.zoom ?? 1), zy * (sh.zoom ?? 1), sh.pan?.[0] ?? 0, sh.pan?.[1] ?? 0); }
    const mesh = new THREE.Mesh(geo, mat); const node = new THREE.Object3D(); node.add(mesh); // sin Group: conserva el orden de la capa
    if (d.edge !== false) {
      const edgePts = [...pts, pts[0]].map(([x, y]) => new THREE.Vector3(x - cx, y - cy, 0.5));
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(edgePts), new THREE.LineBasicMaterial({ color: color(d.edgeColor || '#dfe8e6'), transparent: true, opacity: 0.7 }));
      node.add(line); node.userData.line = line;
    }
    node.position.set(cx, cy, sh.z ?? i * 0.5); group.add(node);
    const video = tex?.userData?.video;
    items.push({ node, mat, t: sh.t ?? i * 0.08, from: sh.from || d.from || { offset: [220, -120, 0], roll: -12, scale: 0.85 }, cx, cy, video, tex, sh });
  }
  const upd = standard(world, d, group, items.map(it => it.mat));
  return {
    obj: group,
    update(lt, t) {
      const s = upd(lt); if (!group.visible) return;
      for (const it of items) {
        const k = ease(d.ease || 'expoOut', (lt - it.t) / (d.dur ?? 0.45)); const f = it.from;
        it.node.visible = lt >= it.t;
        it.node.position.set(it.cx + (f.offset?.[0] ?? 0) * (1 - k), it.cy + (f.offset?.[1] ?? 0) * (1 - k), it.node.position.z);
        it.node.rotation.z = (f.roll ?? 0) * (1 - k) * DEG; it.node.scale.setScalar(1 + ((f.scale ?? 1) - 1) * (1 - k));
        it.mat.uniforms.uOpacity.value = s.alpha * Math.min(1, k * 1.4); it.mat.uniforms.uTime.value = t;
        if (it.node.userData.line) it.node.userData.line.material.opacity = 0.7 * s.alpha * k;
        if (it.video && it.node.visible) { world.engine.wantMedia(it.video, Math.min((it.sh.videoStart ?? 0) + Math.max(0, lt - it.t), Math.max(0, (it.video.duration || 0) - 0.04))); it.tex.needsUpdate = true; }
      }
    },
  };
}

// ── rig: figura hecha de partes PNG que se mueven por separado (bomba de petróleo, avión que se arma, maquinaria).
// size = [ancho, alto] de la imagen original en px; w = ancho en el mundo; el origen del rig es el centro inferior.
// parts = [{image, rect: [x, y, w, h] (px, y hacia abajo), pivot: [x, y] (centro de giro), order,
//           swing: {amp grados, speed Hz, phase}, spin: grados/s, follow: {part, at: [x, y], axis: 'x'|'y'|'xy'},
//           from: {at, dur, offset: [x, y] px (y hacia arriba), roll, ease}}]
// rows = {count, dx, dz, jitter, yaw, phaseStep, phaseJitter, scaleJitter}: repite la figura en fila; progress la levanta del suelo.
export async function rig(def, world) {
  const d = prep(def), A = world.engine.assets;
  const [W0, H0] = d.size; const S = (d.w ?? W0) / W0;
  const rows = d.rows || { count: 1 }; const r = rng(d.seed ?? 3);
  const group = new THREE.Group(); const mats = []; const units = [];
  const texs = await Promise.all(d.parts.map(part => A.texture(part.image)));
  for (let u = 0; u < (rows.count ?? 1); u++) {
    const unit = new THREE.Object3D(); // Object3D: no reinicia el orden de dibujo de la capa
    unit.position.set(u * (rows.dx ?? 0) + (r() - 0.5) * (rows.jitter ?? 0), 0, u * (rows.dz ?? 0));
    unit.rotation.y = (rows.yaw ?? 0) * DEG; unit.scale.setScalar(1 + (r() - 0.5) * (rows.scaleJitter ?? 0));
    const nodes = [];
    d.parts.forEach((part, i) => {
      const [rx, ry, rw, rh] = part.rect; const [px, py] = part.pivot ?? [rx + rw / 2, ry + rh / 2];
      const mat = imageMaterial(world.fog, texs[i], { aspect: rw / rh, depthWrite: false, color: part.color ?? d.color, gray: part.gray ?? d.gray ?? 0,
        contrast: part.contrast ?? d.contrast ?? 1, brightness: part.brightness ?? d.brightness ?? 1 });
      if (d.depthTest === false) mat.depthTest = false;
      const geo = new THREE.PlaneGeometry(rw * S, rh * S); geo.translate((rx + rw / 2 - px) * S, -(ry + rh / 2 - py) * S, 0);
      const mesh = new THREE.Mesh(geo, mat); mesh.renderOrder = part.order ?? i;
      const node = new THREE.Object3D(); node.add(mesh);
      const base = [(px - W0 / 2) * S, (H0 - py) * S, (part.z ?? 0) * S];
      node.position.set(...base); unit.add(node); mats.push(mat);
      nodes.push({ node, base, pivot: [px, py], part, phase: (d.phase ?? 0) + u * (rows.phaseStep ?? 0.17) + r() * (rows.phaseJitter ?? 0) });
    });
    group.add(unit); units.push(nodes);
  }
  const angle = (n, lt) => {
    const sw = n.part.swing; let a = 0;
    if (sw) a += (sw.amp ?? 5) * Math.sin(2 * Math.PI * ((sw.speed ?? 0.4) * lt + (sw.phase ?? 0) + n.phase));
    if (n.part.spin) a += n.part.spin * lt;
    return a;
  };
  const upd = standard(world, d, group, mats);
  return {
    obj: group,
    update(lt) {
      const s = upd(lt); if (!group.visible) return;
      const rise = ease('out', clamp(s.progress ?? 1, 0, 1));
      for (const nodes of units) {
        const ang = nodes.map(n => angle(n, lt));
        nodes.forEach((n, i) => {
          let [x, y, z] = n.base; let a = ang[i];
          const f = n.part.follow;
          if (f && nodes[f.part]) {
            const m = nodes[f.part], th = ang[f.part] * DEG, dx = f.at[0] - m.pivot[0], dy = -(f.at[1] - m.pivot[1]);
            const qx = dx * Math.cos(th) - dy * Math.sin(th), qy = dx * Math.sin(th) + dy * Math.cos(th);
            if (f.axis !== 'x') y += (qy - dy) * S;
            if (f.axis !== 'y') x += (qx - dx) * S;
          }
          const fr = n.part.from;
          if (fr) {
            const k = ease(fr.ease || 'out', (lt - (fr.at ?? 0)) / Math.max(1e-3, fr.dur ?? 0.5));
            x += (fr.offset?.[0] ?? 0) * S * (1 - k); y += (fr.offset?.[1] ?? 0) * S * (1 - k); a += (fr.roll ?? 0) * (1 - k);
            n.node.visible = lt >= (fr.at ?? 0) - 1e-3;
          }
          n.node.position.set(x, y - (1 - rise) * H0 * S * 1.05, z); n.node.rotation.z = a * DEG;
        });
      }
    },
  };
}

// Frontline · capas de composición: imagen (cover/contain), formas (rect, rayos, cruz-marco, disco, mancha, chevrón), barras diagonales y ciudad low-poly.
import * as THREE from '../vendor/three.module.js';
import { imageMaterial, color, BARS_OPACITY } from '../core/materials.js';
import { distress, roundRect } from '../core/text.js';
import { FOG_PARS_VERT, FOG_VERT, FOG_PARS_FRAG, FOG_FRAG } from '../core/glsl.js';
import { sample, ease, rng, DEG, lerp } from '../core/anim.js';
import { prep, standard, snapshot, aspectOf } from './common.js';
import { sprite, emblemTinted } from './objects.js';

// ── image: en pantalla; fit = cover (llena 1920x1080) | contain | none (usa w/h).
export async function image(def, world) {
  const tex = await world.engine.assets.texture(def.image); const ar = aspectOf(tex);
  const d = { pivot: 'center', ...def };
  const [CW0, CH0] = world.cover || [1920, 1080];
  if (def.fit === 'cover') { const W = def.coverW ?? CW0, H = def.coverH ?? CH0; if (W / H > ar) { d.w = W; d.h = W / ar; } else { d.h = H; d.w = H * ar; } }
  else if (def.fit === 'contain') { const W = def.coverW ?? CW0, H = def.coverH ?? CH0; if (W / H > ar) { d.h = H; d.w = H * ar; } else { d.w = W; d.h = W / ar; } }
  if (d.at === undefined) d.at = [0, 0, 0];
  const layer = await sprite(d, world);
  if (!def.coverPanX) return layer;

  // Continuar el muro a ambos lados sin estirar la textura ni añadir huecos.
  const tiles = [layer.obj.children[0], layer.obj.children[0].clone(), layer.obj.children[0].clone()];
  layer.obj.add(tiles[1], tiles[2]);
  const originX = Array.isArray(d.at) ? (d.at[0] ?? 0) : 0;
  const update = layer.update;
  layer.update = (lt, t) => {
    update(lt, t);
    const center = Math.round((world.camera.matrix.elements[12] - originX) / d.w);
    tiles.forEach((tile, i) => {
      const n = center + i - 1;
      tile.position.x = n * d.w;
      tile.scale.x = Math.abs(n) % 2 ? -1 : 1;
    });
  };
  return layer;
}

const canvasTex = c => { const t = new THREE.CanvasTexture(c); t.anisotropy = 4; t.needsUpdate = true; return t; };

// Dibujo de formas sobre canvas.
async function drawShape(A, d, S) {
  const w = d.w ?? 400, h = d.h ?? (d.kind === 'rect' || d.kind === 'stripe' ? 100 : w);
  const k = Math.min(4, S / Math.max(w, h));
  const c = document.createElement('canvas'); c.width = Math.ceil(w * k); c.height = Math.ceil(h * k); const g = c.getContext('2d');
  const W = c.width, H = c.height, col = d.color || '#a3191b';
  g.fillStyle = col; g.strokeStyle = d.stroke || col;
  switch (d.kind) {
    case 'rect': g.fillRect(0, 0, W, H); break;
    case 'circle': g.beginPath(); g.arc(W / 2, H / 2, Math.min(W, H) / 2 - 2, 0, Math.PI * 2); g.fill(); break;
    case 'ring': g.lineWidth = (d.line ?? 0.06) * W; g.beginPath(); g.arc(W / 2, H / 2, Math.min(W, H) / 2 - g.lineWidth, 0, Math.PI * 2); g.stroke(); break;
    case 'rays': {
      const n = d.count ?? 24, cx = W * (d.center?.[0] ?? 0.5), cy = H * (d.center?.[1] ?? 0.5), R = Math.hypot(W, H);
      const cols = d.colors || [col, 'rgba(0,0,0,0)'];
      for (let i = 0; i < n; i++) { g.fillStyle = cols[i % cols.length]; const a0 = i / n * Math.PI * 2, a1 = (i + (d.duty ?? 0.5)) / n * Math.PI * 2; g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + Math.cos(a0) * R, cy + Math.sin(a0) * R); g.lineTo(cx + Math.cos(a1) * R, cy + Math.sin(a1) * R); g.closePath(); g.fill(); }
      if (d.innerRadius) { g.globalCompositeOperation = 'destination-out'; g.beginPath(); g.arc(cx, cy, d.innerRadius * W, 0, Math.PI * 2); g.fill(); g.globalCompositeOperation = 'source-over'; }
      if (d.fade !== false) { g.globalCompositeOperation = 'destination-in'; const gr = g.createRadialGradient(cx, cy, 0, cx, cy, Math.max(W, H) * 0.62); gr.addColorStop(0, '#000'); gr.addColorStop(0.75, 'rgba(0,0,0,0.85)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'source-over'; }
      break;
    }
    case 'crossframe': {
      // cruz patada (contorno) como marco; line = grosor relativo
      const lw = (d.line ?? 0.035) * W; const m = lw; const cx = W / 2, cy = H / 2, R = Math.min(W, H) / 2 - m, a = R * 0.22, b = R * 0.6;
      const path = new Path2D();
      const arm = rot => { const pts = [[-a, -a], [-b * 0.62, -R], [b * 0.62, -R], [a, -a]]; return pts.map(([x, y]) => [cx + x * Math.cos(rot) - y * Math.sin(rot), cy + x * Math.sin(rot) + y * Math.cos(rot)]); };
      const all = [...arm(0), ...arm(Math.PI / 2), ...arm(Math.PI), ...arm(Math.PI * 1.5)];
      all.forEach(([x, y], i) => (i ? path.lineTo(x, y) : path.moveTo(x, y))); path.closePath();
      if (d.fill) { g.fillStyle = d.fill; g.fill(path); }
      if (d.inner) { g.lineWidth = lw * 1.9; g.strokeStyle = d.inner; g.lineJoin = 'miter'; g.stroke(path); }
      g.lineWidth = lw; g.strokeStyle = d.stroke || '#ece8e0'; g.lineJoin = 'miter'; g.stroke(path);
      break;
    }
    case 'chevron': { g.beginPath(); g.moveTo(0, 0); g.lineTo(W * 0.5, H); g.lineTo(W, 0); g.lineTo(W * 0.75, 0); g.lineTo(W * 0.5, H * 0.55); g.lineTo(W * 0.25, 0); g.closePath(); g.fill(); break; }
    case 'splat': {
      const r = rng(d.seed ?? 3); const cx = W / 2, cy = H / 2; g.beginPath();
      for (let i = 0; i < (d.blobs ?? 14); i++) { const a = r() * 6.28, dd = r() * W * 0.28, rad = W * (0.06 + r() * 0.16); g.moveTo(cx + Math.cos(a) * dd + rad, cy + Math.sin(a) * dd); g.arc(cx + Math.cos(a) * dd, cy + Math.sin(a) * dd, rad, 0, Math.PI * 2); }
      g.fill(); for (let i = 0; i < 40; i++) { const a = r() * 6.28, dd = W * (0.3 + r() * 0.2), rad = W * r() * 0.02 + 1; g.beginPath(); g.arc(cx + Math.cos(a) * dd, cy + Math.sin(a) * dd, rad, 0, 6.28); g.fill(); }
      break;
    }
    case 'streets': {
      if (d.streetMap) {
        const {src} = d.streetMap;
        const file = typeof src === 'string' && src.replace(/^engine:/, '');
        const relative = file && /^(?:[\w.-]+\/)*[\w.-]+\.(?:png|webp|jpe?g|svg)$/.test(file)
          && file.split('/').every(part => part !== '.' && part !== '..');
        const embedded = file && /^data:image\/(?:png|webp|jpeg);base64,/.test(src);
        if (!relative && !embedded) throw new Error('streetMap.src debe referenciar un mapa local preparado');
        const im = await A.loadImage(src);
        if (!im) throw new Error(`Mapa de calles sin recurso: ${src}`);
        const s = Math.max(W / im.naturalWidth, H / im.naturalHeight);
        const iw = s * im.naturalWidth, ih = s * im.naturalHeight;
        g.drawImage(im, (W - iw) / 2, (H - ih) / 2, iw, ih);
        const darkness = d.darkness ?? 0.65;
        if (!Number.isFinite(darkness) || darkness < 0 || darkness > 1) throw new Error('darkness debe estar entre 0 y 1');
        g.fillStyle = `rgba(18,20,23,${darkness})`;
        g.fillRect(0, 0, W, H);
        break;
      }
      const r = rng(d.seed ?? 8); g.fillStyle = d.bg || '#8d8b86'; g.fillRect(0, 0, W, H);
      g.strokeStyle = d.color || '#e9e6df'; g.lineCap = 'round';
      const blocks = d.blocks ?? 26; const cell = W / blocks; const lw = d.line ?? 1;
      for (let i = 0; i <= blocks; i++) { g.lineWidth = (r() < 0.15 ? 3.2 : 1.3) * k * lw; const x = i * cell + (r() - 0.5) * cell * 0.4; g.beginPath(); g.moveTo(x, 0); g.bezierCurveTo(x + (r() - 0.5) * cell * 2, H * 0.33, x + (r() - 0.5) * cell * 2, H * 0.66, x + (r() - 0.5) * cell, H); g.stroke(); }
      for (let j = 0; j <= blocks * H / W; j++) { g.lineWidth = (r() < 0.15 ? 3.2 : 1.3) * k * lw; const y = j * cell + (r() - 0.5) * cell * 0.4; g.beginPath(); g.moveTo(0, y); g.bezierCurveTo(W * 0.33, y + (r() - 0.5) * cell * 2, W * 0.66, y + (r() - 0.5) * cell * 2, W, y + (r() - 0.5) * cell); g.stroke(); }
      for (let i = 0; i < 6; i++) { g.lineWidth = 4.5 * k * lw; g.beginPath(); g.moveTo(r() * W, 0); g.lineTo(r() * W, H); g.stroke(); }
      g.strokeStyle = d.river || '#4f4e4b'; g.lineWidth = 16 * k; g.beginPath(); g.moveTo(0, H * 0.62); g.bezierCurveTo(W * 0.3, H * 0.45, W * 0.55, H * 0.8, W, H * 0.55); g.stroke();
      break;
    }
    case 'emblem': { const em = await emblemTinted(A, d.emblem, Math.min(W, H), d.color); g.drawImage(em, (W - Math.min(W, H)) / 2, (H - Math.min(W, H)) / 2); break; }
    case 'hatch': {
      // rayado de suelo de taller: líneas paralelas inclinadas (angle en grados, gap y line en px de diseño)
      const a = (d.angle ?? 35) * Math.PI / 180, gap = (d.gap ?? 26) * k, lw = (d.line ?? 9) * k, R = Math.hypot(W, H);
      if (d.bg) { g.fillStyle = d.bg; g.fillRect(0, 0, W, H); }
      g.save(); g.translate(W / 2, H / 2); g.rotate(a); g.fillStyle = col;
      for (let x = -R; x < R; x += gap) g.fillRect(x, -R, lw, 2 * R);
      g.restore(); break;
    }
    case 'gate': {
      // visor de proyector o mirilla: negro alrededor de una ventana de esquinas redondeadas con borde suave
      const m = (d.margin ?? 0.06) * Math.min(W, H), r = (d.radius ?? 0.22) * Math.min(W, H), soft = (d.soft ?? 0.03) * Math.min(W, H);
      g.fillStyle = col; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'destination-out';
      g.filter = `blur(${Math.max(0, soft)}px)`; g.fillStyle = '#000'; roundRect(g, m, m, W - 2 * m, H - 2 * m, r); g.fill();
      g.filter = 'none'; g.globalCompositeOperation = 'source-over'; break;
    }
    case 'dial': {
      // esfera de manómetro: anillos y marcas finas (fondo de contadores)
      const cx = W / 2, cy = H / 2, R = Math.min(W, H) / 2 - 4; g.strokeStyle = col; g.lineWidth = (d.line ?? 3) * k;
      for (const f of [1, 0.93, 0.62]) { g.beginPath(); g.arc(cx, cy, R * f, 0, Math.PI * 2); g.stroke(); }
      const n = d.ticks ?? 60;
      for (let i = 0; i <= n; i++) {
        const a = Math.PI * (0.75 + 1.5 * i / n), long = i % 5 === 0, r0 = R * (long ? 0.74 : 0.8);
        g.lineWidth = (long ? 5 : 2) * k; g.beginPath(); g.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0); g.lineTo(cx + Math.cos(a) * R * 0.9, cy + Math.sin(a) * R * 0.9); g.stroke();
      }
      break;
    }
    case 'line': {
      // gráfica de línea: points [[x 0..1, y 0..1], ...] (y hacia arriba), punto en cada extremo
      const pts = (d.points || [[0, 0.5], [1, 0.5]]).map(([x, y]) => [x * W, (1 - y) * H]);
      const lw = (d.line ?? 8) * k; g.lineWidth = lw; g.lineJoin = 'round'; g.lineCap = 'round'; g.strokeStyle = col;
      const pad = lw * 1.6; g.save(); g.translate(pad, pad); g.scale((W - 2 * pad) / W, (H - 2 * pad) / H);
      g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke();
      for (const i of d.dots ?? [0, pts.length - 1]) { const [x, y] = pts[i] || []; if (x === undefined) continue; g.beginPath(); g.arc(x, y, lw * 1.2, 0, Math.PI * 2); g.fill(); }
      g.restore(); break;
    }
    case 'blots': {
      // manchas de tinta altas (siluetas de árbol) en fila: transiciones de fecha
      const r = rng(d.seed ?? 5), n = d.count ?? 5;
      for (let i = 0; i < n; i++) {
        const cx = W * (i + 0.5) / n + (r() - 0.5) * W * 0.04, top = H * (0.08 + r() * 0.12), bw = W / n * (0.7 + r() * 0.25);
        for (let j = 0; j < 90; j++) {
          const yy = top + r() ** 0.7 * H * 0.62, spread = bw * 0.5 * Math.sin(Math.PI * Math.min(1, (yy - top) / (H * 0.6))) ** 0.6;
          const rad = bw * (0.05 + r() * 0.1); g.beginPath(); g.arc(cx + (r() - 0.5) * 2 * spread, yy, rad, 0, Math.PI * 2); g.fill();
        }
        g.fillRect(cx - bw * 0.02, top + H * 0.55, bw * 0.04, H * 0.3);
      }
      break;
    }
    default: g.fillRect(0, 0, W, H);
  }
  if (d.distress) distress(g, W, H, d.distress, d.seed ?? 13);
  return { canvas: c, w, h };
}

// ── shape: forma plana (cualquier mundo). En screen las medidas van en px.
export async function shape(def, world) {
  const d = prep(def); const A = world.engine.assets;
  if (def.fit === 'cover' && world.cover) { d.w = Math.max(d.w ?? 0, world.cover[0] * 1.1); d.h = Math.max(d.h ?? 0, world.cover[1] * 1.1); } // forma a pantalla completa en cualquier aspecto
  const sc = await drawShape(A, d, d.res ?? 1024);
  const mat = imageMaterial(world.fog, canvasTex(sc.canvas), { aspect: sc.w / sc.h, depthWrite: false, blending: d.blending });
  if (d.depthTest === false) mat.depthTest = false;
  const geo = new THREE.PlaneGeometry(sc.w, sc.h); const pv = d.pivot || 'center';
  geo.translate(pv.includes('left') ? sc.w / 2 : pv.includes('right') ? -sc.w / 2 : 0, pv.includes('bottom') ? sc.h / 2 : pv.includes('top') ? -sc.h / 2 : 0, 0);
  const mesh = new THREE.Mesh(geo, mat); const group = new THREE.Group(); group.add(mesh);
  const upd = standard(world, d, group, [mat]);
  return {
    obj: group,
    update(lt) {
      const s = upd(lt);
      if (group.visible && d.reveal === 'wipe') { const p = Math.max(1e-4, Math.min(1, s.progress)); mesh.scale.x = p; mesh.position.x = (p - 1) * sc.w / 2 * (pv.includes('left') ? 0 : pv.includes('right') ? 2 : 1); mat.uniforms.uUV.value.set(1 / p, 1, 0.5 * p - 0.5, 0); }
    },
  };
}

// ── bars: barras diagonales que cruzan la pantalla (rojo/negro), cada una con su desfase.
export async function bars(def, world) {
  const d = prep(def); const r = rng(d.seed ?? 5);
  const list = d.bars || Array.from({ length: d.count ?? 6 }, (_, i) => ({ color: (d.colors || ['#a3191b', '#0e0e0e'])[i % (d.colors?.length || 2)], y: lerp(-500, 500, (i + 0.5) / (d.count ?? 6)) + (r() - 0.5) * 80, thickness: (d.thickness ?? 90) * (0.6 + r() * 0.8), delay: r() * (d.stagger ?? 0.25), dir: i % 2 ? -1 : 1 }));
  const bands = list.map(b => ({ ...b, bottom: b.y - b.thickness / 2, top: b.y + b.thickness / 2 }));
  const sorted = [...bands].sort((a, b) => a.y - b.y);
  for (let i = 1; i < sorted.length; i++) {
    const lower = sorted[i - 1], upper = sorted[i];
    // Los dos colores comparten el borde para que el alfa se aplique una sola vez.
    const seam = upper.bottom > lower.top ? (lower.top + upper.bottom) / 2 : upper.bottom;
    lower.top = seam;
    upper.bottom = seam;
  }
  const group = new THREE.Group();
  const len = d.length ?? 3400;
  if (!bands.length) return { obj: group, update() {} };

  const bounds = bands.map(b => new THREE.Vector2(b.bottom, b.top));
  const colors = bands.map(b => color(b.color || '#ffffff'));
  const centers = new Float32Array(bands.length);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, depthTest: d.depthTest !== false, side: THREE.DoubleSide,
    defines: { BAR_COUNT: bands.length },
    uniforms: {
      ...world.fog, uOpacity: { value: 1 }, uHalfLength: { value: len / 2 },
      uBounds: { value: bounds }, uColors: { value: colors }, uCenters: { value: centers },
    },
    vertexShader: `${FOG_PARS_VERT} varying vec2 vBar;
      void main() {
        vBar = position.xy;
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        gl_Position = projectionMatrix * mvPosition;
        ${FOG_VERT}
      }`,
    fragmentShader: `${FOG_PARS_FRAG} varying vec2 vBar;
      uniform float uOpacity, uHalfLength, uCenters[BAR_COUNT];
      uniform vec2 uBounds[BAR_COUNT];
      uniform vec3 uColors[BAR_COUNT];
      void main() {
        vec2 aa = max(fwidth(vBar) * 0.5, vec2(0.001));
        vec3 hue = vec3(0.0);
        float coverage = 0.0;
        for (int i = 0; i < BAR_COUNT; i++) {
          vec2 edge = uBounds[i];
          float across = smoothstep(edge.x-aa.y, edge.x+aa.y, vBar.y)
                       - smoothstep(edge.y-aa.y, edge.y+aa.y, vBar.y);
          float along = 1.0 - smoothstep(uHalfLength-aa.x, uHalfLength+aa.x, abs(vBar.x-uCenters[i]));
          float weight = across * along;
          hue += uColors[i] * weight;
          coverage += weight;
        }
        if (coverage < 0.003) discard;
        gl_FragColor = vec4(hue / coverage, uOpacity * min(coverage, 1.0));
        ${FOG_FRAG}
      }`,
  });
  const bottom = sorted[0].bottom;
  const top = sorted.at(-1).top;
  const geo = new THREE.PlaneGeometry(4 * len + 1000, top - bottom + 64);
  geo.translate(0, (bottom + top) / 2, 0);
  group.add(new THREE.Mesh(geo, mat));

  const upd = standard(world, { ...d, opacity: d.opacity ?? BARS_OPACITY, roll: d.angle ?? 28 }, group, [mat]);
  return {
    obj: group,
    update(lt) {
      upd(lt); if (!group.visible) return;
      for (let i = 0; i < bands.length; i++) {
        const b = bands[i];
        const kin = ease(d.ease || 'expoOut', (lt - (d.inAt ?? 0) - b.delay) / (d.dur ?? 0.45));
        const kout = d.outAt !== undefined ? ease('expoIn', (lt - d.outAt - b.delay) / (d.dur ?? 0.45)) : 0;
        centers[i] = (b.dir ?? 1) * (-(1 - kin) * (len + 400) + kout * (len + 400));
      }
    },
  };
}

// ── city: ciudad low-poly blanca procedural (vista cenital o rasante) con estandartes rojos.
export async function city(def, world) {
  const d = prep(def); const r = rng(d.seed ?? 11);
  const [CW, CD] = d.size ?? [60, 60]; const bw = d.block ?? 6, st = d.street ?? 1.6; const [hmin, hmax] = d.heights ?? [0.8, 3.2];
  const P = [], N = [], C = [];
  const box = (x, z, w, dd, h, shade = 1) => {
    const g = new THREE.BoxGeometry(w, h, dd); g.translate(x, h / 2, z); const p = g.attributes.position.array, n = g.attributes.normal.array, ix = g.index.array;
    for (const i of ix) { P.push(p[i * 3], p[i * 3 + 1], p[i * 3 + 2]); N.push(n[i * 3], n[i * 3 + 1], n[i * 3 + 2]); C.push(shade); }
  };
  const banners = [];
  for (let x = -CW / 2; x < CW / 2; x += bw + st) for (let z = -CD / 2; z < CD / 2; z += bw + st) {
    if (r() > (d.density ?? 0.9)) continue;
    const sub = r() < 0.5 ? 2 : 3; const sw = bw / sub;
    for (let i = 0; i < sub; i++) for (let j = 0; j < sub; j++) {
      if (r() < 0.18 && i && j) continue;
      const h = hmin + Math.pow(r(), 1.6) * (hmax - hmin); const ruin = r() < (d.ruin ?? 0.15) ? 0.45 : 1;
      box(x + sw * (i + 0.5), z + sw * (j + 0.5), sw * 0.94, sw * 0.94, h * ruin, 0.92 + r() * 0.08);
      if (r() < (d.banners ?? 0.05)) banners.push([x + sw * (i + 0.5), z + sw * (j + 0.5) + sw * 0.48, h * ruin]);
    }
  }
  for (const lm of d.landmarks || []) box(lm.at[0], lm.at[1], lm.size[0], lm.size[2] ?? lm.size[0], lm.size[1], 1);
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); geo.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); geo.setAttribute('aShade', new THREE.Float32BufferAttribute(C, 1));
  const mat = new THREE.ShaderMaterial({ transparent: true,
    uniforms: { ...world.fog, uColor: { value: color(d.color || '#ecebe7') }, uOpacity: { value: 1 }, uLight: { value: new THREE.Vector3(-0.5, 0.85, 0.35).normalize() }, uH: { value: hmax }, uWin: { value: d.windows ?? 0.55 }, uWinSize: { value: new THREE.Vector2(...(d.windowGrid ?? [0.55, 0.7])) } },
    vertexShader: `${FOG_PARS_VERT} attribute float aShade; varying vec3 vN; varying float vY; varying float vS; varying vec3 vP; void main(){ vN = normal; vY = position.y; vS = aShade; vP = position; vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${FOG_PARS_FRAG} uniform vec3 uColor, uLight; uniform float uOpacity, uH, uWin; uniform vec2 uWinSize; varying vec3 vN; varying float vY; varying float vS; varying vec3 vP;
      void main(){ float l = 0.55 + 0.45 * max(dot(normalize(vN), uLight), 0.0); float ao = 0.72 + 0.28 * smoothstep(0.0, uH * 0.6, vY);
        vec3 col = uColor * l * ao * vS;
        // fachadas: rejilla de ventanas oscuras en las caras verticales (por encima de la planta baja)
        if (uWin > 0.0 && abs(vN.y) < 0.5) { float u = abs(vN.x) > 0.5 ? vP.z : vP.x; vec2 g = fract(vec2(u / uWinSize.x, vY / uWinSize.y));
          float w = step(0.3, g.x) * step(g.x, 0.72) * step(0.3, g.y) * step(g.y, 0.78) * step(uWinSize.y * 0.6, vY); col *= 1.0 - w * uWin; }
        gl_FragColor = vec4(col, uOpacity); ${FOG_FRAG} }` });
  const group = new THREE.Group(); group.add(new THREE.Mesh(geo, mat)); const mats = [mat];
  if (d.ground !== false) { const gm = imageMaterial(world.fog, null, { color: d.ground || '#cfcdc7' }); const gg = new THREE.PlaneGeometry(CW * 3, CD * 3); gg.rotateX(-Math.PI / 2); group.add(new THREE.Mesh(gg, gm)); mats.push(gm); }
  if (banners.length) {
    const bm = imageMaterial(world.fog, null, { color: d.bannerColor || '#a3191b' }); mats.push(bm);
    for (const [x, z, h] of banners) { const g = new THREE.PlaneGeometry(0.5, h * 0.55); g.translate(x, h * 0.62, z + 0.02); group.add(new THREE.Mesh(g, bm)); }
  }
  return { obj: group, update: standard(world, d, group, mats) };
}
void sample; void snapshot; void DEG;

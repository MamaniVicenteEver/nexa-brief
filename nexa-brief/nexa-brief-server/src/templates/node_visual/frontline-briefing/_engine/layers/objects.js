// Frontline · piezas de escena: título 3D, rótulo, etiqueta de batalla, panel de archivo, recorte, telón, ficha y bandera.
import * as THREE from '../vendor/three.module.js';
import { inkMaterial, imageMaterial, color } from '../core/materials.js';
import { text3DGeometry, textCanvas, roundRect, distress } from '../core/text.js';
import { NOISE, FOG_PARS_VERT, FOG_VERT, FOG_PARS_FRAG, FOG_FRAG } from '../core/glsl.js';
import { sample, ease, lerp, DEG } from '../core/anim.js';
import { prep, snapshot, standard, kbUniform, aspectOf } from './common.js';
import { layerMatrix, geoVec, R } from '../core/place.js';
import { loadFlagMotion, applyFlagPose } from '../core/flag-motion.js';

const canvasTex = c => { const t = new THREE.CanvasTexture(c); t.anisotropy = 4; t.needsUpdate = true; return t; };

// ── title3d: palabra 3D extruida con desgaste; letras con entrada escalonada (letters.from).
export async function title3d(def, world) {
  const d = prep(def), A = world.engine.assets;
  const font = await A.typeface(d.font || 'display');
  const size = d.size ?? 1, depth = d.depth ?? size * 0.16;
  const group = new THREE.Group();
  const mk = () => {
    const materials = [inkMaterial(world.fog, { color: d.color || '#a8191c', grunge: d.grunge ?? 0.55, speck: d.speck ?? 0.4, scale: size }, true),
      inkMaterial(world.fog, { color: d.color || '#a8191c', side: d.sideColor, grunge: d.grunge ?? 0.55, scale: size }, false)];
    if (d.depthTest === false) for (const material of materials) {
      material.depthTest = false; material.depthWrite = false; material.side = THREE.FrontSide;
    }
    return materials;
  };
  const L = d.letters; const shared = mk(); const mats = [...shared];
  const res = font.data.resolution, lines = String(d.text ?? '').split('\n'); const letters = [];
  const lh = (d.lineHeight ?? 1.05) * size;
  lines.forEach((line, li) => {
    let x = 0; const items = [];
    for (const ch of line) {
      const gl = font.data.glyphs[ch] || font.data.glyphs['?']; const adv = (gl ? gl.ha : res * 0.5) * size / res;
      if (ch.trim()) {
        let geo = text3DGeometry(font, ch, { size, depth, align: 'left', curve: d.curve ?? 4, bevel: d.bevel ?? 0 });
        if (d.depthTest === false) {
          // Laterales primero y cara frontal al final: conserva el contorno sin tapar el humo.
          geo = geo.clone();
          geo.groups.sort((a, b) => b.materialIndex - a.materialIndex);
        }
        const pivot = new THREE.Group(); const m = L?.from?.opacity !== undefined ? mk() : shared; if (m !== shared) mats.push(...m);
        const mesh = new THREE.Mesh(geo, m); mesh.position.x = -adv / 2;
        if (d.order !== undefined) { pivot.renderOrder = d.order; mesh.renderOrder = d.order; }
        pivot.add(mesh); items.push({ pivot, x: x + adv / 2, mats: m });
      }
      x += adv + (d.tracking ?? 0) * size;
    }
    const w = x - (d.tracking ?? 0) * size; const x0 = d.align === 'left' ? 0 : d.align === 'right' ? -w : -w / 2;
    for (const it of items) { it.pivot.position.set(x0 + it.x, -li * lh, 0); it.baseY = -li * lh; group.add(it.pivot); letters.push(it); }
  });
  if (d.italic) group.children.forEach(p => p.children[0] && (p.children[0].geometry = p.children[0].geometry)); // inclinación vía roll/heading de la capa
  const n = letters.length; const order = L?.order === 'rtl' ? letters.map((_, i) => n - 1 - i) : L?.order === 'center' ? letters.map((_, i) => Math.abs(i - (n - 1) / 2)) : letters.map((_, i) => i);
  const upd = standard(world, d, group, mats);
  return {
    obj: group,
    update(lt) {
      const s = upd(lt); if (!group.visible || !L) return;
      letters.forEach((it, i) => {
        const k = ease(L.ease || 'backOut', (lt - (L.at ?? 0) - order[i] * (L.stagger ?? 0.05)) / (L.dur ?? 0.4));
        const f = L.from || {};
        it.pivot.rotation.set((f.tilt ?? 0) * (1 - k) * DEG, (f.heading ?? 0) * (1 - k) * DEG, (f.roll ?? 0) * (1 - k) * DEG);
        it.pivot.position.y = it.baseY + (f.y ?? 0) * (1 - k);
        it.pivot.position.z = (f.z ?? 0) * (1 - k);
        const sc = lerp(f.scale ?? 1, 1, k); it.pivot.scale.setScalar(Math.max(1e-4, sc));
        if (f.opacity !== undefined) for (const m of it.mats) m.uniforms.uOpacity.value = s.alpha * lerp(f.opacity, 1, Math.min(1, k * 1.5));
        it.pivot.visible = k > 0 || f.opacity === undefined;
      });
    },
  };
}

// ── label: texto plano (canvas) en el mundo; tipo máquina con reveal = 'type'.
export async function label(def, world) {
  const portrait = world.engine.aspect < 1;
  const d = prep(portrait ? {
    ...def,
    heading: def.portraitHeading ?? def.heading,
    offset: def.portraitOffset ?? def.offset,
  } : def);
  const A = world.engine.assets;
  const lines = (portrait ? d.portraitLines : null) ?? d.lines;
  const spec = { lines: lines || [{ text: d.text, font: d.font || 'display', size: d.size ?? 64, color: d.color || '#ffffff', italic: d.italic, tracking: d.tracking, shadow: d.shadow, stroke: d.stroke, strokeColor: d.strokeColor }], align: d.align, distress: d.distress, bg: d.bg, pad: d.pad, radius: d.radius };
  const full = textCanvas(A, spec);
  const height = (portrait ? d.portraitHeight : null) ?? d.height ?? (world.kind === 'screen' ? full.h : 1);
  const width = height * full.w / full.h;
  const tex = canvasTex(full.canvas);
  const mat = imageMaterial(world.fog, tex, { aspect: width / height, depthWrite: d.depthWrite ?? false });
  const geo = new THREE.PlaneGeometry(width, height); const pv = d.pivot || 'center';
  geo.translate(pv.includes('left') ? width / 2 : pv.includes('right') ? -width / 2 : 0, pv.includes('bottom') ? height / 2 : pv.includes('top') ? -height / 2 : 0, 0);
  const mesh = new THREE.Mesh(geo, mat); const group = new THREE.Group(); group.add(mesh);
  if (d.depthTest === false) { mat.depthTest = false; }
  const upd = standard(world, d, group, [mat]);
  // tipo máquina: recorta por número de caracteres revelados (canvas por estado, en caché)
  // texts: [[t, "1941"], [t, "1942"], ...] → cambia de textura con un golpe de escala
  const seq = (def.texts || []).map(([tt, tx]) => { const c = textCanvas(A, { ...spec, lines: spec.lines.map((l, i) => (i === 0 ? { ...l, text: tx } : l)) }); return { t: tt, tex: canvasTex(c.canvas), ar: c.w / c.h }; });
  const typed = d.reveal === 'type'; const cache = new Map(); const textLen = spec.lines.reduce((s, l) => s + String(l.text).length, 0);
  const totalW = full.w;
  return {
    obj: group,
    update(lt) {
      const s = upd(lt); if (!group.visible) return;
      if (seq.length) {
        let cur = seq[0]; for (const it of seq) if (lt >= it.t) cur = it;
        mat.uniforms.uMap.value = cur.tex; mesh.scale.set(cur.ar / (full.w / full.h), 1, 1);
        const since = lt - cur.t; const pop = since >= 0 && since < 0.18 ? 1 + 0.25 * (1 - since / 0.18) : 1; mesh.scale.multiplyScalar(pop);
      }
      if (typed) {
        const n = Math.floor(textLen * Math.min(1, s.progress)); if (!cache.has(n)) {
          let left = n; const lines = spec.lines.map(l => { const t = String(l.text); const take = Math.max(0, Math.min(t.length, left)); left -= take; return { ...l, text: t.slice(0, take) }; });
          const part = textCanvas(A, { ...spec, lines, align: 'left' });
          const c = document.createElement('canvas'); c.width = full.canvas.width; c.height = full.canvas.height;
          const x0 = spec.align === 'left' ? 0 : (full.canvas.width - textCanvas(A, { ...spec, align: 'left' }).canvas.width) / 2;
          c.getContext('2d').drawImage(part.canvas, Math.max(0, x0), 0); cache.set(n, canvasTex(c));
        }
        mat.uniforms.uMap.value = cache.get(n);
      } else if (d.reveal === 'wipe') {
        const p = Math.max(1e-4, Math.min(1, s.progress)); mesh.scale.x = p;
        mesh.position.x = (p - 1) * width / 2 * (pv.includes('left') ? 0 : pv.includes('right') ? 2 : 1);
        mat.uniforms.uUV.value.set(1 / p, 1, 0.5 * p - 0.5, 0);
      }
      void totalW;
    },
  };
}

// ── tag: etiqueta por filas (cinta roja, placa gris, fecha) con puntero opcional.
export function tagCanvas(A, spec, scale = 2) {
  const rows = (spec.rows || []).map(r => ({ font: 'display', size: 40, color: '#ffffff', pad: [14, 6], ...r }));
  const meas = document.createElement('canvas').getContext('2d');
  const items = rows.map(r => {
    const parts = Array.isArray(r.text) ? r.text : [{ text: r.text }];
    let w = 0; const ps = parts.map(p => { const f = A.css(p.font || r.font, (p.size || r.size) * scale, { italic: p.italic ?? r.italic }); meas.font = f; const tw = meas.measureText(String(p.text)).width + ((p.tracking ?? r.tracking ?? 0) * (p.size || r.size) * scale) * String(p.text).length; w += tw + (p.gap ?? 0.25) * (p.size || r.size) * scale; return { ...p, f, tw, size: (p.size || r.size) * scale }; });
    w -= (parts.at(-1).gap ?? 0.25) * (parts.at(-1).size || r.size) * scale;
    const h = Math.max(...ps.map(p => p.size)) * (r.lineHeight ?? 1.08);
    return { r, ps, w, h: h + r.pad[1] * 2 * scale, tw: w + r.pad[0] * 2 * scale };
  });
  const W = Math.ceil(Math.max(...items.map(i => i.tw)) + 8), ptr = spec.pointer ? (spec.pointer.size ?? 26) * scale : 0;
  const H = Math.ceil(items.reduce((s, i) => s + i.h + (i.r.gapAfter ?? 0) * scale, 0) + ptr + 8);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
  let y = 4, tip;
  items.forEach((it, idx) => {
    const r = it.r; const bw = r.fill === false ? it.tw : W - 8; const bx = r.align === 'left' || r.fill !== false ? 4 : (W - bw) / 2;
    if (r.bg) {
      g.fillStyle = r.bg; g.beginPath();
      const last = idx === items.length - 1;
      if (last && spec.pointer) {
        const px = W / 2 + (spec.pointer.x ?? 0) * W;
        const base = y + it.h;
        tip = [px / W, (base + ptr) / H];
        g.moveTo(bx, y); g.lineTo(bx + bw, y); g.lineTo(bx + bw, base);
        g.lineTo(px + ptr, base); g.lineTo(px, base + ptr); g.lineTo(px - ptr, base);
        g.lineTo(bx, base); g.closePath();
      }
      else roundRect(g, bx, y, bw, it.h, (r.radius ?? 0) * scale);
      g.fill();
      if (r.border) { g.strokeStyle = r.border; g.lineWidth = 2 * scale; g.stroke(); }
    }
    const tx0 = r.align === 'left' ? bx + r.pad[0] * scale : r.align === 'right' ? bx + bw - r.pad[0] * scale - it.w : bx + (bw - it.w) / 2;
    let x = tx0; const base = y + it.h / 2 + Math.max(...it.ps.map(p => p.size)) * 0.36;
    for (const p of it.ps) {
      g.font = p.f; g.fillStyle = p.color || r.color;
      if (r.shadow || p.shadow) { g.shadowColor = 'rgba(0,0,0,0.6)'; g.shadowBlur = 6 * scale; g.shadowOffsetY = 2 * scale; } else g.shadowColor = 'transparent';
      const tr = (p.tracking ?? r.tracking ?? 0) * p.size;
      if (tr) { let xx = x; for (const ch of String(p.text)) { g.fillText(ch, xx, base); xx += g.measureText(ch).width + tr; } } else g.fillText(String(p.text), x, base);
      x += p.tw + (p.gap ?? 0.25) * p.size;
    }
    y += it.h + (r.gapAfter ?? 0) * scale;
  });
  g.shadowColor = 'transparent';
  if (spec.distress) distress(g, W, H, spec.distress, spec.seed ?? 9);
  return { canvas: c, w: W / scale, h: H / scale, tip };
}

export async function tag(def, world) {
  const d = prep(def), A = world.engine.assets;
  const tc = tagCanvas(A, d);
  const height = d.height ?? (world.kind === 'screen' ? tc.h : 1); const width = height * tc.w / tc.h;
  const mat = imageMaterial(world.fog, canvasTex(tc.canvas), { aspect: width / height, depthWrite: false });
  if (d.depthTest === false) mat.depthTest = false;
  const geo = new THREE.PlaneGeometry(width, height); const pv = d.pivot || 'bottom';
  geo.translate(pv.includes('left') ? width / 2 : pv.includes('right') ? -width / 2 : 0, pv.includes('bottom') ? height / 2 : pv.includes('top') ? -height / 2 : 0, 0);
  const group = new THREE.Group(); group.add(new THREE.Mesh(geo, mat));
  const update = standard(world, d, group, [mat]);
  if (world.kind !== 'globe' || d.depthTest === false) return { obj: group, update };

  geo.computeBoundingBox();
  const { min, max } = geo.boundingBox;
  const normal = new THREE.Vector3();
  return {
    obj: group,
    update(lt) {
      const state = update(lt);
      if (!group.visible) return;
      const at = Array.isArray(state.at) ? { lon: state.at[0], lat: state.at[1] } : (state.at || {});
      geoVec(at.lon ?? 0, at.lat ?? 0, 0, normal).normalize();
      const m = group.matrix.elements;
      const base = normal.x * m[12] + normal.y * m[13] + normal.z * m[14] - R;
      const x = normal.x * m[0] + normal.y * m[1] + normal.z * m[2];
      const y = normal.x * m[4] + normal.y * m[5] + normal.z * m[6];
      const lowest = base + (x < 0 ? x * max.x : x * min.x) + (y < 0 ? y * max.y : y * min.y);
      if (lowest < -1e-5) {
        // Eleva solo lo necesario para que el giro no hunda una esquina en el globo.
        const lift = -lowest + 0.005;
        m[12] += normal.x * lift; m[13] += normal.y * lift; m[14] += normal.z * lift;
        group.matrixWorldNeedsUpdate = true;
      }
    },
  };
}

// ── panel: pantalla de archivo de pie sobre el mapa (imagen con Ken Burns, marco, parpadeo) + etiqueta + coordenadas.
export async function panel(def, world) {
  const d = prep(def), A = world.engine.assets;
  const tex = await A.texture(d.image);
  const ar = d.aspect ?? aspectOf(tex); const w = d.w ?? 4, h = d.h ?? w / ar;
  const mat = imageMaterial(world.fog, tex, { aspect: w / h, border: d.border ?? 0.012, borderColor: d.borderColor || '#ddd8cf', gray: d.gray ?? 1, contrast: d.contrast ?? 1.15, brightness: d.brightness ?? 1, scan: d.scan ?? 0.25, ink: d.ink ?? 0 });
  mat.userData.base = d.panelOpacity ?? 0.94;
  const geo = new THREE.PlaneGeometry(w, h); geo.translate(0, h / 2 + (d.lift ?? 0), 0);
  const group = new THREE.Group(); const mesh = new THREE.Mesh(geo, mat); group.add(mesh);
  const mats = [mat];
  if (d.backing !== false) { // sombra/espesor detrás del panel
    const bm = imageMaterial(world.fog, null, { color: '#0d0d0d', depthWrite: true }); bm.userData.base = 0.55; const bg = new THREE.PlaneGeometry(w * 1.01, h * 1.01); bg.translate(0, h / 2 + (d.lift ?? 0), -0.02 * w);
    group.add(new THREE.Mesh(bg, bm)); mats.push(bm);
  }
  if (d.coords) {
    const tc = textCanvas(A, { lines: [{ text: d.coords, font: 'type', size: 28, color: '#e8e4dc', tracking: 0.08 }] });
    const ch = h * 0.045, cw = ch * tc.w / tc.h; const cm = imageMaterial(world.fog, canvasTex(tc.canvas), { aspect: cw / ch, depthWrite: false }); cm.userData.base = 0.9;
    const cg = new THREE.PlaneGeometry(cw, ch); cg.translate(-w / 2 + cw / 2 + w * 0.03, ch * 0.6 + (d.lift ?? 0) - ch * 1.4, 0.01);
    group.add(new THREE.Mesh(cg, cm)); mats.push(cm);
  }
  let tagMesh = null;
  let tagContact = null;
  if (d.tag) {
    const tc = tagCanvas(A, d.tag); const th = (d.tag.height ?? 0.38) * h, tw = th * tc.w / tc.h;
    const tm = imageMaterial(world.fog, canvasTex(tc.canvas), { aspect: tw / th, depthWrite: false }); mats.push(tm);
    const tg = new THREE.PlaneGeometry(tw, th); const [px, py] = d.tag.pos || [0.32, -0.08];
    const x = px * w, y = py * h + th / 2 + (d.lift ?? 0), z = 0.05 * w;
    tg.translate(x, y, z);
    if (d.tag.grounded && tc.tip && world.kind === 'globe') {
      tagContact = {
        tip: new THREE.Vector3(x + (tc.tip[0] - 0.5) * tw, y + (0.5 - tc.tip[1]) * th, z),
        scaledTip: new THREE.Vector3(),
        point: new THREE.Vector3(),
        inverse: new THREE.Matrix4(),
        radius: R + (d.tag.surfaceAlt ?? 0),
      };
    }
    tagMesh = new THREE.Mesh(tg, tm); group.add(tagMesh);
  }
  const upd = standard(world, d, group, mats);
  return {
    obj: group,
    update(lt, t) {
      const s = upd(lt); if (!group.visible) return;
      kbUniform(mat, d, lt); mat.uniforms.uTime.value = t; mat.uniforms.uFlicker.value = d.flicker ?? 0.25;
      if (tagMesh && d.tag.in) { const k = ease(d.tag.in.ease || 'backOut', (lt - (d.tag.in.at ?? 0)) / (d.tag.in.dur ?? 0.35)); tagMesh.scale.setScalar(Math.max(1e-4, k)); tagMesh.visible = k > 0; }
      if (tagContact && tagMesh.visible) {
        const {tip, scaledTip, point, inverse, radius} = tagContact;
        scaledTip.copy(tip).multiply(tagMesh.scale);
        point.copy(scaledTip).applyMatrix4(group.matrix);
        tagMesh.position.set(0, 0, 0);
        if (point.lengthSq() < radius * radius) {
          // Solo corrige la altura radial. Conserva la posición y la animación de la ficha.
          point.setLength(radius).applyMatrix4(inverse.copy(group.matrix).invert());
          tagMesh.position.copy(point.sub(scaledTip));
        }
      }
      void s;
    },
  };
}

// ── sprite: recorte o imagen en el mundo (tanques, aviones, maquetas de papel); face = camera | yaw | fijo.
export async function sprite(def, world) {
  const d = prep(def), A = world.engine.assets;
  const tex = await A.texture(d.image);
  const ar = aspectOf(tex); const w = d.w ?? 2, h = d.h ?? w / ar;
  const mat = imageMaterial(world.fog, tex, { aspect: w / h, gray: d.gray ?? 0, contrast: d.contrast ?? 1, brightness: d.brightness ?? 1, tint: d.tint, tintAmount: d.tintAmount, ink: d.ink ?? 0, feather: d.feather ?? 0, depthWrite: d.depthWrite ?? false, color: d.color, blending: d.blending });
  if (d.depthTest === false) mat.depthTest = false;
  const geo = new THREE.PlaneGeometry(w, h); const pv = d.pivot || 'bottom';
  geo.translate(pv.includes('left') ? w / 2 : pv.includes('right') ? -w / 2 : 0, pv.includes('bottom') ? h / 2 : pv.includes('top') ? -h / 2 : 0, 0);
  const group = new THREE.Group(); group.add(new THREE.Mesh(geo, mat));
  const upd = standard(world, d, group, [mat]);
  const video = tex?.userData?.video;
  return { obj: group, update(lt, t) {
    upd(lt); if (!group.visible) return;
    kbUniform(mat, d, lt); mat.uniforms.uTime.value = t; mat.uniforms.uFlicker.value = d.flicker ?? 0;
    if (video) {
      // videoStart: segundo del clip al entrar la capa; videoAt: instante local en que arranca; videoRate: velocidad.
      const len = video.duration || 0; let at = (d.videoStart ?? 0) + Math.max(0, lt - (d.videoAt ?? d.t0 ?? 0)) * (d.videoRate ?? 1);
      at = d.videoLoop && len ? at % len : Math.min(at, Math.max(0, len - 0.04));
      world.engine.wantMedia(video, at); tex.needsUpdate = true;
    }
  } };
}

// ── backdrop: imagen que cubre la vista (mode camera) o telón fijo en el mundo (mode world).
export async function backdrop(def, world) {
  const d = prep(def), A = world.engine.assets;
  const tex = await A.texture(d.image); const ar = aspectOf(tex);
  const mat = imageMaterial(world.fog, tex, { gray: d.gray ?? 0, contrast: d.contrast ?? 1, brightness: d.brightness ?? 1, ink: d.ink ?? 0, depthWrite: false, tint: d.tint, tintAmount: d.tintAmount });
  mat.depthTest = d.mode === 'world';
  const geo = new THREE.PlaneGeometry(1, 1); const mesh = new THREE.Mesh(geo, mat); mesh.renderOrder = d.order ?? -100;
  const group = new THREE.Group(); group.add(mesh); group.renderOrder = -100;
  if (d.mode !== 'world') Object.assign(mat.uniforms, { uFogColor: { value: new THREE.Color(0) }, uFogNear: { value: 1e9 }, uFogFar: { value: 2e9 } });
  const upd = d.mode === 'world' ? standard(world, d, group, [mat]) : null;
  return {
    obj: group,
    update(lt, t) {
      if (upd) { upd(lt); mesh.scale.set(d.w ?? 10, (d.w ?? 10) / ar, 1); }
      else {
        const s = snapshot(d, lt); group.visible = s.alpha > 0.002; if (!group.visible) return;
        const cam = world.camera; const dist = d.dist ?? (cam.far * 0.9); const hh = 2 * dist * Math.tan(cam.fov * DEG / 2), ww = hh * cam.aspect;
        const cover = Math.max(ww / ar, hh); mesh.scale.set(cover * ar, cover, 1);
        group.matrix.copy(cam.matrix).multiply(new THREE.Matrix4().makeTranslation(0, 0, -dist)); group.matrixWorldNeedsUpdate = true;
        mat.uniforms.uOpacity.value = s.alpha;
      }
      kbUniform(mat, d, lt); mat.uniforms.uTime.value = t; mat.uniforms.uFlicker.value = d.flicker ?? 0;
    },
  };
}

// Emblema teñido sobre un canvas.
export async function emblemTinted(A, id, size, tint) {
  const src = await A.emblemCanvas(id, size); if (!tint) return src;
  const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d');
  g.drawImage(src, 0, 0); g.globalCompositeOperation = 'source-in'; g.fillStyle = tint; g.fillRect(0, 0, size, size); return c;
}

// ── roundel: disco con emblema (tumbado sobre el mapa por defecto).
export async function roundel(def, world) {
  const d = prep(def), A = world.engine.assets; const S = 1024;
  const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d');
  const r = S / 2 - 8;
  if (d.fill !== null) { g.fillStyle = d.fill || '#ece9e2'; g.beginPath(); g.arc(S / 2, S / 2, r, 0, Math.PI * 2); g.fill(); }
  if (d.ring) { g.strokeStyle = d.ring; g.lineWidth = (d.ringWidth ?? 0.04) * S; g.beginPath(); g.arc(S / 2, S / 2, r - g.lineWidth / 2, 0, Math.PI * 2); g.stroke(); }
  if (d.emblem) { const es = Math.round((d.emblemSize ?? 0.68) * S); const em = await emblemTinted(A, d.emblem, es, d.emblemColor || '#111111'); g.save(); g.translate(S / 2, S / 2); g.rotate((d.emblemRot ?? 0) * DEG); g.drawImage(em, -es / 2, -es / 2); g.restore(); }
  if (d.distress) distress(g, S, S, d.distress, 21);
  const size = d.radius ? d.radius * 2 : d.size ?? 2;
  const mat = imageMaterial(world.fog, canvasTex(c), { depthWrite: false });
  const geo = new THREE.PlaneGeometry(size, size); const mesh = new THREE.Mesh(geo, mat);
  const group = new THREE.Group(); group.add(mesh);
  const dd = { tilt: -90, ...d }; if (def.tilt === undefined) dd.tilt = -90;
  return { obj: group, update: standard(world, dd, group, [mat]) };
}

// ── flag: diseño dibujado en la textura de una tela que se deforma en 3D.
async function flagLogo(A, g, design, W, H) {
  if (!design.logo) return;
  const image = await A.loadImage(A.resolve(design.logo));
  if (!image) return;
  const maxSize = Math.min(1, Math.max(0, design.logoSize ?? 0.42)) * H;
  const scale = maxSize / Math.max(image.naturalWidth, image.naturalHeight);
  const w = image.naturalWidth * scale, h = image.naturalHeight * scale;
  if (!(w > 0 && h > 0)) return;
  let logo = image;
  if (design.logoColor) {
    logo = document.createElement('canvas');
    logo.width = Math.ceil(w);
    logo.height = Math.ceil(h);
    const ctx = logo.getContext('2d');
    ctx.drawImage(image, 0, 0, logo.width, logo.height);
    ctx.globalCompositeOperation = 'source-in';
    ctx.fillStyle = design.logoColor;
    ctx.fillRect(0, 0, logo.width, logo.height);
  }
  const [x = 0.5, y = 0.5] = design.logoPos ?? [];
  g.drawImage(logo, x * W - w / 2, y * H - h / 2, w, h);
}

export async function flagCanvas(A, design = {}, W = 768, H = 512) {
  const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
  g.fillStyle = design.bg || '#b0141a'; g.fillRect(0, 0, W, H);
  const stripes = Array.isArray(design.stripes) ? design.stripes : [];
  const vertical = design.stripeDirection === 'vertical';
  for (const [i, fill] of stripes.entries()) {
    g.fillStyle = fill;
    if (vertical) {
      const x = Math.round(i * W / stripes.length);
      g.fillRect(x, 0, Math.round((i + 1) * W / stripes.length) - x, H);
    } else {
      const y = Math.round(i * H / stripes.length);
      g.fillRect(0, y, W, Math.round((i + 1) * H / stripes.length) - y);
    }
  }
  if (design.image) { const im = await A.loadImage(A.resolve(design.image)); if (im) g.drawImage(im, 0, 0, W, H); }
  if (design.disc) { g.fillStyle = design.disc; g.beginPath(); g.arc(W * (design.discPos?.[0] ?? 0.5), H * (design.discPos?.[1] ?? 0.5), H * (design.discSize ?? 0.32), 0, Math.PI * 2); g.fill(); }
  if (design.emblem) { const es = Math.round(H * (design.emblemSize ?? 0.42)); const em = await emblemTinted(A, design.emblem, es, design.emblemColor || '#e2b84a'); g.drawImage(em, W * (design.emblemPos?.[0] ?? 0.5) - es / 2, H * (design.emblemPos?.[1] ?? 0.5) - es / 2); }
  await flagLogo(A, g, design, W, H);
  const gr = g.createLinearGradient(0, 0, W, H); gr.addColorStop(0, 'rgba(255,255,255,0.08)'); gr.addColorStop(1, 'rgba(0,0,0,0.25)'); g.fillStyle = gr; g.fillRect(0, 0, W, H);
  return c;
}

export async function flag(def, world) {
  const d = prep(def), A = world.engine.assets;
  const flags = world.engine.presets?.flags ?? {};
  if (d.flag !== undefined && !Object.hasOwn(flags, d.flag)) throw new Error(`bandera de catálogo desconocida: ${d.flag}`);
  const preset = flags[d.flag];
  const design = preset ? { ...preset.design, ...d.design } : d.design;
  const fw = d.w > 0 ? d.w : 1.5;
  const fh = d.h > 0 ? d.h : preset?.aspect ? fw / preset.aspect : fw * 0.66;
  const pole = typeof d.pole === 'number' ? Math.max(0, d.pole) : d.pole === false ? 0 : fh * 2.6;
  const textureScale = 768 / Math.max(fw, fh);
  const [motion, canvas] = await Promise.all([
    loadFlagMotion(),
    flagCanvas(A, design, Math.max(1, Math.round(fw * textureScale)), Math.max(1, Math.round(fh * textureScale))),
  ]);
  const tex = canvasTex(canvas);
  const geo = new THREE.PlaneGeometry(fw, fh, motion.xSegments, motion.ySegments);
  geo.translate(fw / 2, pole - fh / 2, 0);
  const position = geo.getAttribute('position').setUsage(THREE.DynamicDrawUsage);
  geo.getAttribute('normal').setUsage(THREE.DynamicDrawUsage);
  const flat = position.array.slice();
  const amplitude = Math.max(0, (d.wave ?? 0.12) / 0.12);
  const dimensions = [fw * amplitude, fh * amplitude, fw * amplitude];
  const wind = Number.isFinite(d.windMps) ? d.windMps : 7;
  const playback = (d.speed ?? 5) / 5;

  const mat = new THREE.ShaderMaterial({
    transparent: true, side: THREE.DoubleSide,
    uniforms: { ...world.fog, uMap: { value: tex }, uOpacity: { value: 1 } },
    vertexShader: `${FOG_PARS_VERT} varying vec2 vUv; varying vec3 vNormal;
      void main(){ vUv = uv; vNormal = normalMatrix * normal;
        vec4 mvPosition = modelViewMatrix * vec4(position,1.0);
        gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${FOG_PARS_FRAG} uniform sampler2D uMap; uniform float uOpacity; varying vec2 vUv; varying vec3 vNormal;
      void main(){ vec4 c = texture2D(uMap, vUv);
        float shade = 0.64 + 0.36 * abs(dot(normalize(vNormal), normalize(vec3(-0.33, 0.55, 0.76))));
        gl_FragColor = vec4(c.rgb * shade, uOpacity); ${FOG_FRAG} }`,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;
  const group = new THREE.Group();
  group.add(mesh);
  const materials = [mat];
  if (pole > 0) {
    const poleMat = new THREE.ShaderMaterial({
      transparent: true,
      uniforms: { ...world.fog, uOpacity: { value: 1 }, uColor: { value: color(d.poleColor || '#171819') } },
      vertexShader: `${FOG_PARS_VERT} void main(){ vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
      fragmentShader: `${FOG_PARS_FRAG} uniform vec3 uColor; uniform float uOpacity; void main(){ gl_FragColor = vec4(uColor, uOpacity); ${FOG_FRAG} }`,
    });
    const pg = new THREE.CylinderGeometry(fw * 0.018, fw * 0.018, pole * 1.02, 8);
    pg.translate(0, pole / 2, 0);
    group.add(new THREE.Mesh(pg, poleMat));
    materials.push(poleMat);
  }
  const upd = standard(world, d, group, materials);
  return {
    obj: group,
    update(lt) {
      upd(lt);
      if (!group.visible || !amplitude) return;
      applyFlagPose(motion, wind, (lt + (d.phase ?? 0)) * playback, position.array, flat, dimensions);
      position.needsUpdate = true;
      geo.computeVertexNormals();
    },
  };
}

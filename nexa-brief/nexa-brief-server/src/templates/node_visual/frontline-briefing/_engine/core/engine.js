// Frontline · motor: compila la escena, construye los mundos de cada plano y dibuja cualquier instante t.
// Orden por cuadro: plano(s) activos → render targets → transición → acabado → subtítulos.
import * as THREE from '../vendor/three.module.js';
import { Assets } from './assets.js';
import { World } from './world.js';
import { textCanvas } from './text.js';
import { transitionMaterial, finishMaterial, applyLook, mixLooks, TRANSITIONS } from '../fx/post.js';

THREE.ColorManagement.enabled = false;

// Normaliza la escena: tiempos absolutos de cada plano y lista de transiciones.
export function compileScene(raw, presets) {
  const warnings = [];
  const shots = []; let cursor = 0;
  for (const [i, s0] of (raw.shots || []).entries()) {
    const s = { ...s0 };
    if (s.t0 === undefined) s.t0 = cursor;
    if (s.t1 === undefined) s.t1 = s.t0 + (s.dur ?? 4);
    s.id = s.id || `s${String(i + 1).padStart(2, '0')}`;
    cursor = s.t1; shots.push(s);
  }
  const duration = raw.duration ?? cursor;
  const transitions = [];
  shots.forEach((s, i) => {
    if (!i || !s.in || s.in.type === 'cut') return;
    const tr = { ...(presets?.transitions?.[s.in.preset] || {}), ...s.in }; const dur = tr.dur ?? 0.8; const align = tr.align ?? 0.5;
    transitions.push({ ...tr, a: i - 1, b: i, start: s.t0 - dur * align, end: s.t0 + dur * (1 - align) });
  });
  for (const s of shots) if (s.t1 <= s.t0) warnings.push(`plano ${s.id} sin duración`);
  return { ...raw, shots, transitions, duration, warnings };
}

export class Engine {
  constructor(canvas, { engineBase, presets }) {
    this.canvas = canvas; this.engineBase = engineBase; this.presets = presets; this.warnings = [];
  }
  get aspect() { return this.W / this.H; }
  async load(scene, sceneURL, { onProgress } = {}) {
    this.sceneDef = scene; const W = this.W = this.canvas.width, H = this.H = this.canvas.height;
    const r = this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance', alpha: false });
    r.outputColorSpace = THREE.LinearSRGBColorSpace; r.setPixelRatio(1); r.setSize(W, H, false); r.autoClear = true;
    const samples = scene.msaa ?? 4;
    const mk = () => new THREE.WebGLRenderTarget(W, H, { samples, depthBuffer: true, type: THREE.UnsignedByteType });
    this.rtA = mk(); this.rtB = mk(); this.rtC = new THREE.WebGLRenderTarget(W, H, { depthBuffer: false });
    this.assets = new Assets(this.engineBase, sceneURL, r); this.assets.sceneAssets = scene.assets || {};
    await this.assets.loadFonts(this.presets.fonts); await this.assets.loadEmblems(this.presets.emblems);
    this.quadScene = new THREE.Scene(); this.quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.quadScene.add(this.quad);
    this.trMat = transitionMaterial(); this.finMat = finishMaterial(); this.finMat.uniforms.uRes.value.set(W, H);
    this.trMat.uniforms.uAspect.value = W / H;
    this.baseLook = { ...(this.presets.looks?.[scene.finish?.look || 'archive'] || {}), ...(scene.finish || {}) };
    this.worlds = [];
    let i = 0;
    for (const shot of scene.shots) {
      const w = new World(this, shot); await w.build();
      for (const layer of w.layers) {
        if (layer.def.type !== 'panel' || !layer.def.tag?.foreground) continue;
        // La ficha es la última malla del panel. Conserva su transformación local
        // y se dibuja después de las fotos, sin quedar oculta por su profundidad.
        const tag = layer.obj.children.at(-1);
        tag.material.depthTest = false;
        const foreground = new THREE.Group();
        foreground.renderOrder = 120;
        layer.obj.add(foreground);
        foreground.add(tag);
      }
      this.worlds.push(w);
      onProgress?.(++i / scene.shots.length);
    }
    await this.buildCaptions(scene.captions);
    this.buildStreetMapCredits(scene.shots);
    // precompila programas con el primer cuadro de cada plano
    for (const w of this.worlds) { w.update(0, w.shot.t0); r.setRenderTarget(this.rtA); r.render(w.scene, w.camera); if (w.overlay) r.render(w.overlay.scene, w.overlay.camera); }
    r.setRenderTarget(null);
  }
  async buildCaptions(cap) {
    this.captions = []; if (!cap?.items?.length) return;
    const st = { font: 'caption', size: 30, color: '#f4f2ee', italic: true, shadow: { color: 'rgba(0,0,0,0.9)', blur: 6, y: 2 }, y: -440, maxLines: 2, ...(cap.style || {}) };
    const portrait = this.aspect < 1; const hw = portrait ? 540 : 960, hh = portrait ? 960 : 540;
    this.capScene = new THREE.Scene(); this.capCam = new THREE.OrthographicCamera(-hw, hw, hh, -hh, -10, 10);
    const y0 = portrait ? (st.portraitY ?? -640) : st.y;
    for (const it of cap.items) {
      const lines = String(it.text).split('\n').map(text => ({ text, font: st.font, size: st.size, color: st.color, italic: st.italic, shadow: st.shadow, stroke: st.stroke, strokeColor: st.strokeColor }));
      const tc = textCanvas(this.assets, { lines, gap: 0.1 });
      const tex = new THREE.CanvasTexture(tc.canvas); tex.needsUpdate = true;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(tc.w, tc.h), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthTest: false }));
      m.position.set(0, y0 + tc.h / 2, 0); m.visible = false; this.capScene.add(m); this.captions.push({ ...it, mesh: m, fade: it.fade ?? st.fade ?? 0.12 });
    }
    this.capStyle = st;
  }
  buildStreetMapCredits(shots) {
    const getMaps = shot => (shot.layers || [])
      .filter(l => l.enabled !== false && l.type === 'shape' && l.kind === 'streets'
        && l.streetMap?.attribution && l.streetMap.creditPlacement !== 'credits')
      .map(l => l.streetMap);
    const credits = shots.map(shot => [...new Set(getMaps(shot).map(m => {
      const era = m.era === 'historical' ? `Cartografía de ${m.year}` : 'Cartografía actual';
      return `${m.attribution} · ${era}`;
    }))].join(' / '));
    if (!credits.some(Boolean)) return;
    const H = this.H, W = this.W, margin = Math.max(6, H * 0.016);
    this.streetMapCredits = new Map();
    this.creditScene = new THREE.Scene();
    this.creditCamera = new THREE.OrthographicCamera(0, W, H, 0, -1, 1);
    const size = Math.max(11, Math.min(24, Math.min(W, H) * 0.024));
    for (const [i, credit] of credits.entries()) {
      if (!credit) continue;
      const c = document.createElement('canvas'), g = c.getContext('2d');
      const font = `600 ${size}px system-ui, sans-serif`;
      g.font = font;
      const pad = Math.ceil(size * 0.45);
      c.width = Math.ceil(g.measureText(credit).width) + 2 * pad;
      c.height = Math.ceil(size * 1.6);
      g.fillStyle = 'rgba(20,20,20,.88)'; g.fillRect(0, 0, c.width, c.height);
      g.font = font; g.textBaseline = 'middle'; g.fillStyle = '#f3eee2';
      g.fillText(credit, pad, c.height / 2);
      const width = Math.min(c.width, W - 2 * margin);
      const mesh = new THREE.Mesh(new THREE.PlaneGeometry(width, c.height),
        new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthTest: false }));
      mesh.position.set(W - margin - width / 2, margin + c.height / 2, 0);
      this.streetMapCredits.set(i, mesh);
    }
  }
  // Acabado de un plano: look base de la escena → preset del plano (finish.look) → valores sueltos del plano.
  lookOf(shot) {
    const f = shot?.finish; if (!f) return this.baseLook;
    return (shot._look ??= { ...this.baseLook, ...(f.look ? this.presets.looks?.[f.look] || {} : {}), ...f });
  }
  // Cajas en pantalla (px del lienzo) de los rótulos visibles en t: para auditar solapes y cortes.
  labelBoxes(t) {
    const out = [], v = new THREE.Vector3(), box = new THREE.Box3(), W = this.W, H = this.H;
    for (const i of this.activeWorlds(t)) {
      const w = this.worlds[i]; if (!w) continue;
      w.update(t - w.shot.t0, t);
      for (const world of [w, w.overlay].filter(Boolean)) {
        world.scene.updateMatrixWorld(true);
        for (const L of world.layers) {
          if (!['label', 'title3d', 'text'].includes(L.def.type) || !L.obj?.visible) continue;
          box.setFromObject(L.obj); if (box.isEmpty()) continue;
          let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
          for (const cx of [box.min.x, box.max.x]) for (const cy of [box.min.y, box.max.y]) for (const cz of [box.min.z, box.max.z]) {
            v.set(cx, cy, cz).project(world.camera);
            const px = (v.x + 1) / 2 * W, py = (1 - v.y) / 2 * H;
            x0 = Math.min(x0, px); y0 = Math.min(y0, py); x1 = Math.max(x1, px); y1 = Math.max(y1, py);
          }
          const text = L.def.text ?? (L.def.lines || []).map(l => l.text).join(' / ');
          out.push({ shot: w.shot.id, text, box: [x0, y0, x1, y1].map(n => Math.round(n)), offscreen: x0 < 0 || y0 < 0 || x1 > W || y1 > H });
        }
      }
    }
    return out;
  }
  wantMedia(video, at) { this.mediaWant?.set(video, at); }
  activeWorlds(t) {
    const tr = this.sceneDef.transitions.find(x => t >= x.start && t < x.end);
    return tr ? [tr.a, tr.b] : [this.activeShot(t)];
  }
  // Antes de un cuadro exacto (grabación, ?t=, pausa): calcula qué clips se ven y espera su búsqueda.
  async prepare(t) {
    if (!this.assets.videos.length) return;
    this.mediaWant = new Map();
    for (const i of this.activeWorlds(t)) { const w = this.worlds[i]; if (w) w.update(t - w.shot.t0, t); }
    const want = this.mediaWant; this.mediaWant = null;
    await Promise.all([...want].map(([video, at]) => seekVideo(video, at)));
    for (const video of this.assets.videos) if (!want.has(video) && !video.paused) video.pause();
  }
  // Reproducción en vivo: los clips visibles corren solos y se corrigen si se desvían más de 0,25 s.
  syncMedia(want) {
    for (const video of this.assets.videos) {
      const at = want.get(video);
      if (at === undefined) { if (!video.paused) video.pause(); continue; }
      if (Math.abs(video.currentTime - at) > 0.25) video.currentTime = at;
      if (video.paused && this.realtime) video.play().catch(() => {});
    }
  }
  activeShot(t) { const S = this.sceneDef.shots; for (let i = S.length - 1; i >= 0; i--) if (t >= S[i].t0) return i; return 0; }
  renderShot(i, t, target) {
    const w = this.worlds[i]; if (!w) return;
    w.update(t - w.shot.t0, t);
    const r = this.renderer; r.setRenderTarget(target); r.setClearColor(w.scene.background || new THREE.Color(0), 1); r.clear(); r.render(w.scene, w.camera);
    if (w.overlay) { r.autoClear = false; r.clearDepth(); r.render(w.overlay.scene, w.overlay.camera); r.autoClear = true; }
  }
  frame(t) {
    const r = this.renderer, S = this.sceneDef;
    const want = this.assets.videos.length ? (this.mediaWant = new Map()) : null;
    const tr = S.transitions.find(x => t >= x.start && t < x.end);
    let look;
    if (tr) {
      const p = (t - tr.start) / (tr.end - tr.start);
      this.renderShot(tr.a, t, this.rtA); this.renderShot(tr.b, t, this.rtB);
      const u = this.trMat.uniforms; u.uA.value = this.rtA.texture; u.uB.value = this.rtB.texture; u.uP.value = p; u.uType.value = TRANSITIONS[tr.type] ?? 1;
      u.uColor.value.set(tr.color || (tr.type === 'splatter' ? '#8e0f12' : tr.type === 'bars' ? '#a3191b' : tr.type === 'cloth' ? '#3a0606' : tr.type === 'flash' ? '#f2f0ea' : '#e6e6e3'));
      u.uColor2.value.set(tr.color2 || '#0d0d0d'); u.uAngle.value = (tr.angle ?? (tr.type === 'bars' ? 28 : tr.type === 'whip' ? 0 : 35)) * Math.PI / 180;
      u.uSeed.value = tr.seed ?? (tr.b * 1.37); u.uCount.value = tr.count ?? 7; u.uSoft.value = tr.soft ?? (tr.type === 'cloth' ? 0.12 : 0.28); u.uAmount.value = tr.amount ?? 1;
      this.quad.material = this.trMat; r.setRenderTarget(this.rtC); r.render(this.quadScene, this.quadCam);
      look = mixLooks(this.lookOf(S.shots[tr.a]), this.lookOf(S.shots[tr.b]), p);
    } else {
      const i = this.activeShot(t); this.renderShot(i, t, this.rtA);
      this.quad.material = this.trMat; const u = this.trMat.uniforms; u.uA.value = this.rtA.texture; u.uB.value = this.rtA.texture; u.uP.value = 0; u.uType.value = 1;
      r.setRenderTarget(this.rtC); r.render(this.quadScene, this.quadCam);
      look = this.lookOf(S.shots[i]);
    }
    applyLook(this.finMat, look, S.film); this.finMat.uniforms.uTex.value = this.rtC.texture; this.finMat.uniforms.uT.value = t;
    this.quad.material = this.finMat; r.setRenderTarget(null); r.render(this.quadScene, this.quadCam);
    if (this.captions.length) {
      let any = false;
      for (const c of this.captions) {
        const on = t >= c.t0 && t < c.t1; c.mesh.visible = on; any ||= on;
        if (on) c.mesh.material.opacity = Math.min(1, (t - c.t0) / c.fade, (c.t1 - t) / c.fade);
      }
      if (any) { r.autoClear = false; r.render(this.capScene, this.capCam); r.autoClear = true; }
    }
    const credit = this.streetMapCredits?.get(this.activeShot(t));
    if (credit) {
      this.creditScene.add(credit);
      r.autoClear = false; r.render(this.creditScene, this.creditCamera); r.autoClear = true;
      this.creditScene.remove(credit);
    }
    if (want) { this.mediaWant = null; if (this.realtime) this.syncMedia(want); }
    return { t };
  }
}

function seekVideo(video, at) {
  if (!video.paused) video.pause();
  if (Math.abs(video.currentTime - at) < 0.002 && video.readyState >= 2 && !video.seeking) return Promise.resolve();
  return new Promise(done => {
    const timer = setTimeout(done, 4000);
    video.addEventListener('seeked', () => { clearTimeout(timer); done(); }, { once: true });
    video.currentTime = at;
  });
}

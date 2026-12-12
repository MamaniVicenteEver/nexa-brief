// Sovereign · compilador de escena (JSON → línea de tiempo) y renderizador por cuadro.
// Un cuadro depende solo de T (segundos): sin reloj, sin Math.random, sin estado entre cuadros.
import { GL } from './gl.js';
import { normalizeKeys, sampleKeys, continuousTangents, sampleContinuousKeys, ease, noise1, rgba, clamp, lerp } from './math.js';
import { viewMatrix, chain, translate, rotate, scale, mul, STAGE_H } from './mat.js';
import { loadImage, resolveColor, posterCanvas, flagCanvas, starCanvas, textCanvas } from './assets.js';
import { seekVideo } from './video.js';
import { LAYERS } from '../layers/index.js';
import { SHADERS, transitionUniforms } from '../fx/transitions.js';
import { FS_FINISH, finishUniforms } from '../fx/finish.js';
import { FS_IMAGE, imageUniforms } from '../layers/basic.js';

const NO_ANIM = Object.freeze({ x: 0, y: 0, s: 1, r: 0, o: 1 });
const CAMERA_DEFAULTS = Object.freeze({ x: 0, y: 0, zoom: 1, rot: 0 });
const FULL = new Float32Array([2, 0, 0, 0, -2, 0, -1, 1, 1]); // uv (0..1, y abajo) → pantalla completa
const FULL_FLIP = new Float32Array([2, 0, 0, 0, 2, 0, -1, -1, 1]); // para muestrear destinos (y arriba)
const FS_COPY = `#version 300 es
precision highp float; uniform sampler2D u_src; in vec2 v_uv; out vec4 o; void main(){ o=texture(u_src,v_uv); }`;

// ---------------------------------------------------------------- compilación
export function compileScene(scene, engine) {
  const warnings = [];
  const pal = { ...(engine.palettes[scene.palette || 'default'] || {}), ...(scene.paletteOverrides || {}) };
  const defaults = engine.catalog?.layers || {};
  const shots = (scene.shots || []).map((s, i) => {
    if (!(s.t1 > s.t0)) warnings.push(`shots[${i}] (${s.id}): t1 debe ser mayor que t0`);
    const cam = s.camera || {};
    const layers = (s.layers || []).map((L, j) => {
      if (!LAYERS[L.type]) throw new Error(`shots[${i}].layers[${j}]: tipo de capa desconocido «${L.type}»`);
      const d = defaults[L.type]?.defaults || {};
      const full = { ...structuredClone(d), ...L };
      full.animKeys = normalizeKeys(L.anim, { x: 0, y: 0, s: 1, r: 0, o: 1 });
      full._key = `${s.id}#${j}`;
      if (L.portrait) full._portrait = { ...full, ...L.portrait }; // ajustes de la capa solo en vertical (x, y, w, h, rot, enabled...)
      return full;
    });
    const camKeys = normalizeKeys(cam.keys, CAMERA_DEFAULTS) || [{ t: 0, ...CAMERA_DEFAULTS }];
    return {
      ...s, layers, dur: s.t1 - s.t0,
      camKeys,
      camTangents: cam.interpolation === 'continuous' ? continuousTangents(camKeys, Object.keys(CAMERA_DEFAULTS)) : null,
      shake: cam.shake || [], drift: cam.drift || null,
    };
  });
  const shotsById = Object.fromEntries(shots.map(s => [s.id, s]));
  const transitions = (scene.transitions || []).map((T, i) => {
    for (const k of ['from', 'to']) if (T[k] && !shotsById[T[k]]) throw new Error(`transitions[${i}]: no existe el plano «${T[k]}»`);
    if (!(T.t1 > T.t0)) warnings.push(`transitions[${i}]: t1 debe ser mayor que t0`);
    return { ...T, coverLayers: (T.layers || []).map((L, j) => ({ ...structuredClone(defaults[L.type]?.defaults || {}), ...L, animKeys: normalizeKeys(L.anim, { x: 0, y: 0, s: 1, r: 0, o: 1 }), _key: `tr${i}#${j}` })) };
  }).sort((a, b) => a.t0 - b.t0);
  const duration = scene.duration ?? Math.max(...shots.map(s => s.t1));
  return { ...scene, palette: pal, shots, shotsById, transitions, duration, fps: scene.fps || 30, warnings };
}

// ---------------------------------------------------------------- renderizador
export class Renderer {
  constructor(canvas, { engineBase, engine }) {
    this.canvas = canvas; this.engineBase = engineBase; this.engine = engine;
    this.gl = new GL(canvas); this.images = {}; this.textures = new Map(); this.states = new Map(); this.cache = new Map();
    this.emblems = engine.emblems; this.current = null;
  }
  color(c) { return resolveColor(this.scene.palette, c); }
  rgba(c, a) { return rgba(this.color(c), a); }
  cached(k, fn) { if (!this.cache.has(k)) this.cache.set(k, fn()); return this.cache.get(k); }
  tex(key) {
    if (!this.textures.has('img:' + key)) { const img = this.images[key]; if (!img) throw new Error(`Falta el medio «${key}»`); this.textures.set('img:' + key, this.gl.texture(img)); }
    return this.textures.get('img:' + key);
  }
  namedTexture(name) { const t = this.textures.get('named:' + name); if (!t) throw new Error(`Textura desconocida «${name}»`); return t; }

  async load(scene, sceneURL, { onProgress } = {}) {
    this.scene = scene; this.sceneURL = sceneURL;
    const videoAssets = new Set(scene.video_assets || []);
    const entries = Object.entries(scene.assets || {}).filter(([key]) => !videoAssets.has(key));
    let done = 0;
    await Promise.all(entries.map(async ([k, rel]) => { this.images[k] = await loadImage(new URL(rel, sceneURL)); onProgress?.(++done / entries.length); }));
    for (const [name, spec] of Object.entries(scene.textures || {})) {
      let c;
      if (spec.type === 'poster') c = posterCanvas({ ...spec, paper: this.color(spec.paper || '@paperLight'), emblems: (spec.emblems || []).map(e => ({ ...e, color: this.color(e.color || '@red') })), headline: spec.headline && { ...spec.headline, color: this.color(spec.headline.color || '@red') } }, this);
      else if (spec.type === 'flag') c = flagCanvas({ ...spec, field: this.color(spec.field || '@red'), emblems: (spec.emblems || []).map(e => ({ ...e, color: this.color(e.color || '@gold') })) }, this);
      else if (spec.type === 'star') c = starCanvas({ ...spec, light: this.color(spec.light || '@red'), dark: this.color(spec.dark || '@redDark') });
      else if (spec.type === 'text') c = textCanvas({ ...spec, color: this.color(spec.color || '#fff') });
      else throw new Error(`Tipo de textura desconocido «${spec.type}»`);
      this.textures.set('named:' + name, this.gl.texture(c));
    }
    const all = [...scene.shots.flatMap(s => s.layers), ...scene.transitions.flatMap(t => t.coverLayers)];
    for (const L of all) this.states.set(L._key, await LAYERS[L.type].prepare(this, L));
  }

  // Seek every visible clip before rendering a deterministic frame.
  async prepareFrame(T) {
    const transition = this.activeTransition(T);
    const shots = transition ? [this.scene.shotsById[transition.from], this.scene.shotsById[transition.to]] : [this.activeShot(T)];
    const pending = [];
    for (const shot of shots.filter(Boolean)) {
      const lt = (T - shot.t0) * (shot.speed ?? 1);
      for (const layer of shot.layers) {
        if (!layer.video || layer.enabled === false) continue;
        const start = layer.t0 ?? 0, end = layer.t1 ?? shot.dur;
        if (lt < start || lt >= end) continue;
        const state = this.states.get(layer._key);
        pending.push(seekVideo(state, (layer.video.source_in ?? 0) + lt - start, this.gl));
      }
    }
    await Promise.all(pending);
  }

  // Cámara del plano en tiempo local lt (con deriva y sacudidas).
  camera(shot, lt, aspect) {
    const k = shot.camTangents ? sampleContinuousKeys(shot.camKeys, shot.camTangents, lt) : sampleKeys(shot.camKeys, lt);
    const cam = { x: k.x, y: k.y, zoom: k.zoom, rot: k.rot };
    if (shot.drift) { const d = shot.drift, fq = d.freq ?? 0.3; cam.x += noise1(lt * fq, 11) * (d.x ?? 0.08); cam.y += noise1(lt * fq, 12) * (d.y ?? 0.05); cam.rot += noise1(lt * fq, 13) * (d.rot ?? 0.15); }
    for (const s of shot.shake) {
      const tt = lt - s.at; if (tt < 0 || tt > (s.dur ?? 0.5)) continue;
      const decay = Math.pow(1 - tt / (s.dur ?? 0.5), 2), fq = s.freq ?? 22, a = s.amp ?? 0.12;
      cam.x += noise1(tt * fq, 31) * a * decay; cam.y += noise1(tt * fq, 32) * a * decay; cam.rot += noise1(tt * fq, 33) * a * 4 * decay;
    }
    if (aspect < 1 && shot.portrait) { cam.x += shot.portrait.x ?? 0; cam.y += shot.portrait.y ?? 0; cam.zoom *= shot.portrait.zoom ?? 1; }
    return cam;
  }

  drawLayers(layers, lt, T, cam, aspect, H) {
    for (const L0 of layers) {
      const L = aspect < 1 && L0._portrait ? L0._portrait : L0;
      if (L.enabled === false) continue;
      const t0 = L.t0 ?? -1e9, t1 = L.t1 ?? 1e9; if (lt < t0 || (L.endExclusive ? lt >= t1 : lt > t1)) continue;
      const k = L.animKeys ? sampleKeys(L.animKeys, lt) : NO_ANIM;
      let op = (L.opacity ?? 1) * (k.o ?? 1);
      if (L.fadeIn) op *= clamp((lt - (L.t0 ?? 0)) / L.fadeIn);
      if (L.fadeOut) op *= clamp((t1 - lt) / L.fadeOut);
      if (op <= 0.001) continue;
      const kp = 1 + (L.depth ?? 0);
      const camL = L.fixed ? { x: 0, y: 0, zoom: 1, rot: 0 } : { x: cam.x * kp, y: cam.y * kp, zoom: Math.max(0.05, 1 + (cam.zoom - 1) * kp), rot: cam.rot * (L.rotFollow ?? 1) };
      const pv = L.pivot || [L.x ?? 0, L.y ?? 0];
      const sway = L.sway ? { x: noise1(lt * (L.sway.freq ?? 0.4), 41 + (L.seed ?? 0)) * (L.sway.x ?? 0), y: noise1(lt * (L.sway.freq ?? 0.4), 42 + (L.seed ?? 0)) * (L.sway.y ?? 0), r: noise1(lt * (L.sway.freq ?? 0.4), 43 + (L.seed ?? 0)) * (L.sway.r ?? 0) } : { x: 0, y: 0, r: 0 };
      const MA = chain(translate(pv[0] + k.x + sway.x, pv[1] + k.y + sway.y), rotate(((k.r ?? 0) + sway.r) * Math.PI / 180), scale(k.s ?? 1), translate(-pv[0], -pv[1]));
      const M = mul(viewMatrix(camL, aspect), MA);
      const f = { t: lt, T, M, opacity: op, k, aspect, ppu: H / (STAGE_H / camL.zoom) * (k.s ?? 1), cam: camL };
      this.gl.blend(L.blend || 'normal');
      LAYERS[L.type].draw(this, L, this.states.get(L._key), f);
      this.gl.blend();
    }
  }

  renderShot(id, T, targetName, size, opts = {}) {
    const shot = typeof id === 'string' ? this.scene.shotsById[id] : id;
    const g = this.gl, prev = this.current;
    const [W, H] = size || [this.canvas.width, this.canvas.height];
    const tgt = g.target(targetName, W, H);
    this.current = tgt; g.bind(tgt, this.rgba(shot.bg || '#000000'));
    const lt = (T - shot.t0) * (shot.speed ?? 1), aspect = W / H; // speed: la receta se ajusta a la duración del plano
    const cam = this.camera(shot, lt, aspect); if (opts.zoom) cam.zoom *= opts.zoom;
    this.drawLayers(shot.layers, lt, T, cam, aspect, H);
    this.current = prev; if (prev) g.bind(prev);
    return tgt.tex;
  }

  activeShot(T) { let s = null; for (const x of this.scene.shots) if (T >= x.t0 && T < x.t1) s = x; return s || (T >= this.scene.duration ? this.scene.shots[this.scene.shots.length - 1] : null); }
  activeTransition(T) { for (const t of this.scene.transitions) if (T >= t.t0 && T < t.t1) return t; return null; }

  finishFor(T, tr, shot, p) {
    const base = this.scene.finish || {};
    const fA = { ...base, ...((tr ? (tr.from && this.scene.shotsById[tr.from]) : shot)?.finish || {}) };
    if (!tr) return fA;
    const fB = { ...base, ...((tr.to && this.scene.shotsById[tr.to])?.finish || {}) };
    const out = {};
    for (const k of new Set([...Object.keys(fA), ...Object.keys(fB)])) out[k] = typeof fA[k] === 'number' && typeof fB[k] === 'number' ? lerp(fA[k], fB[k], p) : (p < 0.5 ? fA[k] ?? fB[k] : fB[k] ?? fA[k]);
    return out;
  }

  frame(T) {
    const g = this.gl, W = this.canvas.width, H = this.canvas.height;
    T = clamp(T, 0, this.scene.duration - 1e-4);
    const main = g.target('main', W, H), tr = this.activeTransition(T);
    let shot = null, p = 0;
    if (tr) {
      p = ease(tr.ease || 'inOutSine', (T - tr.t0) / (tr.t1 - tr.t0));
      const texA = tr.from ? this.renderShot(tr.from, T, 'trA') : null;
      const texB = tr.to ? this.renderShot(tr.to, T, 'trB') : null;
      this.current = main; g.bind(main, [0, 0, 0, 1]);
      if (tr.type === 'cover' || tr.type === 'cut') {
        const base = p < (tr.switch ?? 0.5) ? texA : texB;
        if (base) { g.use(g.program('copy', FS_COPY), { u_m: FULL_FLIP, u_src: base }); g.draw(); }
        if (tr.coverLayers.length) this.drawLayers(tr.coverLayers, T - tr.t0, T, { x: 0, y: 0, zoom: 1, rot: 0 }, W / H, H);
      } else {
        const fs = SHADERS[tr.type]; if (!fs) throw new Error(`Transición desconocida «${tr.type}»`);
        g.use(g.program('tr:' + tr.type, fs), { u_m: FULL_FLIP, u_a: texA || g.white, u_b: texB || g.white, u_hasA: texA ? 1 : 0, u_hasB: texB ? 1 : 0, u_aspect: W / H, ...transitionUniforms(this, tr, p) }); g.draw();
      }
      this.current = null;
    } else {
      shot = this.activeShot(T);
      if (shot) this.renderShot(shot, T, 'main'); else g.bind(main, [0, 0, 0, 1]);
    }
    const F = this.finishFor(T, tr, shot, p);
    g.bind(null, [0, 0, 0, 1]);
    g.use(g.program('finish', FS_FINISH), { u_m: FULL_FLIP, u_src: main.tex, ...finishUniforms(this, F, Math.round(T * this.scene.fps), T, W, H) }); g.draw();
    return { shot: shot?.id || null, transition: tr ? `${tr.type}:${tr.from}→${tr.to}` : null };
  }
}
export { FULL, FS_IMAGE, imageUniforms };

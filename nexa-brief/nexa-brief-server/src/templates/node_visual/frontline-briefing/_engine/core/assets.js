// Frontline · carga de recursos: imágenes → texturas, fuentes (canvas + typeface 3D), emblemas SVG y fronteras.
import * as THREE from '../vendor/three.module.js';
import { FontLoader } from '../vendor/FontLoader.js';
import { rng } from './anim.js';

const fetchJSON = async url => { const r = await fetch(url); if (!r.ok) throw new Error(`${r.status}: ${url}`); return r.json(); };

export class Assets {
  constructor(engineBase, sceneBase, renderer) {
    this.engineBase = engineBase; this.sceneBase = sceneBase; this.renderer = renderer;
    this.images = new Map(); this.textures = new Map(); this.videos = []; this.typefaces = new Map(); this.fonts = {}; this.emblems = {};
    this.missing = [];
  }
  url(src) {
    if (/^(https?:|data:|blob:)/.test(src)) return src;
    if (src.startsWith('engine:')) return new URL(src.slice(7), this.engineBase).href;
    return new URL(src, this.sceneBase).href;
  }
  async loadImage(src) {
    const u = this.url(src);
    if (!this.images.has(u)) this.images.set(u, new Promise(ok => {
      const im = new Image(); im.crossOrigin = 'anonymous'; im.decoding = 'async';
      im.onload = () => ok(im); im.onerror = () => { this.missing.push(src); ok(null); }; im.src = u;
    }));
    return this.images.get(u);
  }
  // Clip de video: un <video> silencioso por capa; el motor lo lleva al instante exacto antes de dibujar.
  isVideo(ref) { return /\.(mp4|webm|m4v|mov)(\?|#|$)/i.test(this.resolve(ref || '')); }
  async videoTexture(ref) {
    const src = this.resolve(ref);
    const video = document.createElement('video');
    Object.assign(video, { muted: true, playsInline: true, preload: 'metadata', crossOrigin: 'anonymous', loop: false });
    video.setAttribute('muted', ''); video.setAttribute('playsinline', '');
    const ok = await new Promise(done => {
      const timer = setTimeout(() => done(video.readyState >= 1), 8000);
      // solo metadatos: decenas de <video> con preload auto saturan al navegador; el cuadro se pide con la búsqueda exacta
      video.addEventListener('loadedmetadata', () => { clearTimeout(timer); done(true); }, { once: true });
      video.addEventListener('error', () => { clearTimeout(timer); done(false); }, { once: true });
      video.src = this.url(src); video.load();
    });
    if (!ok) { this.missing.push(ref); return null; }
    // three.js toma el tamaño de image.width/height: en un <video> valen 0 si no se fijan.
    video.width = video.videoWidth; video.height = video.videoHeight;
    const tex = new THREE.Texture(video);
    tex.minFilter = THREE.LinearFilter; tex.magFilter = THREE.LinearFilter; tex.generateMipmaps = false;
    tex.needsUpdate = true; tex.userData.aspect = video.videoWidth / video.videoHeight; tex.userData.video = video;
    this.videos.push(video);
    return tex;
  }
  // Textura a partir de un id de scene.assets, una ruta, o "emblem:<id>".
  async texture(ref, { repeat = false } = {}) {
    if (!ref) return null;
    if (!ref.startsWith('emblem:') && this.isVideo(ref)) return this.videoTexture(ref);
    const key = `${ref}|${repeat}`;
    if (this.textures.has(key)) return this.textures.get(key);
    const p = (async () => {
      let source;
      if (ref.startsWith('emblem:')) source = await this.emblemCanvas(ref.slice(7), 512);
      else source = await this.loadImage(this.resolve(ref));
      if (!source) return null;
      const tex = source instanceof HTMLCanvasElement ? new THREE.CanvasTexture(source) : new THREE.Texture(source);
      tex.anisotropy = 4; tex.generateMipmaps = true; tex.minFilter = THREE.LinearMipmapLinearFilter;
      if (repeat) tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.needsUpdate = true; tex.userData.aspect = (source.naturalWidth || source.width) / (source.naturalHeight || source.height);
      return tex;
    })();
    this.textures.set(key, p); return p;
  }
  resolve(ref) { const a = this.sceneAssets?.[ref]; return a ? (typeof a === 'string' ? a : a.src) : ref; }

  async loadFonts(fontsPreset) {
    this.fonts = fontsPreset;
    await Promise.all(Object.entries(fontsPreset).map(async ([id, f]) => {
      const face = new FontFace(f.family, `url(${new URL('fonts/' + f.file, this.engineBase)})`, { weight: String(f.weight || 400), style: 'normal' });
      try { await face.load(); document.fonts.add(face); } catch (e) { console.warn('[frontline] fuente', id, e.message); }
    }));
    await document.fonts.ready;
  }
  css(fontId, size, { italic = false } = {}) {
    const f = this.fonts[fontId] || this.fonts.display;
    return `${italic ? 'italic ' : ''}${f.weight || 400} ${size}px "${f.family}"`;
  }
  async typeface(fontId) {
    const f = this.fonts[fontId] || this.fonts.display;
    const file = f.typeface || this.fonts.display.typeface;
    if (!this.typefaces.has(file)) this.typefaces.set(file, fetchJSON(new URL('fonts/' + file, this.engineBase)).then(j => new FontLoader().parse(j)));
    return this.typefaces.get(file);
  }

  async loadEmblems(preset) {
    this.emblemDefs = preset;
  }
  // Emblema a canvas (SVG del motor o imagen). Se cachea por tamaño.
  async emblemCanvas(id, size = 512) {
    const key = `${id}@${size}`;
    if (this.emblems[key]) return this.emblems[key];
    const def = this.emblemDefs?.[id];
    const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d');
    if (def) {
      const src = def.svg ? `engine:emblems/${def.svg}` : def.image ? this.resolve(def.image) : null;
      const im = src ? await this.loadImage(src) : null;
      if (im) { const k = Math.min(size / (im.naturalWidth || size), size / (im.naturalHeight || size)); const w = (im.naturalWidth || size) * k, h = (im.naturalHeight || size) * k; g.drawImage(im, (size - w) / 2, (size - h) / 2, w, h); }
    } else this.missing.push('emblem:' + id);
    this.emblems[key] = c; return c;
  }

  async loadGeo() {
    if (this.geo) return this.geo;
    if (!window.KIT_WORLD_50m) await new Promise((ok, no) => { const s = document.createElement('script'); s.src = new URL('vendor/countries-50m.js', this.engineBase); s.onload = ok; s.onerror = no; document.head.append(s); });
    if (!window.topojson) await new Promise((ok, no) => { const s = document.createElement('script'); s.src = new URL('vendor/topojson-client.min.js', this.engineBase); s.onload = ok; s.onerror = no; document.head.append(s); });
    const topo = window.KIT_WORLD_50m; const fc = window.topojson.feature(topo, topo.objects.countries);
    const byId = new Map();
    for (const f of fc.features) {
      const keys = [f.id, f.properties?.name, (f.properties?.name || '').toLowerCase()].filter(Boolean);
      for (const k of keys) byId.set(String(k), f);
    }
    this.geo = { byId, features: fc.features }; return this.geo;
  }
}

// Ruido de grano/grunge reutilizable (canvas). Determinista por semilla.
const grungeCache = new Map();
export function grungeCanvas(size = 512, seed = 3, density = 0.5) {
  const key = `${size}|${seed}|${density}`;
  if (grungeCache.has(key)) return grungeCache.get(key);
  const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d');
  const r = rng(seed);
  g.fillStyle = '#fff'; g.fillRect(0, 0, size, size);
  // manchas
  for (let i = 0; i < 260 * density; i++) {
    const x = r() * size, y = r() * size, rad = (r() ** 3) * size * 0.06 + 1;
    const gr = g.createRadialGradient(x, y, 0, x, y, rad); const a = 0.05 + r() * 0.25;
    gr.addColorStop(0, `rgba(0,0,0,${a})`); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(x - rad, y - rad, rad * 2, rad * 2);
  }
  // rayones finos
  g.strokeStyle = 'rgba(0,0,0,0.5)';
  for (let i = 0; i < 120 * density; i++) {
    g.lineWidth = 0.5 + r() * 1.2; g.beginPath(); const x = r() * size, y = r() * size, a = r() * Math.PI, l = r() * size * 0.15;
    g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke();
  }
  // motas
  for (let i = 0; i < 2600 * density; i++) { g.fillStyle = `rgba(0,0,0,${0.2 + r() * 0.6})`; const s = r() * 2.2 + 0.4; g.fillRect(r() * size, r() * size, s, s); }
  grungeCache.set(key, c); return c;
}

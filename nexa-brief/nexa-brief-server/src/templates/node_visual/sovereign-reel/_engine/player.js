// Sovereign · reproductor. index.html de cada video solo carga este módulo.
// Orden de configuración: ?scene= → config.json → assets/config.json → <script id="default-config">.
// ?t=<s> congela el cuadro · ?aspect=9x16|16x9 · ?controls=1 usa _tools/player/bridge.js · ?paused no arranca solo.
import { compileScene, Renderer } from './core/renderer.js';

export const engineBase = new URL('./', import.meta.url);
const fetchJSON = async url => { const r = await fetch(url); if (!r.ok) throw new Error(`${r.status}: ${url}`); return r.json(); };

let enginePromise = null;
export function loadEngine() {
  enginePromise ??= (async () => {
    const [catalog, palettes, emblems, looks] = await Promise.all(['catalog.json', 'presets/palettes.json', 'presets/emblems.json', 'presets/looks.json'].map(p => fetchJSON(new URL(p, engineBase))));
    const font = new FontFace('SovereignDisplay', `url(${new URL('fonts/Oswald-700.ttf', engineBase)})`, { weight: '700' });
    await font.load(); document.fonts.add(font); await document.fonts.ready;
    return { catalog, palettes, emblems, looks };
  })();
  return enginePromise;
}

export function outputSize(aspect, maxLong = 1920) {
  const portrait = aspect === '9x16';
  const long = Math.min(maxLong, Math.round(Math.max(innerWidth, innerHeight) * Math.min(2, devicePixelRatio || 1)));
  const L = Math.max(640, Math.min(maxLong, long));
  return portrait ? [Math.round(L * 9 / 16), L] : [L, Math.round(L * 9 / 16)];
}

// Monta una escena en un canvas. Devuelve { renderer, scene, render(t) }.
export async function mount(canvas, sceneOrURL, { aspect = '16x9', maxLong = 1920, base } = {}) {
  const engine = await loadEngine();
  const raw = typeof sceneOrURL === 'string' || sceneOrURL instanceof URL ? await fetchJSON(sceneOrURL) : sceneOrURL;
  const sceneURL = typeof sceneOrURL === 'string' || sceneOrURL instanceof URL ? new URL(sceneOrURL, location.href) : (base || location.href);
  const look = engine.looks[raw.finish?.look || raw.look || 'trailer'] || {};
  const scene = compileScene({ ...raw, finish: { ...look, ...(raw.finish || {}) } }, engine);
  for (const w of scene.warnings) console.warn('[sovereign]', w);
  const [W, H] = outputSize(aspect, maxLong); canvas.width = W; canvas.height = H;
  const renderer = new Renderer(canvas, { engineBase, engine });
  await renderer.load(scene, sceneURL);
  return { renderer, scene, render: t => renderer.frame(t) };
}

async function boot() {
  const qs = new URLSearchParams(location.search);
  let config = JSON.parse(document.getElementById('default-config')?.textContent ?? '{}');
  for (const p of ['assets/config.json', 'config.json']) { try { config = { ...config, ...(await fetchJSON(new URL(p, location.href))) }; break; } catch { /* siguiente */ } }
  const sceneURL = new URL(qs.get('scene') ?? config.scene ?? 'assets/scene.json', location.href);
  const auto = innerWidth < innerHeight ? '9x16' : '16x9';
  const aspect = (qs.get('aspect') || (qs.get('view') === 'portrait' ? '9x16' : qs.get('view') === 'landscape' ? '16x9' : auto)).replace(':', 'x');
  const canvas = document.querySelector('canvas'), audio = document.querySelector('audio'), button = document.getElementById('play');
  const { renderer, scene, render } = await mount(canvas, sceneURL, { aspect, maxLong: Number(qs.get('res')) || 1920 });
  const total = scene.duration;
  document.documentElement.dataset.view = aspect === '9x16' ? 'portrait' : 'landscape';
  const fit = () => { const k = Math.min(innerWidth / canvas.width, innerHeight / canvas.height); canvas.style.width = canvas.width * k + 'px'; canvas.style.height = canvas.height * k + 'px'; };
  addEventListener('resize', fit); fit();

  const audioSrc = config.audio === null ? null : config.audio?.src ?? scene.audio?.out ?? 'assets/song.mp3';
  let hasAudio = audioSrc !== null;
  if (hasAudio) {
    audio.src = new URL(audioSrc, location.href);
    audio.preload = 'auto';
    audio.addEventListener('error', () => { hasAudio = false; });
  }
  // Reloj: el audio manda cuando suena; sin audio, un reloj de pared solo para la vista previa.
  let forced = qs.has('t') ? Math.max(0, Math.min(total, Number(qs.get('t')) || 0)) : (qs.has('headless') ? 0 : null);
  let wall = null;
  const now = () => (forced != null ? forced : hasAudio ? audio.currentTime : wall ? Math.min(total, (performance.now() - wall.start) / 1000 + wall.from) : 0);
  const draw = t => { const info = render(Math.max(0, Math.min(total, t))); return info; };
  const hasVideo = (scene.video_assets || []).length > 0;
  let frameSequence = 0, framePending = false;
  const drawPrepared = async t => {
    const sequence = ++frameSequence;
    await renderer.prepareFrame(t);
    if (sequence === frameSequence) return draw(t);
  };
  const seek = async t => {
    forced = Math.max(0, Math.min(total, Number(t) || 0));
    if (hasVideo) await drawPrepared(forced); else draw(forced);
  };
  const playing = () => (hasAudio ? !audio.paused : !!wall);
  const play = async () => {
    let from = forced ?? now(); if (from >= total - 0.03) from = 0;
    forced = null;
    if (hasAudio) { audio.currentTime = from; try { await audio.play(); } catch (e) { if (e.name === 'NotAllowedError') { forced = from; throw e; } hasAudio = false; } }
    if (!hasAudio) wall = { start: performance.now(), from };
    button.hidden = true;
  };
  const pause = () => { const t = now(); if (hasAudio) audio.pause(); wall = null; return seek(t); };
  const endListeners = new Set();
  const finish = () => {
    wall = null;
    forced = total;
    if (hasVideo) void drawPrepared(total).catch(showError); else draw(total);
    if (qs.get('controls') !== '1') button.hidden = false;
    for (const listener of endListeners) listener();
  };
  // Do not expose the seek API until the first clip frame can be decoded.
  if (hasVideo) await renderer.prepareFrame(forced ?? 0);
  const cuts = scene.shots.map(s => ({ t0: s.t0, t1: s.t1, type: 'shot', seg: { text: s.label || s.id } }));
  window.__promo = { total, scenes: () => cuts.concat([{ t0: total, t1: total, type: 'end', seg: { text: '' } }]), prepare: async () => true, seek, release() { forced = null; }, missingAnchors: () => [], play, pause };
  window.__nexaProtoControl = { setTime: (t, freeze = true) => (freeze ? seek(t) : (forced = null, hasVideo ? drawPrepared(t) : draw(t))), release() { forced = null; } };
  window.__sovereign = { renderer, scene, render: hasVideo ? drawPrepared : draw, get time() { return now(); } };
  if (qs.get('controls') === '1') {
    await new Promise((ok, no) => { const s = document.createElement('script'); s.src = new URL('../../../_tools/player/bridge.js', engineBase); s.onload = ok; s.onerror = no; document.head.append(s); });
    window.NexaPlayerBridge.attach({
      duration: () => total, currentTime: () => now(), play, pause,
      async seek(t) { const was = playing(); if (hasAudio) audio.currentTime = Math.max(0, Math.min(total, t)); await seek(t); if (was) { forced = null; if (!hasAudio) wall = { start: performance.now(), from: t }; } },
      setVolume(v, m) { audio.volume = v; audio.muted = m; }, onEnded(cb) { endListeners.add(cb); },
    });
  }
  function loop() {
    if (forced == null && playing()) {
      const t = now();
      if (!hasAudio && t >= total) finish();
      else if (hasVideo) {
        if (!framePending) {
          framePending = true;
          void drawPrepared(t).catch(showError).finally(() => { framePending = false; });
        }
      } else draw(t);
    }
    requestAnimationFrame(loop);
  }
  button.addEventListener('click', () => play().catch(() => { button.hidden = false; }));
  canvas.addEventListener('click', () => (playing() ? pause() : play().catch(() => { button.hidden = false; })));
  addEventListener('keydown', e => { if (e.code === 'Space') { e.preventDefault(); playing() ? pause() : play().catch(() => {}); } });
  if (audioSrc !== null) audio.addEventListener('ended', finish);
  draw(forced ?? 0); document.documentElement.dataset.ready = 'true'; requestAnimationFrame(loop);
  if (forced == null && !qs.has('paused') && qs.get('controls') !== '1') play().catch(() => { button.hidden = false; });
}

function showError(e) { const el = document.getElementById('status'); if (el) { el.textContent = e.message; el.hidden = false; } console.error(e); }
if (document.querySelector('canvas[data-sovereign]')) boot().catch(showError);

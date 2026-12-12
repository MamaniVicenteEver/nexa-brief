// Frontline · reproductor. El index.html de cada video solo carga este módulo.
// Orden de configuración: ?scene= → config.json → assets/config.json → <script id="default-config">.
// ?t=<s> congela el cuadro · ?aspect=9x16|16x9 · ?controls=1 usa _tools/player/bridge.js · ?paused no arranca solo · ?res=<lado largo>.
import { Engine, compileScene } from './core/engine.js';

export const engineBase = new URL('./', import.meta.url);
const fetchJSON = async url => { const r = await fetch(url); if (!r.ok) throw new Error(`${r.status}: ${url}`); return r.json(); };

let presetsPromise = null;
export function loadPresets() {
  presetsPromise ??= (async () => {
    const names = ['fonts', 'looks', 'emblems', 'transitions', 'flags'];
    const vals = await Promise.all(names.map(n => fetchJSON(new URL(`presets/${n}.json`, engineBase))));
    return Object.fromEntries(names.map((n, i) => [n, vals[i]]));
  })();
  return presetsPromise;
}

export function outputSize(aspect, maxLong = 1920) {
  const portrait = aspect === '9x16';
  const L = Math.max(640, Math.min(maxLong, 1920));
  return portrait ? [Math.round(L * 9 / 16), L] : [L, Math.round(L * 9 / 16)];
}

// Monta una escena en un canvas. Devuelve { engine, scene, render(t) }.
// baseURL: desde dónde se resuelven los recursos cuando se pasa la escena como objeto (Showcase).
export async function mount(canvas, sceneOrURL, { aspect = '16x9', maxLong = 1920, onProgress, baseURL } = {}) {
  const presets = await loadPresets();
  const isURL = typeof sceneOrURL === 'string' || sceneOrURL instanceof URL;
  const raw = isURL ? await fetchJSON(sceneOrURL) : sceneOrURL;
  const sceneURL = isURL ? new URL(sceneOrURL, location.href) : new URL(baseURL ?? location.href, location.href);
  const scene = compileScene(raw, presets);
  for (const w of scene.warnings) console.warn('[frontline]', w);
  const [W, H] = outputSize(aspect, maxLong); canvas.width = W; canvas.height = H;
  const engine = new Engine(canvas, { engineBase, presets });
  await engine.load(scene, sceneURL, { onProgress });
  return { engine, scene, render: t => engine.frame(t) };
}

async function boot() {
  const qs = new URLSearchParams(location.search);
  let config = JSON.parse(document.getElementById('default-config')?.textContent ?? '{}');
  for (const p of ['assets/config.json', 'config.json']) { try { config = { ...config, ...(await fetchJSON(new URL(p, location.href))) }; break; } catch { /* siguiente */ } }
  const sceneURL = new URL(qs.get('scene') ?? config.scene ?? 'assets/scene.json', location.href);
  const auto = innerWidth < innerHeight ? '9x16' : '16x9';
  const aspect = (qs.get('aspect') || (qs.get('view') === 'portrait' ? '9x16' : qs.get('view') === 'landscape' ? '16x9' : auto)).replace(':', 'x');
  const canvas = document.querySelector('canvas'), audio = document.querySelector('audio'), button = document.getElementById('play'), status = document.getElementById('status');
  const { engine, scene, render } = await mount(canvas, sceneURL, { aspect, maxLong: Number(qs.get('res')) || 1920, onProgress: k => { if (status && k < 1) { status.hidden = false; status.textContent = `Cargando ${Math.round(k * 100)} %`; } } });
  if (status) status.hidden = true;
  const total = scene.duration;
  document.documentElement.dataset.view = aspect === '9x16' ? 'portrait' : 'landscape';
  const fit = () => { const k = Math.min(innerWidth / canvas.width, innerHeight / canvas.height); canvas.style.width = canvas.width * k + 'px'; canvas.style.height = canvas.height * k + 'px'; };
  addEventListener('resize', fit); fit();

  const audioSrc = config.audio === null ? null : config.audio?.src ?? scene.audio?.src ?? 'assets/song.mp3';
  let hasAudio = audioSrc !== null && !qs.has('mute');
  if (hasAudio) { audio.src = new URL(audioSrc, location.href); audio.preload = 'auto'; audio.addEventListener('error', () => { hasAudio = false; }); }
  const offset = scene.audio?.offset ?? 0;
  let forced = qs.has('t') ? Math.max(0, Math.min(total, Number(qs.get('t')) || 0)) : (qs.has('headless') ? 0 : null);
  let wall = null;
  const now = () => (forced != null ? forced : hasAudio ? audio.currentTime - offset : wall ? Math.min(total, (performance.now() - wall.start) / 1000 + wall.from) : 0);
  const draw = t => render(Math.max(0, Math.min(total, t)));
  const seek = async t => { forced = Math.max(0, Math.min(total, Number(t) || 0)); engine.realtime = false; await engine.prepare(forced); draw(forced); };
  const playing = () => (hasAudio ? !audio.paused : !!wall);
  const play = async () => {
    let from = forced ?? now(); if (from >= total - 0.03) from = 0;
    forced = null;
    if (hasAudio) { audio.currentTime = from + offset; try { await audio.play(); } catch (e) { if (e.name === 'NotAllowedError') { forced = from; throw e; } hasAudio = false; } }
    if (!hasAudio) wall = { start: performance.now(), from };
    button.hidden = true;
  };
  const pause = () => { const t = now(); if (hasAudio) audio.pause(); wall = null; return seek(t); };
  const endListeners = new Set();
  const finish = () => { wall = null; forced = total; engine.realtime = false; draw(total); if (qs.get('controls') !== '1') button.hidden = false; for (const l of endListeners) l(); };
  const cuts = scene.shots.map(s => ({ t0: s.t0, t1: s.t1, type: 'shot', seg: { text: s.label || s.id } }));
  window.__promo = { total, scenes: () => cuts.concat([{ t0: total, t1: total, type: 'end', seg: { text: '' } }]), prepare: async () => true, seek, release() { forced = null; }, missingAnchors: () => [], missingAssets: () => [...engine.assets.missing], play, pause };
  window.__nexaProtoControl = { setTime: (t, freeze = true) => (freeze ? seek(t) : (forced = null, draw(t))), release() { forced = null; } };
  window.__frontline = { engine, scene, render: draw, warnings: engine.warnings, layout: t => engine.labelBoxes(t), get time() { return now(); } };
  if (qs.get('controls') === '1') {
    await new Promise((ok, no) => { const s = document.createElement('script'); s.src = new URL('../../../_tools/player/bridge.js', engineBase); s.onload = ok; s.onerror = no; document.head.append(s); });
    window.NexaPlayerBridge.attach({
      duration: () => total, currentTime: () => now(), play, pause,
      async seek(t) { const was = playing(); if (hasAudio) audio.currentTime = Math.max(0, Math.min(total, t)) + offset; await seek(t); if (was) { forced = null; if (!hasAudio) wall = { start: performance.now(), from: t }; } },
      setVolume(v, m) { audio.volume = v; audio.muted = m; }, onEnded(cb) { endListeners.add(cb); },
    });
  }
  function loop() {
    const live = forced == null && playing(); engine.realtime = live;
    if (live) { const t = now(); if (t >= total) finish(); else draw(t); }
    requestAnimationFrame(loop);
  }
  button.addEventListener('click', () => play().catch(() => { button.hidden = false; }));
  canvas.addEventListener('click', () => (playing() ? pause() : play().catch(() => { button.hidden = false; })));
  addEventListener('keydown', e => { if (e.code === 'Space') { e.preventDefault(); playing() ? pause() : play().catch(() => {}); } });
  if (audioSrc !== null) audio.addEventListener('ended', finish);
  await engine.prepare(forced ?? 0); draw(forced ?? 0); document.documentElement.dataset.ready = 'true'; requestAnimationFrame(loop);
  if (forced == null && !qs.has('paused') && qs.get('controls') !== '1') play().catch(() => { button.hidden = false; });
}

function showError(e) { const el = document.getElementById('status'); if (el) { el.textContent = e.message; el.hidden = false; } console.error(e); }
if (document.querySelector('canvas[data-frontline]')) boot().catch(showError);

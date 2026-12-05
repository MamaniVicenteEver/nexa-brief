// Frontline · Showcase. ?only=<id> muestra un componente solo, en bucle y sin controles (vista previa del catálogo).
// Sin ?only: galería con la lista de componentes y una única vista previa (un solo contexto WebGL a la vez).
// ?aspect=16x9|9x16 · ?t=<s> congela el cuadro · ?res=<lado largo>
import { mount } from './player.js';

const qs = new URLSearchParams(location.search);
const base = new URL('./', import.meta.url);
const fetchJSON = async u => { const r = await fetch(u); if (!r.ok) throw new Error(`${r.status}: ${u}`); return r.json(); };

// Recorta un plano de la escena completa y lo deja empezando en 0, sin transición de entrada ni subtítulos.
function isolate(raw, shotId) {
  const sh = raw.shots.find(s => s.id === shotId); if (!sh) throw new Error(`plano no encontrado: ${shotId}`);
  const dur = sh.t1 - sh.t0; const { in: _in, ...rest } = sh;
  return { ...raw, duration: dur, captions: null, shots: [{ ...rest, t0: 0, t1: dur }] };
}

// Los montajes de archivo contienen varios planos con relojes internos propios.
function isolateSequence(raw, shotIds) {
  const shots = shotIds.map(id => {
    const shot = raw.shots.find(s => s.id === id);
    if (!shot) throw new Error(`plano no encontrado: ${id}`);
    return shot;
  });
  if (!shots.length) throw new Error('montaje sin planos');
  const start = shots[0].t0;
  const end = shots[shots.length - 1].t1;
  return { ...raw, duration: end - start, captions: null, shots: shots.map((shot, index) => {
    const { in: transition, ...rest } = shot;
    return { ...rest, ...(index && transition ? { in: transition } : {}), t0: shot.t0 - start, t1: shot.t1 - start };
  }) };
}

async function single(id) {
  document.body.className = 'single';
  const comp = await fetchJSON(new URL('showcase/components.json', base));
  const e = comp.entries.find(x => x.id === id); if (!e) throw new Error(`componente desconocido: ${id}`);
  const sceneURL = new URL(e.example.scene, base); let raw = await fetchJSON(sceneURL);
  if (e.example.shots) raw = isolateSequence(raw, e.example.shots);
  else if (e.example.shot) raw = isolate(raw, e.example.shot);
  const canvas = document.createElement('canvas'); document.body.append(canvas);
  const aspect = (qs.get('format') || qs.get('aspect') || '16x9').replace(':', 'x');
  const { render, scene } = await mount(canvas, raw, { aspect, maxLong: Number(qs.get('res')) || 1280, baseURL: sceneURL });
  const fit = () => { const k = Math.min(innerWidth / canvas.width, innerHeight / canvas.height); canvas.style.width = canvas.width * k + 'px'; canvas.style.height = canvas.height * k + 'px'; };
  addEventListener('resize', fit); fit();
  const total = scene.duration; const frozen = qs.has('t') ? Number(qs.get('t')) : qs.get('autoplay') === '0' ? 0 : null; const start = performance.now();
  const seek = async t => { render(Math.max(0, Math.min(total, t))); };
  window.__promo = { total, seek, scenes: () => [{ t0: 0, t1: total, type: 'shot', seg: { text: e.label } }], prepare: async () => true, release() {}, missingAnchors: () => [], play() {}, pause() {} };
  window.__frontline = { scene, render };
  render(frozen ?? 0); document.documentElement.dataset.ready = 'true';
  window.parent.postMessage({ type: 'nexa-animation-ready' }, location.origin);
  if (frozen == null) { const loop = () => { render(((performance.now() - start) / 1000) % total); requestAnimationFrame(loop); }; requestAnimationFrame(loop); }
}

async function gallery() {
  document.body.className = 'gallery';
  const comp = await fetchJSON(new URL('showcase/components.json', base));
  const list = document.getElementById('list'), frame = document.getElementById('preview'), title = document.getElementById('title'), info = document.getElementById('info'), params = document.getElementById('params');
  const show = e => {
    for (const el of list.querySelectorAll('button')) el.toggleAttribute('aria-current', el.dataset.id === e.id);
    frame.src = `showcase.html?only=${encodeURIComponent(e.id)}&aspect=${qs.get('aspect') || '16x9'}`;
    title.textContent = `${e.label} · ${e.id}`; info.textContent = e.summary;
    params.innerHTML = '';
    for (const [k, p] of Object.entries(e.params || {})) {
      const tr = document.createElement('tr');
      for (const v of [k, p.type, String(p.default ?? ''), p.summary || '']) { const td = document.createElement('td'); td.textContent = v; tr.append(td); }
      params.append(tr);
    }
    history.replaceState(null, '', `?id=${encodeURIComponent(e.id)}`);
  };
  for (const g of comp.groups) {
    const h = document.createElement('h2'); h.textContent = g.label; list.append(h);
    for (const e of comp.entries.filter(x => g.families.includes(x.family))) {
      const b = document.createElement('button'); b.dataset.id = e.id; b.textContent = e.label; b.title = e.summary; b.onclick = () => show(e); list.append(b);
    }
  }
  show(comp.entries.find(x => x.id === qs.get('id')) || comp.entries[0]);
}

(qs.get('only') ? single(qs.get('only')) : gallery()).catch(err => { window.parent.postMessage({ type: 'nexa-animation-error' }, location.origin); const p = document.createElement('p'); p.className = 'error'; p.textContent = err.message; document.body.append(p); console.error(err); });

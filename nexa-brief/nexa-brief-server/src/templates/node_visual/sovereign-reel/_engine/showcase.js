// Sovereign · galería del Showcase: un componente o un plano aislado, animado solo, sin botones.
// ?only=<nombre>&aspect=16x9|9x16&bg=<color>&loop=1&autoplay=1&bare=1&still&framePosition=first|middle|last&res=<px>
import { mount, engineBase } from './player.js';

const qs = new URLSearchParams(location.search), status = document.getElementById('status');
const frozen = qs.has('still') || qs.get('autoplay') === '0';
const looping = qs.get('loop') !== '0';
const aspect = (qs.get('aspect') || '16x9').replace(':', 'x');
const json = async u => { const r = await fetch(u); if (!r.ok) throw new Error(`No se pudo cargar ${u} (${r.status}).`); return r.json(); };
const ready = () => { status.hidden = true; document.documentElement.dataset.ready = 'true'; parent.postMessage({ type: 'nexa-animation-ready' }, location.origin); };

// Deja solo el plano pedido y los planos que muestra a través de portales (en ese orden: el pedido manda).
function isolate(raw, id) {
  const byId = new Map(raw.shots.map(s => [s.id, s]));
  const main = byId.get(id); if (!main) throw new Error(`La escena no tiene el plano «${id}».`);
  const deps = new Set();
  const walk = s => { for (const L of s.layers || []) if (L.shot && !deps.has(L.shot) && byId.has(L.shot)) { deps.add(L.shot); walk(byId.get(L.shot)); } };
  walk(main);
  const shots = raw.shots.filter(s => deps.has(s.id) && s.id !== id).concat([main]);
  const assets = Object.create(null), textures = Object.create(null);
  const visit = value => {
    if (typeof value === 'string') {
      if (Object.hasOwn(raw.assets || {}, value)) assets[value] = raw.assets[value];
      if (Object.hasOwn(raw.textures || {}, value) && !Object.hasOwn(textures, value)) {
        textures[value] = raw.textures[value];
        visit(textures[value]);
      }
    } else if (value && typeof value === 'object') {
      Object.values(value).forEach(visit);
    }
  };
  visit(shots);
  return { scene: { ...raw, shots, assets, textures, transitions: [], audio: undefined }, t0: main.t0, t1: main.t1 };
}

function index(components) {
  const groups = {};
  for (const c of components) (groups[c.name.split('.')[0]] ||= []).push(c);
  const box = document.createElement('main'); box.className = 'index';
  box.innerHTML = '<h1>Sovereign · componentes</h1>' + Object.entries(groups).map(([g, list]) =>
    `<h2>${g}</h2><ul>${list.map(c => `<li><a href="?only=${encodeURIComponent(c.name)}">${c.label}</a> <small>${c.name}</small></li>`).join('')}</ul>`).join('');
  document.body.append(box); document.documentElement.dataset.ready = 'true';
}

async function boot() {
  const { components } = await json(new URL('showcase/components.json', engineBase));
  const name = qs.get('only');
  if (!name) { status.hidden = true; index(components); return; }
  const item = components.find(c => c.name === name);
  if (!item) throw new Error(`Componente desconocido: ${name}`);
  const sceneURL = new URL(item.demo.scene, engineBase);
  let raw = await json(sceneURL), t0 = 0, t1 = raw.duration;
  if (item.demo.shot) ({ scene: raw, t0, t1 } = isolate(raw, item.demo.shot));
  if (item.demo.loop) [t0, t1] = item.demo.loop;
  const bg = qs.get('bg');
  if (bg && !item.demo.shot) raw = { ...raw, shots: raw.shots.map(s => ({ ...s, bg })) };
  document.body.style.background = bg || (item.demo.shot ? '#000' : raw.shots.at(-1).bg || '#000');

  const canvas = document.createElement('canvas'); document.body.append(canvas);
  const { render } = await mount(canvas, raw, { aspect, maxLong: Number(qs.get('res')) || 1280, base: sceneURL });
  const dur = Math.max(0.05, t1 - t0 - 1e-3);
  const at = s => t0 + (looping ? s % dur : Math.min(s, dur));
  if (frozen) {
    window.__promo = { total: t1 - t0, pause() {}, seek(t) { render(t0 + Math.max(0, Math.min(dur, t))); } };
    const p = qs.get('framePosition');
    render(p === 'middle' ? t0 + dur / 2 : p === 'last' ? t0 + dur : t0);
    ready(); return;
  }
  render(t0); ready();
  const epoch = performance.now(); let last = 0;
  const tick = now => { if (now - last >= 1000 / 30) { last = now; render(at((now - epoch) / 1000)); } requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
}

boot().catch(error => {
  status.hidden = false; status.setAttribute('role', 'alert'); status.textContent = error.message;
  document.documentElement.dataset.ready = 'error'; parent.postMessage({ type: 'nexa-animation-error' }, location.origin); console.error(error);
});

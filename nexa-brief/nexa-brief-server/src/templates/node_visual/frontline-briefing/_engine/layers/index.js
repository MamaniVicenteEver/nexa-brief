// Frontline · registro de componentes (type → fábrica). Cada fábrica devuelve { obj, update(lt, t) }.
import { title3d, label, tag, panel, sprite, backdrop, roundel, flag } from './objects.js';
import { territory, arrow, front } from './geo.js';
import { particles } from './particles.js';
import { image, shape, bars, city } from './screen.js';
import { pumpjack, pipes, ordnance, flagplane, newspaper, shards, rig } from './props.js';

export const LAYERS = {
  title3d, label, text: label, tag, panel, sprite, backdrop, roundel, flag,
  territory, arrow, front,
  smoke: (d, w) => particles(d, w, d.preset || 'smoke'), clouds: (d, w) => particles(d, w, 'clouds'),
  rockets: (d, w) => particles(d, w, 'rockets'), snow: (d, w) => particles(d, w, 'snow'), embers: (d, w) => particles(d, w, 'embers'),
  image, shape, bars, city,
  pumpjack, pipes, ordnance, flagplane, newspaper, shards, rig,
};

export async function createLayer(def, world) {
  const f = LAYERS[def.type];
  if (!f) { console.warn('[frontline] tipo de capa desconocido:', def.type); world.engine.warnings.push(`capa desconocida: ${def.type}`); return null; }
  try { return await f(def, world); } catch (e) { console.error('[frontline] capa', def.type, def.id, e); world.engine.warnings.push(`capa ${def.id || def.type}: ${e.message}`); return null; }
}

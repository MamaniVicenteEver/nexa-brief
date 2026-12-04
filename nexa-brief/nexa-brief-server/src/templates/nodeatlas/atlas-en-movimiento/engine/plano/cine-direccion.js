import {clamp, unmercator} from '../tactico/util.js';
import {createView, mercator, transform} from './view.js';

function smoothstep(value) {
  const x = clamp(value);
  return x * x * (3 - 2 * x);
}

// The episode owns the beats. The renderer only interprets them in the selected format.
export function createCineDirection(scene) {
  if (scene.estilo !== 'v3-cine' || !scene.cine) return null;
  const {encuadres = [], elementos = {}, adicionales = [], luz = []} = scene.cine;
  const lights = luz.map(cue => ({...cue, centro: scene.places?.[cue.centro] ?? cue.centro}));
  const shots = encuadres.flatMap(shot => {
    const framing = shot[scene.formato];
    return framing ? [{...shot, framing}] : [];
  });
  scene.items = scene.items.flatMap(item => {
    const patch = elementos[item.id];
    if (patch === false) return [];
    return [patch ? {...item, ...patch} : item];
  });
  scene.items.push(...adicionales);

  function shotAt(t) {
    const shot = shots.find(({inicio, fin}) => inicio <= t && t < fin);
    if (!shot) return null;
    const fadeIn = shot.entrada > 0 ? smoothstep((t - shot.inicio) / shot.entrada) : 1;
    const fadeOut = shot.salida > 0 ? smoothstep((shot.fin - t) / shot.salida) : 1;
    return {framing: shot.framing, strength: Math.min(fadeIn, fadeOut)};
  }

  return {
    cameraAt(pose, t, width, height) {
      const shot = shotAt(t);
      if (!shot) return pose;
      const {zoom = 0, x = 0, y = 0, centro, zoomFinal, rumbo} = shot.framing;
      const amount = shot.strength;
      const next = {...pose, zoom: pose.zoom + zoom * amount};
      if (Number.isFinite(zoomFinal)) next.zoom += (zoomFinal - next.zoom) * amount;
      if (Number.isFinite(rumbo)) {
        const bearing = pose.bearing ?? 0;
        const delta = ((rumbo - bearing + 540) % 360) - 180;
        next.bearing = bearing + delta * amount;
      }
      if (centro) {
        const [px,py] = mercator(pose.lon,pose.lat);
        const [cx,cy] = mercator(...centro);
        [next.lon,next.lat] = unmercator(px + (cx - px) * amount,py + (cy - py) * amount);
      }
      if (!x && !y) return next;
      const view = createView(next, width, height);
      const center = transform(view.screenToMercator,
        width * (.5 - x * shot.strength), height * (.5 - y * shot.strength));
      const [lon, lat] = unmercator(center.x, center.y);
      return {...next, lon, lat};
    },
    veilAt(t) {
      const shot = shotAt(t);
      return shot ? (shot.framing.velo ?? 0) * shot.strength : 0;
    },
    labelsAt(t) {
      return shotAt(t)?.framing.rotulos;
    },
    lightAt(t) {
      const cue = lights.find(({inicio, fin}) => inicio <= t && t < fin);
      if (!cue) return null;
      const envelope = Math.min(smoothstep((t - cue.inicio) / cue.entrada),
        smoothstep((cue.fin - t) / cue.salida));
      return {center: cue.centro, radius: cue.radio, strength: cue.intensidad * envelope};
    },
  };
}

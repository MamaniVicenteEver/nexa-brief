// Frontline · colocación de capas: marco base por mundo + desplazamiento, rumbo, inclinación, giro y escala animados.
// Globo: at = {lon, lat, alt}  → X = este, Y = arriba (normal), Z = sur. Una pieza "de pie" mira hacia +Z (sur).
// Maqueta (stage): at = [x, y, z] en metros. Pantalla (screen): at = [x, y] en px de 1920x1080, origen al centro, Y hacia arriba.
import * as THREE from '../vendor/three.module.js';
import { DEG } from './anim.js';

export const R = 100; // radio del globo en unidades del motor (1 u ≈ 63,7 km)

export function geoVec(lon, lat, alt = 0, out = new THREE.Vector3()) {
  const la = lat * DEG, lo = lon * DEG, r = R + alt;
  return out.set(r * Math.cos(la) * Math.sin(lo), r * Math.sin(la), r * Math.cos(la) * Math.cos(lo));
}
const _n = new THREE.Vector3(), _e = new THREE.Vector3(), _s = new THREE.Vector3(), _p = new THREE.Vector3(), _Y = new THREE.Vector3(0, 1, 0);
export function geoFrame(lon, lat, alt = 0, out = new THREE.Matrix4()) {
  geoVec(lon, lat, alt, _p); _n.copy(_p).normalize();
  const north = _s.copy(_Y).addScaledVector(_n, -_n.y); if (north.lengthSq() < 1e-8) north.set(0, 0, -1); north.normalize();
  _e.crossVectors(north, _n).normalize();
  const south = north.clone().negate();
  return out.makeBasis(_e, _n, south).setPosition(_p);
}
// Rumbo/distancia en km sobre el globo → lon/lat (para recorridos cortos).
export function kmToDeg(lat, dxKm, dyKm) { return [dxKm / (111.32 * Math.cos(lat * DEG)), dyKm / 110.57]; }

const _m = new THREE.Matrix4(), _r = new THREE.Matrix4(), _q = new THREE.Quaternion(), _eul = new THREE.Euler();
// Matriz de una capa a partir de valores ya resueltos (snap = {at, offset, heading, tilt, roll, scale}).
export function layerMatrix(world, snap, face, out = new THREE.Matrix4()) {
  const at = snap.at;
  if (world.kind === 'globe') {
    const a = Array.isArray(at) ? { lon: at[0], lat: at[1], alt: at[2] } : (at || {});
    geoFrame(a.lon ?? 0, a.lat ?? 0, a.alt ?? 0, out);
  } else {
    const a = Array.isArray(at) ? at : at ? [at.x ?? 0, at.y ?? 0, at.z ?? 0] : [0, 0, 0];
    out.makeTranslation(a[0] || 0, a[1] || 0, a[2] || 0);
  }
  const off = snap.offset;
  if (off) out.multiply(_m.makeTranslation(off[0] || 0, off[1] || 0, off[2] || 0));
  let heading = snap.heading || 0;
  if (face === 'yaw' && world.camera) {
    const inv = _r.copy(out).invert(); const c = new THREE.Vector3().setFromMatrixPosition(world.camera.matrix).applyMatrix4(inv);
    heading += Math.atan2(c.x, c.z) / DEG;
  }
  if (face === 'camera' && world.camera) {
    const pos = new THREE.Vector3().setFromMatrixPosition(out);
    _q.setFromRotationMatrix(world.camera.matrix);
    out.compose(pos, _q, new THREE.Vector3(1, 1, 1));
    if (snap.roll) out.multiply(_m.makeRotationZ(snap.roll * DEG));
  } else {
    _eul.set((snap.tilt || 0) * DEG, heading * DEG, (snap.roll || 0) * DEG, 'YXZ');
    out.multiply(_m.makeRotationFromEuler(_eul));
  }
  const s = snap.scale ?? 1;
  if (Array.isArray(s)) out.multiply(_m.makeScale(s[0], s[1], s[2] ?? 1)); else if (s !== 1) out.multiply(_m.makeScale(s, s, s));
  return out;
}

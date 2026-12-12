// Frontline · mundos de un plano: globe (globo terráqueo con cámara geográfica), stage (maqueta 3D) y screen (composición 2D en perspectiva).
import * as THREE from '../vendor/three.module.js';
import { NOISE, fogUniforms } from './glsl.js';
import { R, geoVec } from './place.js';
import { sample, sampleSpline, normKeys, shake, DEG, clamp } from './anim.js';
import { createLayer } from '../layers/index.js';

const sphereCache = new Map();
const sphere = (r, w, h) => { const k = `${r}|${w}|${h}`; if (!sphereCache.has(k)) sphereCache.set(k, new THREE.SphereGeometry(r, w, h)); return sphereCache.get(k); };

export const GLOBE_DEFAULTS = {
  texture: 'engine:textures/earth-8k.jpg',
  patches: [{ src: 'engine:textures/earth-europe.jpg', bounds: [-25, 25, 75, 75] }],
  levels: [0.34, 0.66], ocean: '#323232', land: '#d6d4cf', detail: 0.10, relief: 1.0,
  sun: [-0.55, 0.65, 0.55], ambient: 0.42,
  haze: { color: '#dcdcdc', power: 3.2, amount: 0.85 },
  atmosphere: { color: '#a9adb2', amount: 0.32 },
  clouds: { coverage: 0.52, opacity: 0.85, scale: 7.0, speed: 0.004, alt: 0.55 },
  space: '#050505',
};

function globeMaterial(base, patches, P) {
  const u = {
    uTex: { value: base }, uP0: { value: patches[0]?.tex || null }, uP1: { value: patches[1]?.tex || null },
    uB0: { value: new THREE.Vector4(...(patches[0]?.bounds || [0, 0, 0, 0])) }, uB1: { value: new THREE.Vector4(...(patches[1]?.bounds || [0, 0, 0, 0])) },
    uHas: { value: new THREE.Vector2(patches[0]?.tex ? 1 : 0, patches[1]?.tex ? 1 : 0) },
    uLevels: { value: new THREE.Vector2(...P.levels) }, uOcean: { value: new THREE.Color(P.ocean) }, uLand: { value: new THREE.Color(P.land) },
    // paletas sucesivas (globe.palettes) que la cámara mezcla con la clave map: 0 = base, 1 = primera, 2 = segunda
    uOcean1: { value: new THREE.Color(P.palettes?.[0]?.ocean ?? P.ocean) }, uLand1: { value: new THREE.Color(P.palettes?.[0]?.land ?? P.land) },
    uOcean2: { value: new THREE.Color(P.palettes?.[1]?.ocean ?? P.palettes?.[0]?.ocean ?? P.ocean) }, uLand2: { value: new THREE.Color(P.palettes?.[1]?.land ?? P.palettes?.[0]?.land ?? P.land) },
    uMapMix: { value: 0 },
    uDetail: { value: P.detail }, uSun: { value: new THREE.Vector3(...P.sun).normalize() }, uAmbient: { value: P.ambient },
    uHaze: { value: new THREE.Color(P.haze.color) }, uHazePow: { value: P.haze.power }, uHazeAmt: { value: P.haze.amount }, uDim: { value: 0 },
  };
  return new THREE.ShaderMaterial({
    uniforms: u,
    vertexShader: `varying vec3 vObj; varying vec3 vWorldN; varying vec3 vWorldP;
      void main(){ vObj = position; vWorldN = normalize(position); vec4 w = modelMatrix * vec4(position,1.0); vWorldP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `${NOISE}
      uniform sampler2D uTex, uP0, uP1; uniform vec4 uB0, uB1; uniform vec2 uHas, uLevels; uniform vec3 uOcean, uLand, uSun, uHaze, uOcean1, uLand1, uOcean2, uLand2; uniform float uMapMix;
      uniform float uDetail, uAmbient, uHazePow, uHazeAmt, uDim;
      varying vec3 vObj; varying vec3 vWorldN; varying vec3 vWorldP;
      float samplePatch(sampler2D t, vec4 b, vec2 ll, out float w){
        vec2 uv = vec2((ll.x - b.x) / (b.z - b.x), (ll.y - b.y) / (b.w - b.y));
        vec2 d = min(uv, 1.0 - uv); w = smoothstep(0.0, 0.03, min(d.x, d.y));
        return texture2D(t, uv).r;
      }
      void main(){
        vec3 n = normalize(vObj);
        float lon = atan(n.x, n.z); float lat = asin(clamp(n.y, -1.0, 1.0));
        vec2 ll = vec2(degrees(lon), degrees(lat));
        float u1 = lon / 6.2831853 + 0.5; float u2 = fract(u1 + 0.5) - 0.5;
        float uu = fwidth(u1) < fwidth(u2) + 1e-6 ? u1 : u2;
        vec2 uv = vec2(uu, lat / 3.1415927 + 0.5);
        float g = texture2D(uTex, uv).r;
        float w;
        if (uHas.x > 0.5) { float p = samplePatch(uP0, uB0, ll, w); g = mix(g, p, w); }
        if (uHas.y > 0.5) { float p = samplePatch(uP1, uB1, ll, w); g = mix(g, p, w); }
        float k = smoothstep(uLevels.x, uLevels.y, g);
        float det = (fbm2(ll * 9.0) - 0.5) + (vnoise2(ll * 55.0) - 0.5) * 0.6;
        vec3 oc = uMapMix < 1.0 ? mix(uOcean, uOcean1, uMapMix) : mix(uOcean1, uOcean2, clamp(uMapMix - 1.0, 0.0, 1.0));
        vec3 la = uMapMix < 1.0 ? mix(uLand, uLand1, uMapMix) : mix(uLand1, uLand2, clamp(uMapMix - 1.0, 0.0, 1.0));
        vec3 col = mix(oc, la, k) * (0.62 + 0.38 * g / max(uLevels.y, 0.01));
        col *= 1.0 + det * uDetail * (0.4 + k);
        float lam = max(dot(vWorldN, uSun), 0.0);
        col *= uAmbient + (1.0 - uAmbient) * lam;
        vec3 V = normalize(cameraPosition - vWorldP);
        float f = pow(1.0 - clamp(dot(vWorldN, V), 0.0, 1.0), uHazePow);
        col = mix(col, uHaze, clamp(f * uHazeAmt, 0.0, 1.0));
        col *= 1.0 - uDim;
        gl_FragColor = vec4(col, 1.0);
      }`,
  });
}

function cloudMaterial(P) {
  return new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { uT: { value: 0 }, uCov: { value: P.coverage }, uOp: { value: P.opacity }, uScale: { value: P.scale }, uSpeed: { value: P.speed }, uSun: { value: new THREE.Vector3(...GLOBE_DEFAULTS.sun).normalize() }, uFade: { value: 1 } },
    vertexShader: `varying vec3 vObj; varying vec3 vWP; void main(){ vObj = normalize(position); vec4 w = modelMatrix * vec4(position,1.0); vWP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `${NOISE} uniform float uT, uCov, uOp, uScale, uSpeed, uFade; uniform vec3 uSun; varying vec3 vObj; varying vec3 vWP;
      void main(){
        vec3 p = vObj * uScale + vec3(uT * uSpeed * 40.0, 0.0, uT * uSpeed * 17.0);
        float n = fbm3(p) * 0.75 + fbm3(p * 3.7 + 3.0) * 0.25;
        float a = smoothstep(uCov, uCov + 0.22, n) * uOp;
        float lam = 0.8 + 0.2 * max(dot(vObj, uSun), 0.0);
        vec3 V = normalize(cameraPosition - vWP); float grazing = clamp(dot(vObj, V), 0.0, 1.0);
        a *= mix(0.55, 1.0, grazing) * uFade;
        gl_FragColor = vec4(vec3(0.97) * lam, a);
        if (a < 0.01) discard;
      }`,
  });
}

function atmosphereMaterial(P) {
  return new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.BackSide, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color(P.color) }, uAmt: { value: P.amount } },
    vertexShader: `varying vec3 vN; varying vec3 vWP; void main(){ vN = normalize(position); vec4 w = modelMatrix * vec4(position,1.0); vWP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform vec3 uColor; uniform float uAmt; varying vec3 vN; varying vec3 vWP;
      void main(){ vec3 V = normalize(cameraPosition - vWP); float f = pow(clamp(1.0 + dot(vN, V) * 1.0, 0.0, 1.0), 6.0); gl_FragColor = vec4(uColor * f * uAmt, 1.0); }`,
  });
}

const deep = (a, b) => { const o = { ...a }; for (const [k, v] of Object.entries(b || {})) o[k] = v && typeof v === 'object' && !Array.isArray(v) ? deep(a[k] || {}, v) : v; return o; };

export class World {
  constructor(engine, shot) {
    this.engine = engine; this.shot = shot; this.kind = shot.world || 'globe';
    this.scene = new THREE.Scene(); this.layers = []; this.fog = fogUniforms();
    this.fog.uFogColor.value = new THREE.Color('#d8d8d8');
    this.camera = new THREE.PerspectiveCamera(40, engine.aspect, 0.01, 1000); this.camera.matrixAutoUpdate = false;
    const cam = shot.camera || {}; this.cam = { ...cam, keys: normKeys(cam.keys || []) };
    // vertical: el plano 2D muestra un ancho seguro (portraitWidth, 1500 px de diseño por defecto) y los fondos «cover» llenan toda la pantalla
    this.portraitW = cam.portraitWidth ?? engine.sceneDef?.portraitWidth ?? 1500;
    this.cover = engine.aspect < 1 ? [this.portraitW, this.portraitW / engine.aspect] : [1920, 1080];
    this.propKeys = {};
  }
  async build() {
    const E = this.engine, A = E.assets, s = this.shot;
    const bg = s.bg ?? (this.kind === 'globe' ? (E.sceneDef.globe?.space ?? GLOBE_DEFAULTS.space) : '#d9d9d6');
    this.scene.background = new THREE.Color(bg);
    if (this.kind === 'globe') {
      const P = deep(deep(GLOBE_DEFAULTS, E.sceneDef.globe || {}), s.globe || {});
      this.P = P;
      const base = await A.texture(P.texture);
      const patches = await Promise.all((P.patches || []).slice(0, 2).map(async p => ({ tex: await A.texture(p.src), bounds: p.bounds })));
      this.globeMat = globeMaterial(base, patches, P);
      const globe = new THREE.Mesh(sphere(R, 384, 192), this.globeMat); globe.renderOrder = 0; this.scene.add(globe);
      if (P.atmosphere?.amount > 0) { const atm = new THREE.Mesh(sphere(R * 1.035, 128, 64), atmosphereMaterial(P.atmosphere)); this.scene.add(atm); }
      if (P.clouds && P.clouds.opacity > 0) { this.cloudMat = cloudMaterial(P.clouds); const cl = new THREE.Mesh(sphere(R + (P.clouds.alt ?? 0.55), 256, 128), this.cloudMat); cl.renderOrder = 50; this.scene.add(cl); }
      this.fog.uFogColor.value = new THREE.Color(P.haze.color);
    }
    if (s.fog) { this.fog.uFogColor.value = new THREE.Color(s.fog.color || '#d8d8d8'); this.fog.uFogNear.value = s.fog.near ?? 50; this.fog.uFogFar.value = s.fog.far ?? 400; }
    let order = 10;
    // capas en pantalla (HUD) dentro de planos 3D: mundo screen superpuesto, sin fondo
    const hud = (s.layers || []).filter(l => l.space === 'screen' && l.enabled !== false);
    if (hud.length && this.kind !== 'screen') {
      this.overlay = new World(this.engine, { id: s.id + ':hud', world: 'screen', layers: hud.map(l => ({ ...l, space: undefined })), camera: s.hudCamera || {} });
      await this.overlay.build(); this.overlay.scene.background = null;
    }
    for (const def of s.layers || []) {
      if (def.enabled === false || (def.space === 'screen' && this.overlay)) continue;
      const L = await createLayer(def, this);
      if (!L) continue;
      L.def = def;
      if (L.obj) {
        L.obj.matrixAutoUpdate = false; if (L.obj.renderOrder === 0) L.obj.renderOrder = def.order ?? order;
        // three.js ordena primero por el renderOrder del grupo padre: toda capa va en un grupo para que el orden sea uniforme
        let node = L.obj; if (!node.isGroup) { node = new THREE.Group(); node.matrixAutoUpdate = false; node.renderOrder = L.obj.renderOrder; node.add(L.obj); }
        this.scene.add(node);
      }
      order += 1; this.layers.push(L);
    }
  }
  keysFor(prop) {
    if (!this.propKeys[prop]) this.propKeys[prop] = this.cam.keys.filter(k => k[prop] !== undefined).map(k => ({ t: k.t, v: k[prop], ease: k.ease }));
    return this.propKeys[prop];
  }
  camProp(prop, lt, def) {
    const k = this.keysFor(prop); if (!k.length) return this.cam[prop] ?? def;
    return this.cam.spline ? sampleSpline(k, lt, def) : sample(k, lt, def);
  }
  updateCamera(lt) {
    const E = this.engine, cam = this.camera, aspect = E.aspect;
    const fovBase = this.camProp('fov', lt, this.kind === 'screen' ? 30 : 40);
    const portrait = aspect < 1;
    cam.aspect = aspect;
    const sh = shake(this.cam.shake, lt, 11);
    if (this.kind === 'globe') {
      const lon = this.camProp('lon', lt, 30), lat = this.camProp('lat', lt, 45);
      const dist = Math.exp(this.camProp('logDist', lt, Math.log(this.camProp('dist', lt, 250))));
      const tilt = this.camProp('tilt', lt, 0) * DEG, head = this.camProp('heading', lt, 0) * DEG, roll = (this.camProp('roll', lt, 0) + sh[2] * 2) * DEG;
      const P = geoVec(lon, lat, 0), n = P.clone().normalize();
      const north = new THREE.Vector3(0, 1, 0).addScaledVector(n, -n.y).normalize(); const east = new THREE.Vector3().crossVectors(north, n).normalize();
      const F = north.clone().multiplyScalar(Math.cos(head)).addScaledVector(east, Math.sin(head));
      const z = n.clone().multiplyScalar(Math.cos(tilt)).addScaledVector(F, -Math.sin(tilt)).normalize();
      let y = n.clone().multiplyScalar(Math.sin(tilt)).addScaledVector(F, Math.cos(tilt)).normalize();
      let x = new THREE.Vector3().crossVectors(y, z);
      const xr = x.clone().multiplyScalar(Math.cos(roll)).addScaledVector(y, Math.sin(roll)); y = y.clone().multiplyScalar(Math.cos(roll)).addScaledVector(x, -Math.sin(roll)); x = xr;
      const C = P.clone().addScaledVector(z, dist).addScaledVector(x, sh[0] * dist * 0.01).addScaledVector(y, sh[1] * dist * 0.01);
      cam.matrix.makeBasis(x, y, z).setPosition(C);
      const h = Math.max(0.001, C.length() - R);
      cam.near = clamp(h * 0.04, 0.003, 4); cam.far = Math.sqrt(Math.max(0, (R + h) ** 2 - R * R)) * 1.15 + 40;
      this.altitude = h;
    } else if (this.kind === 'stage') {
      const pos = this.camProp('pos', lt, [0, 2, 10]), tgt = this.camProp('target', lt, [0, 0, 0]);
      const roll = (this.camProp('roll', lt, 0) + sh[2] * 2) * DEG;
      const p = new THREE.Vector3(...pos), t = new THREE.Vector3(...tgt);
      const m = new THREE.Matrix4().lookAt(p, t, new THREE.Vector3(0, 1, 0));
      if (roll) m.multiply(new THREE.Matrix4().makeRotationZ(roll));
      const ofs = new THREE.Vector3(sh[0] * 0.05, sh[1] * 0.05, 0).applyMatrix4(new THREE.Matrix4().extractRotation(m));
      cam.matrix.copy(m).setPosition(p.add(ofs)); cam.near = this.cam.near ?? 0.05; cam.far = this.cam.far ?? 2000;
    } else {
      // screen: plano de diseño 1920x1080 a la distancia D; zoom/x/y/rot animables
      const fov = fovBase; const D = 540 / Math.tan(fov * DEG / 2);
      const zoom = this.camProp('zoom', lt, 1), x = this.camProp('x', lt, 0) + sh[0] * 12, y = this.camProp('y', lt, 0) + sh[1] * 12, rot = (this.camProp('rot', lt, 0) + sh[2]) * DEG;
      const yaw = this.camProp('yaw', lt, 0) * DEG, pitch = this.camProp('pitch', lt, 0) * DEG;
      const m = new THREE.Matrix4().makeTranslation(x, y, 0).multiply(new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(pitch, yaw, rot, 'YXZ'))).multiply(new THREE.Matrix4().makeTranslation(0, 0, D / zoom));
      cam.matrix.copy(m); cam.near = 10; cam.far = D * 6;
    }
    // vertical: en 9:16 se conserva el encuadre horizontal central con un FOV más alto (portraitFov)
    const screenPortrait = 2 * Math.atan(Math.tan(fovBase * DEG / 2) * (this.cover[1] / 2) / 540) / DEG; // muestra portraitWidth x (portraitWidth / aspecto) del diseño
    cam.fov = portrait ? (this.cam.portraitFov ?? (this.kind === 'screen' ? screenPortrait : Math.min(120, fovBase * (this.cam.portraitFovScale ?? 1.35)))) : fovBase;
    cam.updateProjectionMatrix();
    const ox = this.camProp('ox', lt, 0), oy = this.camProp('oy', lt, 0);
    if (ox || oy) { cam.projectionMatrix.elements[8] += ox; cam.projectionMatrix.elements[9] += oy; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); }
    cam.updateMatrixWorld(true);
  }
  update(lt, t) {
    this.updateCamera(lt);
    if (this.cloudMat) { this.cloudMat.uniforms.uT.value = t; const fade = this.camProp('clouds', lt, 1); this.cloudMat.uniforms.uFade.value = fade; }
    if (this.globeMat) { this.globeMat.uniforms.uDim.value = this.camProp('dim', lt, 0); this.globeMat.uniforms.uMapMix.value = this.camProp('map', lt, 0); }
    for (const L of this.layers) L.update(lt, t);
    if (this.overlay) this.overlay.update(lt, t);
  }
}

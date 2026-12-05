// Frontline · posproceso: transiciones entre planos (pantalla completa) y acabado de película de archivo.
import * as THREE from '../vendor/three.module.js';
import { NOISE } from '../core/glsl.js';
import { BARS_OPACITY } from '../core/materials.js';

export const TRANSITIONS = { cut: 0, crossfade: 1, fog: 2, splatter: 3, bars: 4, wipe: 5, flash: 6, dip: 7, whip: 8, ink: 9, zoom: 10, cloth: 5 };

const quadVert = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

export function transitionMaterial() {
  return new THREE.ShaderMaterial({
    depthTest: false, depthWrite: false,
    uniforms: { uA: { value: null }, uB: { value: null }, uP: { value: 0 }, uType: { value: 1 }, uColor: { value: new THREE.Color('#e8e8e6') }, uColor2: { value: new THREE.Color('#0c0c0c') },
      uAngle: { value: 0.5 }, uSeed: { value: 1 }, uAspect: { value: 16 / 9 }, uCount: { value: 7 }, uSoft: { value: 0.25 }, uAmount: { value: 1 }, uBarOpacity: { value: BARS_OPACITY } },
    vertexShader: quadVert,
    fragmentShader: `${NOISE}
      uniform sampler2D uA, uB; uniform float uP, uAngle, uSeed, uAspect, uCount, uSoft, uAmount, uBarOpacity; uniform int uType; uniform vec3 uColor, uColor2; varying vec2 vUv;
      vec4 blurDir(sampler2D t, vec2 uv, vec2 d){ vec4 s = vec4(0.0); for (int i = 0; i < 12; i++){ float k = float(i) / 11.0 - 0.5; s += texture2D(t, uv + d * k); } return s / 12.0; }
      void main(){
        vec2 uv = vUv; float p = clamp(uP, 0.0, 1.0);
        vec4 A = texture2D(uA, uv), B = texture2D(uB, uv);
        vec2 q = vec2(uv.x * uAspect, uv.y);
        vec4 base = mix(A, B, smoothstep(0.42, 0.58, p));
        vec4 o = base;
        if (uType == 1) o = mix(A, B, p);
        else if (uType == 2) { // niebla/nubes blancas que se espesan y se abren
          float f = sin(3.14159 * p); float n = fbm2(q * 2.6 + vec2(p * 1.8 + uSeed, p * 0.4)) * 0.75 + fbm2(q * 7.0 - vec2(p * 2.4, uSeed)) * 0.25;
          float m = smoothstep(1.05 - f * 1.25, 1.05 - f * 1.25 + uSoft, n + f * 0.25);
          vec3 fogc = uColor * (0.9 + 0.12 * n);
          o = vec4(mix(base.rgb, fogc, clamp(m + f * f * f * 0.85, 0.0, 1.0) * uAmount), 1.0);
        }
        else if (uType == 3) { // salpicadura de tinta/sangre desde los bordes
          float f = sin(3.14159 * min(p * 1.08, 1.0)) * 1.12; float n = fbm2(q * 2.1 + uSeed * 3.1), n2 = fbm2(q * 9.0 + 2.0);
          float rad = length((uv - 0.5) * vec2(uAspect, 1.0)) / (0.5 * length(vec2(uAspect, 1.0)));
          float v = n * 0.75 + (1.0 - rad) * 0.62 + n2 * 0.08;
          float m = 1.0 - smoothstep(f - 0.035, f + 0.035, v);
          vec3 ink = uColor * (0.62 + 0.45 * n2);
          o = vec4(mix(base.rgb, ink, m * 0.93 * uAmount), 1.0);
        }
        else if (uType == 4) { // barras diagonales rojo/negro que barren
          float ang = uAngle; vec2 r = vec2(cos(ang) * q.x + sin(ang) * q.y, -sin(ang) * q.x + cos(ang) * q.y);
          float idx = floor(r.y * uCount + 50.0); float h = hash12(vec2(idx, uSeed));
          float local = p * 2.0 - h * 0.35; float cover = clamp(local, 0.0, 1.35);
          float x = r.x / (uAspect + 1.0) + 0.5;
          float inB = step(0.5, p);
          float front = p < 0.5 ? cover * 1.6 : (cover - 0.95) * 1.6;
          float bar = p < 0.5 ? step(x, front) : step(front, x);
          vec3 bc = mod(idx, 2.0) < 1.0 ? uColor : uColor2;
          vec4 under = inB > 0.5 ? B : A;
          float mask = bar * step(0.25, fract(r.y * uCount));
          if (p > 0.48 && p < 0.52) mask = mix(mask, 1.0, 0.9);
          o = vec4(mix(under.rgb, bc, mask * uBarOpacity), 1.0);
        }
        else if (uType == 5) { // barrido diagonal suave con borde oscuro (tela)
          vec2 dir = vec2(cos(uAngle), sin(uAngle)); float s = dot(q - vec2(uAspect * 0.5, 0.5), dir) / (0.5 * (abs(dir.x) * uAspect + abs(dir.y)));
          float n = fbm2(q * 3.0 + uSeed) - 0.5; float front = mix(-1.25, 1.25, p) + n * 0.18;
          float m = smoothstep(front - uSoft, front + uSoft, s);
          vec4 Ad = texture2D(uA, uv + dir * (1.0 - m) * 0.03 * sin(3.14159 * p));
          o = mix(B, Ad, m);
          float edge = exp(-pow((s - front) / (uSoft * 1.2 + 0.02), 2.0));
          o.rgb *= 1.0 - edge * 0.55 * uAmount;
          o.rgb = mix(o.rgb, uColor, edge * 0.35 * uAmount);
        }
        else if (uType == 6 || uType == 7) { float f = pow(sin(3.14159 * p), 0.7); o = vec4(mix(base.rgb, uType == 6 ? uColor : vec3(0.0), f), 1.0); }
        else if (uType == 8) { // latigazo con desenfoque direccional
          vec2 dir = vec2(cos(uAngle), sin(uAngle)) * vec2(1.0 / uAspect, 1.0);
          float k = p < 0.5 ? p * 2.0 : (1.0 - p) * 2.0; float sp = k * k * 0.6 * uAmount;
          o = p < 0.5 ? blurDir(uA, uv - dir * sp * 0.6, dir * sp) : blurDir(uB, uv + dir * sp * 0.6, dir * sp);
        }
        else if (uType == 9) { float n = fbm2(q * 3.4 + uSeed); float m = smoothstep(p * 1.3 - 0.15, p * 1.3 - 0.15 + uSoft * 0.4, n); o = mix(B, A, m); }
        else if (uType == 10) { // golpe de zoom
          vec2 c = uv - 0.5; float k = p < 0.5 ? p * 2.0 : (1.0 - p) * 2.0; float z = 1.0 + k * k * 0.8 * uAmount;
          vec4 s = vec4(0.0); for (int i = 0; i < 10; i++){ float f = 1.0 - float(i) * 0.018 * k; vec2 u2 = c / (z * f) + 0.5; s += p < 0.5 ? texture2D(uA, u2) : texture2D(uB, u2); } o = s / 10.0;
          o.rgb = mix(o.rgb, uColor, smoothstep(0.35, 0.5, k) * 0.0);
        }
        gl_FragColor = vec4(o.rgb, 1.0);
      }`,
  });
}

export const LOOK_DEFAULT = { desat: 1, redKeep: 1, redWidth: 0.07, contrast: 1.18, brightness: 1.0, gamma: 1.05, lift: 0.03, tint: '#f3efe8', tintAmount: 0.18, grain: 0.10, grainSize: 1.6, vignette: 0.55, scratches: 0.35, dust: 0.4, flicker: 0.035, weave: 0.0012, blackFloor: 0.02, redBoost: 1.05 };

export function finishMaterial() {
  const u = { uTex: { value: null }, uT: { value: 0 }, uRes: { value: new THREE.Vector2(1920, 1080) }, uTint: { value: new THREE.Color(LOOK_DEFAULT.tint) } };
  for (const [k, v] of Object.entries(LOOK_DEFAULT)) if (typeof v === 'number') u['u_' + k] = { value: v };
  return new THREE.ShaderMaterial({
    depthTest: false, depthWrite: false, uniforms: u, vertexShader: quadVert,
    fragmentShader: `${NOISE}
      uniform sampler2D uTex; uniform float uT; uniform vec2 uRes; uniform vec3 uTint;
      uniform float u_desat, u_redKeep, u_redWidth, u_contrast, u_brightness, u_gamma, u_lift, u_tintAmount, u_grain, u_grainSize, u_vignette, u_scratches, u_dust, u_flicker, u_weave, u_blackFloor, u_redBoost;
      varying vec2 vUv;
      vec3 rgb2hsv(vec3 c){ vec4 K = vec4(0.0, -1.0/3.0, 2.0/3.0, -1.0); vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g)); vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r)); float d = q.x - min(q.w, q.y); float e = 1.0e-10; return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x); }
      void main(){
        float fr = floor(uT * 24.0);
        vec2 uv = vUv + vec2(vnoise2(vec2(fr * 0.37, 1.0)) - 0.5, vnoise2(vec2(fr * 0.53, 7.0)) - 0.5) * u_weave;
        vec3 c = texture2D(uTex, uv).rgb;
        vec3 hsv = rgb2hsv(c);
        float hd = min(hsv.x, 1.0 - hsv.x);
        float red = (1.0 - smoothstep(u_redWidth, u_redWidth * 1.9, hd)) * smoothstep(0.18, 0.42, hsv.y) * smoothstep(0.05, 0.2, hsv.z);
        float l = dot(c, vec3(0.299, 0.587, 0.114));
        vec3 g = mix(c, vec3(l), u_desat * (1.0 - red * u_redKeep));
        g = mix(g, g * vec3(u_redBoost, 1.0, 1.0), red);
        g = mix(g, g * uTint, u_tintAmount);
        g = (g - 0.5) * u_contrast + 0.5;
        g = pow(max(g, 0.0), vec3(u_gamma)) * u_brightness;
        g = g * (1.0 - u_lift) + u_lift;
        g = max(g, vec3(u_blackFloor));
        // parpadeo de proyector
        g *= 1.0 - u_flicker * (vnoise2(vec2(fr * 0.9, 3.0)) - 0.5) * 2.0;
        // grano
        vec2 px = vUv * uRes / u_grainSize;
        float gn = (hash12(px + fr * 17.13) + hash12(px * 1.7 + fr * 3.1)) * 0.5 - 0.5;
        g += gn * u_grain * (1.2 - l * 0.6);
        // rayas verticales y polvo
        float sx = hash12(vec2(fr, 11.0)); float sc = step(0.55, hash12(vec2(fr, 5.0)));
        float line = (1.0 - smoothstep(0.0, 1.2 / uRes.x, abs(vUv.x - sx))) * sc * (0.5 + 0.5 * vnoise2(vec2(vUv.y * 9.0, fr)));
        g = mix(g, vec3(0.92), line * u_scratches * 0.5);
        float sx2 = hash12(vec2(fr * 1.3, 2.0)); float line2 = (1.0 - smoothstep(0.0, 1.6 / uRes.x, abs(vUv.x - sx2))) * step(0.7, hash12(vec2(fr, 8.0)));
        g = mix(g, vec3(0.05), line2 * u_scratches * 0.6);
        vec2 dc = floor(vUv * vec2(uRes.x / uRes.y, 1.0) * 220.0); float dh = hash12(dc + fr * 7.7);
        float dust = step(0.9993, dh) * (0.5 + 0.5 * hash12(dc * 3.3 + fr));
        g = mix(g, mix(vec3(0.03), vec3(0.95), step(0.5, hash12(dc + fr))), dust * u_dust);
        // viñeta
        vec2 v = (vUv - 0.5) * vec2(uRes.x / uRes.y, 1.0) / (0.5 * uRes.x / uRes.y);
        float vig = smoothstep(0.35, 1.25, length(v * vec2(1.0, 1.25)));
        g *= 1.0 - vig * u_vignette;
        gl_FragColor = vec4(clamp(g, 0.0, 1.0), 1.0);
      }`,
  });
}

export function applyLook(mat, look, film) {
  const L = { ...LOOK_DEFAULT, ...(look || {}) };
  // La textura de proyección se mantiene incluso cuando cambia el color del plano.
  for (const key of ['grain', 'scratches', 'dust', 'flicker']) {
    if (Number.isFinite(film?.[key])) L[key] = Math.max(L[key], film[key]);
  }
  for (const [k, v] of Object.entries(L)) if (typeof v === 'number' && mat.uniforms['u_' + k]) mat.uniforms['u_' + k].value = v;
  mat.uniforms.uTint.value.set(L.tint);
}
export function mixLooks(a, b, k) {
  const A = { ...LOOK_DEFAULT, ...(a || {}) }, B = { ...LOOK_DEFAULT, ...(b || {}) }; const o = { ...A };
  for (const key of Object.keys(A)) if (typeof A[key] === 'number') o[key] = A[key] + (B[key] - A[key]) * k;
  o.tint = k < 0.5 ? A.tint : B.tint; return o;
}

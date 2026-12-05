// Frontline · materiales propios (ShaderMaterial) con niebla compartida y uniforms animables.
import * as THREE from '../vendor/three.module.js';
import { NOISE, FOG_PARS_VERT, FOG_VERT, FOG_PARS_FRAG, FOG_FRAG } from './glsl.js';

export const BARS_OPACITY = 0.75;

export const color = c => new THREE.Color(c ?? '#ffffff');

// Tinta 3D (títulos extruidos, flechas, fichas): cara frontal con desgaste, laterales más oscuros.
export function inkMaterial(fog, { color: c = '#a3191b', side = null, grunge = 0.55, opacity = 1, light = [0.35, 0.8, 0.5], speck = 0.35, scale = 1 } = {}, front = true) {
  return new THREE.ShaderMaterial({
    transparent: true, depthWrite: true, side: THREE.DoubleSide,
    uniforms: { ...fog, uColor: { value: color(front ? c : (side || new THREE.Color(c).multiplyScalar(0.42))) }, uOpacity: { value: opacity }, uGrunge: { value: front ? grunge : grunge * 0.4 }, uSpeck: { value: front ? speck : 0 }, uLight: { value: new THREE.Vector3(...light).normalize() }, uScale: { value: scale } },
    vertexShader: `${FOG_PARS_VERT} varying vec3 vPos; varying vec3 vN;
      void main(){ vPos = position; vN = normalize(normalMatrix * normal); vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${NOISE} ${FOG_PARS_FRAG} uniform vec3 uColor; uniform float uOpacity, uGrunge, uSpeck, uScale; uniform vec3 uLight; varying vec3 vPos; varying vec3 vN;
      void main(){
        vec2 p = vPos.xy / uScale;
        float n = fbm2(p * 3.1);
        float sp = smoothstep(0.82, 0.9, vnoise2(p * 38.0)) * smoothstep(0.35, 0.75, fbm2(p * 5.0 + 9.0));
        float scr = smoothstep(0.93, 0.99, vnoise2(vec2(p.x * 2.0, p.y * 60.0)));
        float lit = 0.62 + 0.45 * max(dot(normalize(vN), normalize((viewMatrix * vec4(uLight,0.0)).xyz)), 0.0);
        vec3 col = uColor * lit * (1.0 - uGrunge * 0.45 + uGrunge * 0.55 * n);
        col = mix(col, vec3(0.92, 0.88, 0.84), clamp((sp + scr) * uSpeck, 0.0, 1.0));
        gl_FragColor = vec4(col, uOpacity);
        ${FOG_FRAG}
      }`,
  });
}

// Imagen: paneles de archivo, recortes, fondos. Ken Burns por uUV (escala, desplazamiento).
export function imageMaterial(fog, map, o = {}) {
  const m = new THREE.ShaderMaterial({
    transparent: true, depthWrite: o.depthWrite ?? true, side: THREE.DoubleSide,
    blending: o.blending === 'add' ? THREE.AdditiveBlending : o.blending === 'multiply' ? THREE.MultiplyBlending : THREE.NormalBlending,
    uniforms: {
      ...fog, uMap: { value: map }, uHasMap: { value: map ? 1 : 0 }, uColor: { value: color(o.color || '#ffffff') },
      uOpacity: { value: o.opacity ?? 1 }, uUV: { value: new THREE.Vector4(1, 1, 0, 0) }, uBright: { value: o.brightness ?? 1 },
      uContrast: { value: o.contrast ?? 1 }, uGray: { value: o.gray ?? 0 }, uBorder: { value: o.border ?? 0 }, uBorderColor: { value: color(o.borderColor || '#e9e4dc') },
      uFlicker: { value: 0 }, uInk: { value: o.ink ?? 0 }, uTint: { value: color(o.tint || '#ffffff') }, uTintAmt: { value: o.tint ? (o.tintAmount ?? 1) : 0 },
      uAspect: { value: o.aspect ?? 1 }, uTime: { value: 0 }, uFeather: { value: o.feather ?? 0 }, uScan: { value: o.scan ?? 0 }, uDim: { value: 0 },
    },
    vertexShader: `${FOG_PARS_VERT} varying vec2 vUv; void main(){ vUv = uv; vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${NOISE} ${FOG_PARS_FRAG}
      uniform sampler2D uMap; uniform float uHasMap, uOpacity, uBright, uContrast, uGray, uBorder, uFlicker, uInk, uTintAmt, uAspect, uTime, uFeather, uScan, uDim;
      uniform vec3 uColor, uBorderColor, uTint; uniform vec4 uUV; varying vec2 vUv;
      void main(){
        vec2 uv = (vUv - 0.5) / uUV.xy + 0.5 + uUV.zw;
        vec4 c = uHasMap > 0.5 ? texture2D(uMap, uv) : vec4(1.0);
        c.rgb *= uColor;
        float l = dot(c.rgb, vec3(0.299, 0.587, 0.114));
        c.rgb = mix(c.rgb, vec3(l), uGray);
        c.rgb = (c.rgb - 0.5) * uContrast + 0.5;
        c.rgb *= uBright * (1.0 - uFlicker * (0.5 + 0.5 * sin(uTime * 61.0 + vnoise2(vec2(uTime * 13.0, 1.0)) * 6.0)) * 0.35);
        if (uInk > 0.0) { float k = smoothstep(0.42, 0.58, l); c.rgb = mix(c.rgb, vec3(k), uInk); }
        c.rgb = mix(c.rgb, c.rgb * uTint, uTintAmt);
        if (uScan > 0.0) c.rgb *= 1.0 - uScan * 0.12 * step(0.5, fract(vUv.y * 180.0));
        c.rgb *= 1.0 - uDim;
        if (uBorder > 0.0) {
          vec2 b = vec2(uBorder / uAspect, uBorder);
          float edge = step(vUv.x, b.x) + step(1.0 - b.x, vUv.x) + step(vUv.y, b.y) + step(1.0 - b.y, vUv.y);
          c = mix(c, vec4(uBorderColor, 1.0), clamp(edge, 0.0, 1.0));
        }
        if (uFeather > 0.0) { vec2 d = min(vUv, 1.0 - vUv); c.a *= smoothstep(0.0, uFeather, min(d.x * uAspect, d.y)); }
        if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) c.a *= (uBorder > 0.0 ? 1.0 : 0.0);
        gl_FragColor = vec4(c.rgb, c.a * uOpacity);
        if (gl_FragColor.a < 0.003) discard;
        ${FOG_FRAG}
      }`,
  });
  return m;
}

// Color liso con niebla (suelos, barras, discos).
export function flatMaterial(fog, c = '#ffffff', opacity = 1, extra = {}) {
  return new THREE.ShaderMaterial({
    transparent: true, side: THREE.DoubleSide, depthWrite: extra.depthWrite ?? true,
    uniforms: { ...fog, uColor: { value: color(c) }, uOpacity: { value: opacity } },
    vertexShader: `${FOG_PARS_VERT} void main(){ vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${FOG_PARS_FRAG} uniform vec3 uColor; uniform float uOpacity; void main(){ gl_FragColor = vec4(uColor, uOpacity); ${FOG_FRAG} }`,
  });
}

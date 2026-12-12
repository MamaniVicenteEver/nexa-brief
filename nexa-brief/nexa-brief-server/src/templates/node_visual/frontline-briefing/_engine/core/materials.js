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
      // Máscara de revelado (reveal = brush | ink | burn): uReveal es el avance 0..1; < 0 la desactiva.
      uReveal: { value: -1 }, uRevealKind: { value: 0 }, uRevealSeed: { value: 0 }, uRevealSoft: { value: 0.12 },
      uRevealDir: { value: new THREE.Vector2(1, 0) }, uRevealEdge: { value: color('#1a0605') },
    },
    vertexShader: `${FOG_PARS_VERT} varying vec2 vUv; void main(){ vUv = uv; vec4 mvPosition = modelViewMatrix * vec4(position,1.0); gl_Position = projectionMatrix * mvPosition; ${FOG_VERT} }`,
    fragmentShader: `${NOISE} ${FOG_PARS_FRAG}
      uniform sampler2D uMap; uniform float uHasMap, uOpacity, uBright, uContrast, uGray, uBorder, uFlicker, uInk, uTintAmt, uAspect, uTime, uFeather, uScan, uDim;
      uniform vec3 uColor, uBorderColor, uTint; uniform vec4 uUV; varying vec2 vUv;
      uniform float uReveal, uRevealKind, uRevealSeed, uRevealSoft; uniform vec2 uRevealDir; uniform vec3 uRevealEdge;
      // Campo de revelado: el punto aparece cuando el avance supera su valor (0..1).
      float revealField(vec2 q){
        vec2 sp = vec2(q.x * uAspect, q.y) + uRevealSeed * 7.31;
        if (uRevealKind < 1.5) {
          // brush: trazos de pincel en la dirección uRevealDir, con cerdas y bordes deshilachados
          vec2 dir = normalize(uRevealDir); vec2 nrm = vec2(-dir.y, dir.x);
          float along = dot(q - 0.5, dir) + 0.5, across = dot(q - 0.5, nrm);
          float band = floor((across + 0.5) * 4.0);
          float lag = fract(sin(band * 12.9898 + uRevealSeed) * 43758.5453) * 0.35;
          float bristle = vnoise2(vec2(across * 90.0, band)) * 0.10 + fbm2(sp * 6.0) * 0.12;
          return clamp(along * 0.62 + lag + bristle, 0.0, 1.0);
        }
        if (uRevealKind < 2.5) {
          // ink: mancha que crece desde el centro con bordes de tinta
          float r = length((q - 0.5) * vec2(uAspect, 1.0)) / max(0.5 * length(vec2(uAspect, 1.0)), 1e-3);
          return clamp(r * 0.78 + (fbm2(sp * 3.2) - 0.5) * 0.45 + (vnoise2(sp * 26.0) - 0.5) * 0.08, 0.0, 1.0);
        }
        // burn: quemado irregular por toda la superficie
        return clamp(fbm2(sp * 2.4) * 0.8 + vnoise2(sp * 18.0) * 0.2, 0.0, 1.0);
      }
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
        if (uReveal >= 0.0) {
          float f = revealField(vUv), p = uReveal * (1.0 + uRevealSoft);
          float m = smoothstep(f, f + uRevealSoft, p);
          if (uRevealKind > 2.5) { float edge = smoothstep(f - 0.06, f, p) * (1.0 - m); c.rgb = mix(c.rgb, uRevealEdge, clamp(edge * 1.6, 0.0, 1.0)); m = max(m, edge * 0.9); }
          c.a *= m;
        }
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

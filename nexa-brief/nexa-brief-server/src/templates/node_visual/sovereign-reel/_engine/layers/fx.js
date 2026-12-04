// Sovereign · capas procedurales: flag, sunburst, rays, smoke, particles, flash, star, squadron.
import { GLSL_NOISE } from '../core/gl.js';
import { mul, spriteMatrix, apply, chain, translate, rotate, scale } from '../core/mat.js';
import { rand, clamp, ease, noise1 } from '../core/math.js';
import { flagCanvas, starCanvas, planeCanvas, canvas2d } from '../core/assets.js';
import { FS_IMAGE, imageUniforms } from './basic.js';

// ---------------------------------------------------------------- bandera (malla con ondas)
const VS_FLAG = `#version 300 es
in vec2 a_uv; uniform mat3 u_m; uniform float u_t,u_amp,u_freq,u_speed,u_skew,u_droop,u_seed,u_curl;
out vec2 v_uv; out float v_shade;
void main(){
  float u=a_uv.x, v=a_uv.y, k=pow(u,.8);
  float ph=6.2831*(u*u_freq-u_t*u_speed)+v*u_skew+u_seed;
  float q=ph*2.13+1.7+u_t*1.9, r=ph*.53-u_t*.7+v*2.;
  float w=sin(ph)+.33*sin(q)+.22*sin(r);
  float dw=cos(ph)+.33*2.13*cos(q)+.22*.53*cos(r);
  float dz=w*u_amp*k;
  vec2 pos=vec2(u-u_amp*k*u_curl*(1.-cos(ph))*.5, v+dz*.42+u_droop*u*u*(.55+.45*v));
  vec3 p=u_m*vec3(pos,1.);
  gl_Position=vec4(p.xy,0.,p.z); v_uv=a_uv; v_shade=dw*u_amp*k*1.7;
}`;
const FS_FLAG = `#version 300 es
precision highp float;
uniform sampler2D u_tex; uniform float u_opacity,u_light,u_gloss; in vec2 v_uv; in float v_shade; out vec4 o;
void main(){
  vec4 c=texture(u_tex,v_uv);
  float s=clamp(v_shade,-1.5,1.5);
  vec3 rgb=c.rgb*(1.+s*u_light*.55)+vec3(pow(max(0.,s),3.)*u_gloss);
  rgb*=1.-smoothstep(.0,-1.4,s)*.35;
  o=vec4(clamp(rgb,0.,1.),1.)*c.a*u_opacity;
}`;
export const flag = {
  prepare(R, L) {
    const spec = { ...L.cloth, field: R.color(L.cloth?.field || '@red'), stripes: L.cloth?.stripes?.map(c => R.color(c)), emblems: (L.cloth?.emblems || []).map(e => ({ ...e, color: R.color(e.color || '@gold') })) };
    const c = flagCanvas(spec, R);
    return { tex: R.gl.texture(c), ratio: c.width / c.height };
  },
  draw(R, L, st, f) {
    const g = R.gl, w = L.w ?? 6, h = L.h ?? w / st.ratio, pole = L.pole || {};
    const px = L.x ?? 0, py = L.y ?? 0, rot = L.rot || 0, wind = L.wind || {};
    const base = chain(f.M, translate(px, py), rotate(rot * Math.PI / 180));
    if (pole.length !== 0) {
      const pl = pole.length ?? h * 2.4, pw = pole.width ?? 0.08;
      g.use(g.program('image', FS_IMAGE), { u_m: mul(base, spriteMatrix(-pw / 2, pl / 2 - (pole.above ?? 0.15), pw, pl, 0)), ...imageUniforms(R, { tint: pole.color || '#1a1410' }, f, g.white) }); g.draw();
    }
    const prog = g.program('flag', FS_FLAG, VS_FLAG);
    const m = mul(base, chain(scale(L.flipX ? -w : w, h)));
    g.use(prog, {
      u_m: m, u_tex: st.tex, u_opacity: f.opacity, u_t: f.t + (L.phase || 0), u_amp: wind.amp ?? 0.18, u_freq: wind.freq ?? 1.3,
      u_speed: wind.speed ?? 0.9, u_skew: wind.skew ?? 0.8, u_droop: wind.droop ?? 0.04, u_seed: L.seed ?? 0, u_curl: wind.curl ?? 0.6,
      u_light: L.light ?? 1, u_gloss: L.gloss ?? 0.12,
    });
    g.draw(g.grid(56, 28));
  },
};

// ---------------------------------------------------------------- rayos de sol de cartel
const FS_SUNBURST = `#version 300 es
precision highp float;
uniform vec4 u_a,u_b,u_core; uniform float u_count,u_rot,u_duty,u_soft,u_glow,u_opacity,u_size,u_grain; uniform vec2 u_aspect;
in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
void main(){
  vec2 p=(v_uv-.5)*u_aspect*u_size;
  float r=length(p), a=atan(p.y,p.x)/6.2831853+u_rot;
  float s=fract(a*u_count);
  float ray=smoothstep(u_duty-u_soft,u_duty+u_soft,s)*smoothstep(1.,1.-u_soft,s);
  vec3 c=mix(u_a.rgb,u_b.rgb,ray);
  c=mix(c,u_core.rgb,exp(-r*u_glow)*u_core.a);
  c*=1.-u_grain*(fbm(v_uv*vec2(90.,50.))-.5);
  o=vec4(c,1.)*u_opacity;
}`;
export const sunburst = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl, size = L.size ?? 40;
    g.use(g.program('sunburst', FS_SUNBURST), {
      u_m: mul(f.M, spriteMatrix(L.x ?? 0, L.y ?? 0, size, size, 0)), u_aspect: [1, 1], u_size: size,
      u_a: R.rgba(L.colorA || '@paper'), u_b: R.rgba(L.colorB || '@paperDark'), u_core: R.rgba(L.core || '#fff8e8', L.coreAlpha ?? 0.8),
      u_count: L.count ?? 36, u_rot: (L.rotation ?? 0) + f.t * (L.spin ?? 0.004), u_duty: L.duty ?? 0.5, u_soft: L.soft ?? 0.06,
      u_glow: L.glow ?? 0.35, u_opacity: f.opacity, u_grain: L.grain ?? 0.25,
    }); g.draw();
  },
};

// ---------------------------------------------------------------- haces de luz (submarino, ventana)
const FS_RAYS = `#version 300 es
precision highp float;
uniform vec4 u_color; uniform float u_opacity,u_t,u_count,u_speed,u_spread,u_len,u_angle,u_sharp; in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
void main(){
  vec2 p=v_uv*2.-1.; p.y=(p.y+1.)*.5;
  float a=atan(p.x,p.y)-u_angle;
  float m=smoothstep(u_spread,u_spread*.6,abs(a));
  float s=fbm(vec2(a*u_count,u_t*u_speed));
  float ray=pow(smoothstep(.35,.85,s),u_sharp);
  float fall=smoothstep(u_len,0.,length(p));
  float a2=ray*m*fall*u_color.a*u_opacity;
  o=vec4(u_color.rgb*a2,0.);
}`;
export const rays = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl, w = L.w ?? 24, h = L.h ?? 14;
    g.blend('add');
    g.use(g.program('rays', FS_RAYS), {
      u_m: mul(f.M, spriteMatrix(L.x ?? 0, L.y ?? -4.5, w, h, L.rot || 0, 0.5, 0)), u_color: R.rgba(L.color || '#bfe3ff', L.intensity ?? 0.45),
      u_opacity: f.opacity, u_t: f.t, u_count: L.count ?? 9, u_speed: L.speed ?? 0.25, u_spread: L.spread ?? 0.9, u_len: L.length ?? 1.1,
      u_angle: L.angle ?? 0, u_sharp: L.sharp ?? 1.5,
    }); g.draw(); g.blend();
  },
};

// ---------------------------------------------------------------- humo (chimeneas, disparos, polvo)
const FS_SMOKE = `#version 300 es
precision highp float;
uniform vec4 u_color; uniform float u_opacity,u_t,u_rise,u_width,u_height,u_density,u_drift,u_scale,u_n; uniform vec2 u_src[12]; uniform vec2 u_size;
in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
void main(){
  vec2 p=(v_uv-.5)*u_size;
  float d=0.;
  for(int i=0;i<12;i++){
    if(float(i)>=u_n) break;
    vec2 q=p-u_src[i];
    float up=-q.y;
    if(up<-.2) continue;
    float hh=clamp(up/u_height,0.,1.);
    q.x-=u_drift*up*up*.15;
    float wid=u_width*(.35+hh*1.6);
    float shape=smoothstep(wid,wid*.2,abs(q.x))*smoothstep(1.,.55,hh)*smoothstep(-.2,.15,up);
    float n=fbm(vec2(q.x,q.y+u_t*u_rise)*u_scale+float(i)*7.3);
    d+=shape*smoothstep(.35,.8,n);
  }
  d=clamp(d*u_density,0.,1.);
  o=vec4(u_color.rgb,1.)*d*u_color.a*u_opacity;
}`;
export const smoke = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl, w = L.w ?? 16, h = L.h ?? 9, cx = L.x ?? 0, cy = L.y ?? 0;
    const src = new Float32Array(24); (L.sources || []).slice(0, 12).forEach((s, i) => { src[i * 2] = s[0] - cx; src[i * 2 + 1] = s[1] - cy; });
    g.use(g.program('smoke', FS_SMOKE), {
      u_m: mul(f.M, spriteMatrix(cx, cy, w, h, 0)), u_size: [w, h], u_color: R.rgba(L.color || '#3b332c', L.alpha ?? 0.8), u_opacity: f.opacity,
      u_t: f.t, u_rise: L.rise ?? 0.6, u_width: L.width ?? 0.35, u_height: L.height ?? 3, u_density: L.density ?? 1.2, u_drift: L.drift ?? 0.3,
      u_scale: L.scale ?? 1.4, u_n: Math.min(12, (L.sources || []).length), u_src: { v2: src },
    }); g.draw();
  },
};

// ---------------------------------------------------------------- partículas deterministas
const VS_PTS = `#version 300 es
in vec2 a_uv; in vec3 a_p; out float v_a; out float v_mix;
void main(){ gl_Position=vec4(a_uv,0.,1.); gl_PointSize=a_p.x; v_a=a_p.y; v_mix=a_p.z; }`;
const FS_PTS = `#version 300 es
precision highp float;
uniform vec4 u_a,u_b; uniform float u_ring; in float v_a; in float v_mix; out vec4 o;
void main(){ vec2 d=gl_PointCoord*2.-1.; float r=length(d);
  float a=u_ring>.5? smoothstep(1.,.8,r)*(.35+.65*smoothstep(.55,.9,r)) : smoothstep(1.,.25,r);
  vec4 c=mix(u_a,u_b,v_mix); o=vec4(c.rgb,1.)*a*c.a*v_a; }`;
// Fuegos artificiales: cada estallido sube desde abajo (rise) y abre una esfera de chispas con gravedad.
// bursts: [{at, x, y, color, color2, count, speed, life, rise, size}]
function drawFireworks(R, L, f) {
  const g = R.gl, prog = g.program('points', FS_PTS, VS_PTS), T = f.t, grav = L.gravity ?? 1.6, drag = L.drag ?? 2.4;
  if (L.blend !== 'normal') g.blend('add');
  for (const [bi, b] of (L.bursts || []).entries()) {
    const at = b.at ?? 0, rise = b.rise ?? L.rise ?? 0.7, life = b.life ?? L.life ?? 2.2, n = Math.min(b.count ?? L.count ?? 140, 600);
    const tt = T - at; if (tt < -rise || tt > life) continue;
    const ox = b.x ?? 0, oy = b.y ?? -2, seed = (L.seed ?? 1) * 97 + bi * 13, data = new Float32Array((n * (L.trail ?? 3) + 12) * 5); let k = 0;
    const push = (x, y, sz, a, m) => { const [nx, ny] = apply(f.M, x, y); data[k * 5] = nx; data[k * 5 + 1] = ny; data[k * 5 + 2] = Math.max(1, sz * f.ppu); data[k * 5 + 3] = a * f.opacity; data[k * 5 + 4] = m; k++; };
    if (tt < 0) { // cohete subiendo con estela
      const p = 1 + tt / rise, sy = oy + (1 - ease('outQuad', p)) * ((b.from ?? 4.8) - oy);
      for (let j = 0; j < 8; j++) push(ox + Math.sin(j * 1.3 + T * 9) * 0.01, sy + j * 0.05, (b.size ?? L.size ?? 0.06) * (1 - j / 9), 1 - j / 8, 1);
    } else {
      const sp = (b.speed ?? L.speed ?? 3.2), sz = b.size ?? L.size ?? 0.06, trail = L.trail ?? 3;
      if (tt < 0.18) push(ox, oy, sz * 14 * (1 - tt / 0.18), 1 - tt / 0.18, 1); // destello del estallido
      for (let i = 0; i < n; i++) {
        const a = rand(seed, i, 1) * Math.PI * 2, r = 0.2 + 0.8 * Math.sqrt(rand(seed, i, 2)), s = sp * r;
        const tw = 0.65 + 0.35 * Math.sin(T * 23 + i * 7.1);
        for (let j = 0; j < trail; j++) { // estela: la misma chispa unos instantes antes
          const tj = Math.max(0, tt - j * 0.06), fade = 1 - tj / life, decel = (1 - Math.exp(-drag * tj)) / drag;
          const x = ox + Math.cos(a) * s * decel, y = oy + Math.sin(a) * s * decel + 0.5 * grav * tj * tj;
          push(x, y, sz * (0.6 + 0.6 * fade) * (1 - j * 0.22), Math.pow(fade, 1.3) * tw * (1 - j * 0.32), rand(seed, i, 3));
        }
      }
    }
    g.use(prog, { u_a: R.rgba(b.color || L.color || '#ffffff', L.alpha ?? 1), u_b: R.rgba(b.color2 || b.color || L.color2 || '#ffe2a0', L.alpha ?? 1), u_ring: 0 });
    g.drawPoints(data.subarray(0, k * 5), k);
  }
  g.blend();
}

export const particles = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    if (L.preset === 'fireworks') return drawFireworks(R, L, f);
    const g = R.gl, n = Math.min(L.count ?? 120, 2000), seed = L.seed ?? 1, kind = L.preset || 'dust';
    const [rx, ry, rw, rh] = L.region || [-8, -4.5, 16, 9];
    const ppu = f.ppu, data = new Float32Array(n * 5), T = f.t;
    let k = 0;
    for (let i = 0; i < n; i++) {
      const a = rand(seed, i, 1), b = rand(seed, i, 2), c = rand(seed, i, 3), d = rand(seed, i, 4);
      let x, y, size = (L.size ?? 0.05) * (0.4 + c), alpha = 1, mix = d;
      if (kind === 'embers' || kind === 'bubbles' || kind === 'sparks') {
        const speed = (L.speed ?? 0.8) * (0.5 + b), life = rh / speed, ph = ((T / life) + a) % 1;
        y = ry + rh - ph * rh; x = rx + c * rw + Math.sin(T * (1 + d * 2) + i) * (L.wobble ?? 0.15) + (L.drift ?? 0) * ph * rh;
        alpha = Math.sin(ph * Math.PI) * (kind === 'bubbles' ? 0.9 : 0.6 + 0.4 * Math.sin(T * 17 + i * 3));
      } else if (kind === 'debris') {
        const t0 = L.at ?? 0, tt = T - t0; if (tt < 0 || tt > (L.life ?? 1.6)) continue;
        const ang = (L.angle ?? -90) * Math.PI / 180 + (a - 0.5) * (L.cone ?? 3.2), sp = (L.speed ?? 4) * (0.3 + b);
        x = (L.origin?.[0] ?? 0) + Math.cos(ang) * sp * tt; y = (L.origin?.[1] ?? 0) + Math.sin(ang) * sp * tt + 0.5 * (L.gravity ?? 6) * tt * tt;
        alpha = 1 - tt / (L.life ?? 1.6);
      } else { // dust: motas que flotan
        x = rx + ((a * rw + T * (L.drift ?? 0.06) * (b - 0.3)) % rw + rw) % rw; y = ry + ((b * rh + T * (L.fall ?? 0.04) * (c + 0.2)) % rh + rh) % rh;
        alpha = 0.35 + 0.65 * Math.abs(Math.sin(T * (0.7 + d) + i));
      }
      const [nx, ny] = apply(f.M, x, y);
      data[k * 5] = nx; data[k * 5 + 1] = ny; data[k * 5 + 2] = Math.max(1, size * ppu); data[k * 5 + 3] = alpha * f.opacity; data[k * 5 + 4] = mix; k++;
    }
    if (L.blend === 'add') g.blend('add');
    g.use(g.program('points', FS_PTS, VS_PTS), { u_a: R.rgba(L.color || '#fff4dc', L.alpha ?? 0.7), u_b: R.rgba(L.color2 || L.color || '#ffd08a', L.alpha ?? 0.7), u_ring: kind === 'bubbles' ? 1 : 0 });
    g.drawPoints(data.subarray(0, k * 5), k); g.blend();
  },
};

// ---------------------------------------------------------------- fogonazo de disparo
function flashCanvas() {
  const S = 512, c = canvas2d(S, S), g = c.getContext('2d'), cx = S / 2;
  const grad = g.createRadialGradient(cx, cx, 0, cx, cx, cx); grad.addColorStop(0, 'rgba(255,255,240,1)'); grad.addColorStop(0.18, 'rgba(255,226,140,.95)'); grad.addColorStop(0.45, 'rgba(255,140,40,.45)'); grad.addColorStop(1, 'rgba(255,90,0,0)');
  g.fillStyle = grad; g.fillRect(0, 0, S, S);
  g.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 14; i++) {
    const a = rand(11, i) * Math.PI * 2, len = cx * (0.55 + rand(12, i) * 0.45), wd = 0.06 + rand(13, i) * 0.08;
    g.beginPath(); g.moveTo(cx, cx); g.lineTo(cx + Math.cos(a - wd) * len * 0.4, cx + Math.sin(a - wd) * len * 0.4); g.lineTo(cx + Math.cos(a) * len, cx + Math.sin(a) * len); g.lineTo(cx + Math.cos(a + wd) * len * 0.4, cx + Math.sin(a + wd) * len * 0.4); g.closePath();
    g.fillStyle = 'rgba(255,200,110,.55)'; g.fill();
  }
  return c;
}
export const flash = {
  prepare(R) { return { tex: R.cached('flash', () => R.gl.texture(flashCanvas())) }; },
  draw(R, L, st, f) {
    const g = R.gl, dur = L.dur ?? 0.35;
    for (const at of [].concat(L.at ?? 0)) {
      const tt = f.t - at; if (tt < 0 || tt > dur * 3) continue;
      const p = tt / dur, s = (L.size ?? 2) * (0.6 + 0.6 * ease('outExpo', p)), o = clamp(1 - p) * f.opacity;
      if (o > 0) {
        g.blend('add');
        g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, spriteMatrix(L.x ?? 0, L.y ?? 0, s * (L.stretch ?? 1.4), s, (L.rot || 0) + rand(5, at * 100) * 40)), ...imageUniforms(R, { tint: L.color || '#ffffff' }, { ...f, opacity: o }, st.tex) });
        g.draw(); g.blend();
      }
    }
  },
};

// ---------------------------------------------------------------- estrella biselada
export const star = {
  prepare(R, L) { return { tex: R.gl.texture(starCanvas({ ...L, light: R.color(L.light || '@red'), dark: R.color(L.dark || '@redDark'), stroke: L.stroke ? R.color(L.stroke) : null })) }; },
  draw(R, L, st, f) {
    const g = R.gl, s = L.size ?? 6;
    g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, spriteMatrix(L.x ?? 0, L.y ?? 0, s, s, L.rot || 0)), ...imageUniforms(R, L, f, st.tex) }); g.draw();
  },
};

// ---------------------------------------------------------------- escuadrilla de aviones
export function formation(spec) {
  if (Array.isArray(spec.planes)) return spec.planes;
  const out = [], n = spec.count ?? 7, sp = spec.spacing ?? 0.6;
  if (spec.shape === 'rows') {
    const cols = spec.cols ?? 4;
    for (let i = 0; i < n; i++) out.push([(i % cols) * sp + (Math.floor(i / cols) % 2) * sp * 0.5, Math.floor(i / cols) * sp * 0.6, 1 - Math.floor(i / cols) * 0.08]);
  } else for (let i = 0; i < n; i++) { const side = i === 0 ? 0 : (i % 2 ? 1 : -1), rank = Math.ceil(i / 2); out.push([rank * sp, side * rank * sp * 0.55, 1]); }
  return out;
}
export const squadron = {
  prepare(R, L) {
    const tex = L.asset ? R.tex(L.asset) : R.cached('plane:' + (L.color || ''), () => R.gl.texture(planeCanvas({ color: R.color(L.color || '#1a1512') })));
    const img = L.asset ? R.images[L.asset] : { width: 512, height: 256 };
    return { tex, ar: img.width / img.height, groups: (L.groups || [L]).map(gp => ({ ...gp, planes: formation(gp) })) };
  },
  draw(R, L, st, f) {
    const g = R.gl, prog = g.program('image', FS_IMAGE), dur = L.dur ?? 6;
    for (const gp of st.groups) {
      const p = clamp((f.t - (gp.delay ?? 0)) / (gp.dur ?? dur));
      const from = gp.from || [6, -3], to = gp.to || [-6, -3.5];
      const gx = from[0] + (to[0] - from[0]) * p, gy = from[1] + (to[1] - from[1]) * p, sz = gp.size ?? L.size ?? 0.5;
      const behind = to[0] < from[0] ? 1 : -1; // los que siguen al guía quedan detrás del sentido de vuelo
      for (const [i, pl] of gp.planes.entries()) {
        const bob = noise1(f.t * 0.8 + i * 3.1, 21) * (L.bob ?? 0.05);
        const w = sz * (pl[2] ?? 1), x = gx + pl[0] * behind, y = gy + pl[1] + bob;
        g.use(prog, { u_m: mul(f.M, spriteMatrix(x, y, w, w / st.ar, (gp.rot ?? 0) + bob * 20, 0.5, 0.5, gp.flipX)), ...imageUniforms(R, { tint: L.tint || '#ffffff', bias: L.bias ?? 0 }, f, st.tex) });
        g.draw();
      }
    }
  },
};

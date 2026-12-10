// Sovereign · capas del frente: extrude (titular de bloque en 3D), flames (llamas de cartel), bombs (bombas en caída),
// water (agua nocturna con reflejos), lens (lente de prismáticos con una vista viva dentro) y crumble (imagen que se
// desmorona en trozos). Cada cuadro depende solo del tiempo del plano: sin reloj, sin Math.random.
import { GLSL_NOISE } from '../core/gl.js';
import { mul, spriteMatrix, squareToQuad } from '../core/mat.js';
import { rand, clamp, rgba, lerp } from '../core/math.js';
import { canvas2d, css } from '../core/assets.js';
import { ensureFont } from '../core/fonts.js';
import { FS_IMAGE, imageUniforms, placeRect, sourceTexture } from './basic.js';

const mixc = (a, b, t) => { const x = rgba(a), y = rgba(b); return css([lerp(x[0], y[0], t), lerp(x[1], y[1], t), lerp(x[2], y[2], t), lerp(x[3], y[3], t)]); };
const darker = (c, k) => { const x = rgba(c); return css([x[0] * k, x[1] * k, x[2] * k, x[3]]); };

// ---------------------------------------------------------------- titular extruido (letras de bloque en 3D)
// La cara se pinta encima de N copias desplazadas en la dirección de la extrusión (de atrás hacia delante, cada vez
// más claras). Desgaste de cartel con motas deterministas. Admite cirílico (SovereignDisplay) y CJK (SovereignCJK).
function extrudeCanvas(s) {
  const size = s.px || 240, font = `${s.weight || 900} ${size}px ${s.font || 'SovereignDisplay'}`;
  const m = canvas2d(4, 4).getContext('2d'); m.font = font;
  const lines = String(s.text || '').split('\n'), ls = (s.letterSpacing || 0) * size, lh = size * (s.lineHeight || 1.12);
  const lineW = l => [...l].reduce((w, ch) => w + m.measureText(ch).width, 0) + ls * Math.max(0, [...l].length - 1);
  const widths = lines.map(lineW), maxW = Math.max(...widths);
  const dl = Math.hypot(...(s.dir || [0.5, 0.85])), dx = (s.dir || [0.5, 0.85])[0] / dl, dy = (s.dir || [0.5, 0.85])[1] / dl;
  const depth = (s.depth ?? 0.16) * size, steps = Math.max(2, Math.round(depth / 1.2));
  const pad = size * 0.18 + (s.outline || 0) * size;
  const W = maxW + pad * 2 + Math.abs(dx) * depth, H = lh * lines.length + pad * 2 + Math.abs(dy) * depth;
  const c = canvas2d(W, H), g = c.getContext('2d'); g.font = font; g.textBaseline = 'middle'; g.lineJoin = 'round';
  const ox = dx < 0 ? -dx * depth : 0, oy = dy < 0 ? -dy * depth : 0;
  const glyphs = (fn) => lines.forEach((l, i) => {
    let x = pad + ox + (s.align === 'left' ? 0 : s.align === 'right' ? maxW - widths[i] : (maxW - widths[i]) / 2);
    const y = pad + oy + lh * (i + 0.5);
    for (const ch of l) { fn(ch, x, y); x += m.measureText(ch).width + ls; }
  });
  const side = s.side, sideDark = s.sideDark || darker(side, 0.45);
  for (let k = steps; k >= 1; k--) {
    const t = k / steps, col = mixc(side, sideDark, t);
    g.fillStyle = col; g.strokeStyle = col; g.lineWidth = size * 0.012;
    glyphs((ch, x, y) => { g.fillText(ch, x + dx * depth * t, y + dy * depth * t); g.strokeText(ch, x + dx * depth * t, y + dy * depth * t); });
  }
  if (s.outline) { g.lineWidth = s.outline * size; g.strokeStyle = s.outlineColor; glyphs((ch, x, y) => g.strokeText(ch, x, y)); }
  const gr = g.createLinearGradient(0, pad, 0, H - pad); gr.addColorStop(0, s.faceTop); gr.addColorStop(1, s.face);
  g.fillStyle = gr; glyphs((ch, x, y) => g.fillText(ch, x, y));
  const wear = s.wear ?? 0.35, seed = s.seed ?? 3;
  if (wear > 0) { // desgaste: huecos de papel y manchas de tinta, siempre iguales para el mismo JSON
    const n = Math.round((W * H / 700) * wear);
    g.globalCompositeOperation = 'destination-out';
    for (let i = 0; i < n; i++) { g.globalAlpha = 0.2 + 0.6 * rand(seed, i, 4); g.beginPath(); g.arc(rand(seed, i, 1) * W, rand(seed, i, 2) * H, (0.4 + rand(seed, i, 3) * 2.4) * size / 160, 0, Math.PI * 2); g.fill(); }
    g.globalCompositeOperation = 'source-atop'; g.fillStyle = '#000';
    for (let i = 0; i < n; i++) { g.globalAlpha = 0.06 + 0.12 * rand(seed + 1, i, 4); g.beginPath(); g.arc(rand(seed + 1, i, 1) * W, rand(seed + 1, i, 2) * H, (0.6 + rand(seed + 1, i, 3) * 3) * size / 160, 0, Math.PI * 2); g.fill(); }
    g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
  }
  return c;
}
export const extrude = {
  async prepare(R, L) {
    if (L.font) await ensureFont(R.engineBase, L.font);
    const face = R.color(L.color || '@paper');
    const c = extrudeCanvas({ ...L, face, faceTop: R.color(L.colorTop || face), side: R.color(L.side || '@redDark'), sideDark: L.sideDark ? R.color(L.sideDark) : null, outlineColor: R.color(L.outlineColor || '#000000') });
    return { tex: R.gl.texture(c), w: c.width, h: c.height };
  },
  draw(R, L, st, f) {
    const g = R.gl, h = L.h ?? 1.6, w = h * st.w / st.h, x = L.x ?? 0, y = L.y ?? 0;
    let corners = L.corners;
    if (!corners) { // perspectiva simple: taper estrecha el borde de arriba, skew lo desplaza; rot gira el bloque
      const taper = L.taper ?? 1, skew = L.skew ?? 0, a = (L.rot || 0) * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
      corners = [[-w / 2 * taper + skew, -h / 2], [w / 2 * taper + skew, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]].map(([px, py]) => [x + px * ca - py * sa, y + px * sa + py * ca]);
    }
    g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, squareToQuad(corners)), ...imageUniforms(R, { ...L, tint: L.tint || '#ffffff' }, f, st.tex) }); g.draw();
  },
};

// ---------------------------------------------------------------- llamas de cartel (tres tintas planas)
const FS_FLAMES = `#version 300 es
precision highp float;
uniform vec4 u_c1,u_c2,u_c3; uniform float u_opacity,u_t,u_speed,u_scale,u_soft,u_n,u_lick; uniform vec2 u_pos[8],u_dim[8]; uniform vec2 u_size;
in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
void main(){
  vec2 p=(v_uv-.5)*u_size;
  float d=0.;
  for(int i=0;i<8;i++){
    if(float(i)>=u_n) break;
    vec2 q=p-u_pos[i]; float wd=u_dim[i].x, ht=u_dim[i].y;
    float up=-q.y/ht;
    if(up<-.15||up>1.5) continue;
    float x=q.x/wd, fi=float(i)*7.31, tt=u_t*u_speed;
    // dos ruidos que suben: n1 dobla la llama entera, n2 corta lenguas y suelta trozos arriba
    float n1=fbm(vec2(x*2.6+fi,up*2.0-tt*1.2)*u_scale);
    float n2=fbm(vec2(x*6.5+fi*1.7,up*4.2-tt*2.3)*u_scale);
    float warp=(n1-.5)*u_lick*1.3*up+sin(up*5.-tt*3.+fi)*.05*up;
    float env=.5*(1.-pow(clamp(up,0.,1.2),.75));
    float field=(env-abs(x+warp))/max(env,.03);
    field+=(n2-.5)*1.1*(.4+up);
    field-=abs(n2*2.-1.)*smoothstep(.15,.9,up)*.8;
    field*=smoothstep(-.15,.04,up);
    d=max(d,clamp(field,0.,1.)*(1.08-up*.3));
  }
  float a1=smoothstep(.1-u_soft,.1+u_soft,d), a2=smoothstep(.4-u_soft,.4+u_soft,d), a3=smoothstep(.68-u_soft,.68+u_soft,d);
  vec3 c=mix(u_c1.rgb,u_c2.rgb,a2); c=mix(c,u_c3.rgb,a3);
  float a=a1*u_opacity*u_c1.a;
  o=vec4(c*a,a);
}`;
export const flames = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl, w = L.w ?? 16, h = L.h ?? 9, cx = L.x ?? 0, cy = L.y ?? 0, src = (L.sources || []).slice(0, 8);
    const pos = new Float32Array(16), dim = new Float32Array(16);
    src.forEach((s, i) => { pos[i * 2] = s[0] - cx; pos[i * 2 + 1] = s[1] - cy; dim[i * 2] = s[2] ?? 1.5; dim[i * 2 + 1] = s[3] ?? 2.5; });
    g.use(g.program('flames', FS_FLAMES), {
      u_m: mul(f.M, spriteMatrix(cx, cy, w, h, 0)), u_size: [w, h], u_c1: R.rgba(L.outer || '#c4461c', L.alpha ?? 1), u_c2: R.rgba(L.mid || '#e8a531'), u_c3: R.rgba(L.core || '#f6dc7a'),
      u_opacity: f.opacity, u_t: f.t, u_speed: L.speed ?? 1.4, u_scale: L.scale ?? 1, u_soft: L.soft ?? 0.025, u_lick: L.lick ?? 0.5,
      u_n: src.length, u_pos: { v2: pos }, u_dim: { v2: dim },
    }); g.draw();
  },
};

// ---------------------------------------------------------------- bombas que caen desde un avión en vuelo
function bombCanvas() {
  const W = 256, H = 96, c = canvas2d(W, H), g = c.getContext('2d');
  const body = g.createLinearGradient(0, H * 0.24, 0, H * 0.76); body.addColorStop(0, '#77705f'); body.addColorStop(0.45, '#34302a'); body.addColorStop(1, '#151311');
  g.fillStyle = body; g.beginPath(); g.ellipse(W * 0.57, H * 0.5, W * 0.36, H * 0.25, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = '#1d1b18';
  g.beginPath(); g.moveTo(W * 0.25, H * 0.5); g.lineTo(W * 0.04, H * 0.1); g.lineTo(W * 0.13, H * 0.1); g.lineTo(W * 0.31, H * 0.42); g.closePath(); g.fill();
  g.beginPath(); g.moveTo(W * 0.25, H * 0.5); g.lineTo(W * 0.04, H * 0.9); g.lineTo(W * 0.13, H * 0.9); g.lineTo(W * 0.31, H * 0.58); g.closePath(); g.fill();
  g.fillRect(W * 0.04, H * 0.45, W * 0.25, H * 0.1);
  g.fillStyle = 'rgba(255,238,205,.28)'; g.fillRect(W * 0.64, H * 0.3, W * 0.03, H * 0.4);
  return c;
}
export const bombs = {
  prepare(R, L) {
    const tex = L.asset ? R.tex(L.asset) : R.cached('bomb', () => R.gl.texture(bombCanvas()));
    const img = L.asset ? R.images[L.asset] : { width: 256, height: 96 };
    return { tex, ar: img.width / img.height };
  },
  draw(R, L, st, f) {
    const g = R.gl, prog = g.program('image', FS_IMAGE), grav = L.gravity ?? 5, life = L.life ?? 3;
    for (const [ei, e] of (L.emitters || [L]).entries()) {
      const from = e.from || [0, -2], to = e.to || from, dur = e.dur ?? L.dur ?? 6, delay = e.delay ?? 0, off = e.offset || [0, 0];
      const at = e.at ?? L.at ?? 0, n = e.count ?? L.count ?? 6, gap = e.interval ?? L.interval ?? 0.14;
      const vx = (to[0] - from[0]) / dur * (L.inherit ?? 0.6), vy0 = L.drop ?? 0.4, sz = (e.size ?? L.size ?? 0.45);
      for (let i = 0; i < n; i++) {
        const tr = at + i * gap, tt = f.t - tr; if (tt < 0 || tt > life) continue;
        const pe = clamp((tr - delay) / dur), x0 = from[0] + (to[0] - from[0]) * pe + off[0], y0 = from[1] + (to[1] - from[1]) * pe + off[1];
        const x = x0 + vx * tt + (rand(ei + 7, i, 1) - 0.5) * (L.spread ?? 0.1) * tt, y = y0 + vy0 * tt + 0.5 * grav * tt * tt;
        const ang = Math.atan2(vy0 + grav * tt, vx) * 180 / Math.PI;
        g.use(prog, { u_m: mul(f.M, spriteMatrix(x, y, sz, sz / st.ar, ang)), ...imageUniforms(R, { tint: L.tint || '#ffffff', bias: L.bias ?? 0 }, f, st.tex) }); g.draw();
      }
    }
  },
};

// ---------------------------------------------------------------- agua nocturna con reflejos (flotas, puertos)
const FS_WATER = `#version 300 es
precision highp float;
uniform vec4 u_deep,u_far,u_glint; uniform float u_opacity,u_t,u_speed,u_scale,u_persp,u_glints,u_edge,u_ar,u_band,u_bandX; in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
void main(){
  float v=clamp(v_uv.y,0.,1.);
  float z=1./(v*u_persp+.06);
  vec2 q=vec2((v_uv.x-.5)*u_ar*z,z*1.6)*u_scale;
  float n=fbm(q*vec2(.6,2.4)+vec2(u_t*u_speed*.15,u_t*u_speed));
  float n2=fbm(q*vec2(1.4,5.)-vec2(u_t*u_speed*.2,u_t*u_speed*1.6)+3.1);
  vec3 c=mix(u_far.rgb,u_deep.rgb,smoothstep(0.,.9,v));
  c*=.82+.36*n;
  float streak=pow(smoothstep(.5,.92,n2*(.6+.8*n)),2.2);
  float band=exp(-pow((v_uv.x-u_bandX)/u_band,2.));
  c+=u_glint.rgb*streak*u_glints*(.35+.65*band)*(1.-v*.35);
  float a=u_opacity*smoothstep(0.,u_edge,v);
  o=vec4(c*a,a);
}`;
export const water = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl, w = L.w ?? 18, h = L.h ?? 5, x = L.x ?? 0, y = L.y ?? 2.5;
    g.use(g.program('water', FS_WATER), {
      u_m: mul(f.M, spriteMatrix(x, y, w, h, 0)), u_deep: R.rgba(L.color || '#0d0c0b'), u_far: R.rgba(L.far || '#4a4438'), u_glint: R.rgba(L.glint || '#e8dcc2'),
      u_opacity: f.opacity, u_t: f.t, u_speed: L.speed ?? 0.35, u_scale: L.scale ?? 1, u_persp: L.perspective ?? 3, u_glints: L.glints ?? 0.9,
      u_edge: L.edge ?? 0.08, u_ar: w / h * 0.25, u_band: L.band ?? 0.35, u_bandX: L.bandX ?? 0.5,
    }); g.draw();
  },
};

// ---------------------------------------------------------------- lente: prismáticos, mira, lupa con una vista viva
const FS_LENS = `#version 300 es
precision highp float;
uniform sampler2D u_tex; uniform float u_opacity,u_zoom,u_distort,u_rim,u_glare,u_ca,u_flip,u_vig; uniform vec2 u_center; uniform vec4 u_tint,u_rimColor;
in vec2 v_uv; out vec4 o;
vec3 view(vec2 uv){ uv=clamp(uv,0.,1.); if(u_flip>.5) uv.y=1.-uv.y; return texture(u_tex,uv).rgb; }
void main(){
  vec2 d=v_uv*2.-1.; float r=length(d);
  if(r>1.) discard;
  vec2 uv=u_center+d*.5/u_zoom*(1.+u_distort*r*r);
  vec2 ca=d*u_ca*r;
  vec3 c=vec3(view(uv+ca).r,view(uv).g,view(uv-ca).b)*u_tint.rgb;
  c*=1.-u_vig*smoothstep(.55,1.,r);
  c=mix(c,u_rimColor.rgb,smoothstep(1.-u_rim,1.,r)*u_rimColor.a);
  float cres=smoothstep(.55,.25,length((d-vec2(-.35,-.42))*vec2(1.,1.6)))*smoothstep(.15,.45,length(d-vec2(-.2,-.25)));
  float spot=exp(-dot(d-vec2(.38,.34),d-vec2(.38,.34))*60.);
  c+=vec3(1.,.97,.9)*(cres*.35+spot*.6)*u_glare;
  float a=u_opacity*(1.-smoothstep(.985,1.,r));
  o=vec4(c*a,a);
}`;
export const lens = {
  prepare(R, L) {
    if (L.shot && !R.scene.shotsById[L.shot]) throw new Error(`Capa lens: no existe el plano «${L.shot}»`);
    if (L.asset && !R.images[L.asset]) throw new Error(`Capa lens: falta el medio «${L.asset}»`);
    return {};
  },
  draw(R, L, st, f) {
    const g = R.gl, tex = sourceTexture(R, L, f), prog = g.program('lens', FS_LENS);
    for (const ln of L.lenses || [{ x: L.x ?? 0, y: L.y ?? 0, r: L.r ?? 1 }]) {
      const r = ln.r ?? 1;
      g.use(prog, {
        u_m: mul(f.M, spriteMatrix(ln.x ?? 0, ln.y ?? 0, r * 2, r * 2, 0)), u_tex: tex, u_opacity: f.opacity * (ln.opacity ?? 1),
        u_zoom: ln.zoom ?? L.zoom ?? 1, u_distort: L.distort ?? 0.25, u_rim: L.rim ?? 0.12, u_glare: L.glare ?? 0.6, u_ca: L.aberration ?? 0.012,
        u_flip: L.shot ? 1 : 0, u_vig: L.vignette ?? 0.6, u_center: ln.center || L.center || [0.5, 0.5],
        u_tint: R.rgba(L.tint || '#ffffff'), u_rimColor: R.rgba(L.rimColor || '#050403', L.rimAlpha ?? 0.92),
      }); g.draw();
    }
  },
};

// ---------------------------------------------------------------- derrumbe: la imagen se parte en trozos que caen
const FS_HOLE = `#version 300 es
precision highp float;
uniform sampler2D u_tex; uniform float u_opacity; uniform vec4 u_hole,u_tint; in vec2 v_uv; out vec4 o;
void main(){
  if(v_uv.x>u_hole.x&&v_uv.x<u_hole.z&&v_uv.y>u_hole.y&&v_uv.y<u_hole.w) discard;
  vec4 c=texture(u_tex,v_uv); o=vec4(c.rgb*u_tint.rgb,c.a)*u_opacity*u_tint.a;
}`;
export const crumble = {
  prepare(R, L) {
    const img = R.images[L.asset]; if (!img) throw new Error(`Capa crumble: falta el medio «${L.asset}»`);
    const [cols, rows] = L.grid || [26, 30], reg = L.region || [0, 0, 1, 1];
    // celdas sin pintura (alfa ~0) no se dibujan: se mide el alfa medio de cada celda una sola vez
    const probe = canvas2d(cols, rows), pg = probe.getContext('2d', { willReadFrequently: true });
    pg.drawImage(img, reg[0] * img.width, reg[1] * img.height, (reg[2] - reg[0]) * img.width, (reg[3] - reg[1]) * img.height, 0, 0, cols, rows);
    const data = pg.getImageData(0, 0, cols, rows).data, cells = [];
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) if (data[(j * cols + i) * 4 + 3] > 6) cells.push([i, j]);
    return { tex: R.tex(L.asset), w: img.width, h: img.height, cells, cols, rows, reg };
  },
  draw(R, L, st, f) {
    const g = R.gl, r = placeRect(L, st.w, st.h), reg = st.reg, t = f.t;
    const left = r.x - r.w / 2, top = r.y - r.h / 2;
    g.use(g.program('crumble-hole', FS_HOLE), { u_m: mul(f.M, spriteMatrix(r.x, r.y, r.w, r.h, 0)), u_tex: st.tex, u_opacity: f.opacity, u_hole: reg, u_tint: R.rgba(L.tint || '#ffffff') }); g.draw();
    const dir = L.dir || [1, -0.4], dl = Math.hypot(dir[0], dir[1]) || 1, ux = dir[0] / dl, uy = dir[1] / dl;
    const at = L.at ?? 0.5, dur = L.dur ?? 2.5, jit = L.jitter ?? 0.35, life = L.life ?? 1.8, grav = L.gravity ?? 7, speed = L.speed ?? 2.2, spin = L.spin ?? 540, seed = L.seed ?? 5;
    const du = (reg[2] - reg[0]) / st.cols, dv = (reg[3] - reg[1]) / st.rows, ov = L.overlap ?? 0.08, prog = g.program('image', FS_IMAGE);
    for (const [i, j] of st.cells) {
      const k = j * st.cols + i, cu = (i + 0.5) / st.cols - 0.5, cv = (j + 0.5) / st.rows - 0.5;
      const s = clamp(((-cu * ux - cv * uy) + 0.71) / 1.42), td = at + dur * (s * (1 - jit) + rand(seed, k, 1) * jit), tt = t - td;
      if (tt > life) continue;
      const u0 = reg[0] + i * du, v0 = reg[1] + j * dv;
      let x = left + (u0 + du / 2) * r.w, y = top + (v0 + dv / 2) * r.h, rot = 0, o = f.opacity;
      if (tt > 0) {
        const vx = (ux * (0.4 + rand(seed, k, 2)) + (rand(seed, k, 3) - 0.5) * 0.8) * speed, vy = (uy * (0.4 + rand(seed, k, 4)) - rand(seed, k, 5) * 0.6) * speed;
        x += vx * tt; y += vy * tt + 0.5 * grav * tt * tt; rot = (rand(seed, k, 6) - 0.5) * spin * tt; o *= 1 - clamp((tt - life * 0.55) / (life * 0.45));
      }
      g.use(prog, { u_m: mul(f.M, spriteMatrix(x, y, du * r.w * (1 + ov), dv * r.h * (1 + ov), rot)), ...imageUniforms(R, { ...L, crop: [u0 - du * ov / 2, v0 - dv * ov / 2, u0 + du * (1 + ov / 2), v0 + dv * (1 + ov / 2)] }, { ...f, opacity: o }, st.tex) }); g.draw();
    }
  },
};

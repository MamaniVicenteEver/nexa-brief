// Sovereign · capas básicas: image, solid, quad, portal, text, pillar.
import { GLSL_NOISE } from '../core/gl.js';
import { mul, spriteMatrix, squareToQuad, STAGE_W, STAGE_H, ident } from '../core/mat.js';
import { sampleKeys } from '../core/math.js';
import { textCanvas, toRGBA } from '../core/assets.js';
import { loadVideo } from '../core/video.js';
import { ensureFont } from '../core/fonts.js';

// Imagen con alfa premultiplicado. Incluye desenfoque por mipmap (bias), color y modo «tinta».
export const FS_IMAGE = `#version 300 es
precision highp float;
uniform sampler2D u_tex; uniform float u_opacity,u_bias,u_sat,u_contrast,u_bright,u_reveal,u_rough,u_inkOn,u_inkKeep,u_time;
uniform vec4 u_tint,u_crop,u_ink,u_mask; uniform vec2 u_revealDir; uniform float u_maskOn,u_maskSoft;
in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
void main(){
  vec2 uv=u_crop.xy+v_uv*u_crop.zw;
  vec4 c=texture(u_tex,uv,u_bias);
  vec3 rgb=c.a>0.001?c.rgb/c.a:vec3(0.);
  float l=dot(rgb,vec3(.299,.587,.114));
  rgb=mix(vec3(l),rgb,u_sat); rgb=(rgb-.5)*u_contrast+.5+u_bright; rgb*=u_tint.rgb;
  float a=c.a;
  if(u_inkOn>.5){
    float n=fbm(uv*u_rough+vec2(0.,u_time*.15))*.7+dot(uv-.5,u_revealDir)*.6+.3;
    float th=mix(-.25,1.25,u_reveal);
    float m=smoothstep(th+.04,th-.04,n);
    float edge=smoothstep(.0,.05,abs(n-th));
    a*=m; if(u_inkKeep<.5) rgb=mix(u_ink.rgb*1.35,u_ink.rgb*(.75+.5*fbm(uv*40.)),edge); else rgb=mix(u_ink.rgb,rgb,edge);
  }
  if(u_maskOn>.5){ vec2 d=(v_uv-u_mask.xy)/u_mask.zw; a*=smoothstep(1.,1.-u_maskSoft,length(d)); }
  o=vec4(clamp(rgb,0.,1.)*a,a)*u_opacity*u_tint.a;
}`;

const FS_SOLID = `#version 300 es
precision highp float;
uniform vec4 u_a,u_b; uniform float u_opacity; in vec2 v_uv; out vec4 o;
void main(){ vec4 c=mix(u_a,u_b,v_uv.y); o=vec4(c.rgb*c.a,c.a)*u_opacity; }`;

const FS_SHADOW = `#version 300 es
precision highp float;
uniform float u_opacity,u_soft; in vec2 v_uv; out vec4 o;
void main(){ vec2 d=min(v_uv,1.-v_uv); float a=smoothstep(0.,u_soft,d.x)*smoothstep(0.,u_soft,d.y); o=vec4(0.,0.,0.,a*u_opacity); }`;

const FS_PILLAR = `#version 300 es
precision highp float;
uniform vec4 u_color,u_edge; uniform float u_opacity,u_soft; in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
void main(){
  float a=smoothstep(0.,u_soft,v_uv.x)*smoothstep(0.,u_soft,1.-v_uv.x);
  float streak=.85+.15*fbm(vec2(v_uv.x*6.,v_uv.y*.6)*4.);
  float rim=smoothstep(.25,0.,abs(v_uv.x-.18))*.6;
  vec3 c=u_color.rgb*streak+u_edge.rgb*rim;
  o=vec4(c*a,a)*u_opacity;
}`;

// Recorte [x0,y0,x1,y1] → [x,y,w,h]. Un plano renderizado a textura (L.shot) llega invertido en vertical.
function cropRect(c, fromShot) {
  const r = c ? [c[0], c[1], c[2] - c[0], c[3] - c[1]] : [0, 0, 1, 1];
  return fromShot ? [r[0], r[1] + r[3], r[2], -r[3]] : r;
}
export function imageUniforms(R, L, f, tex) {
  const ink = L.ink;
  return {
    u_tex: tex, u_opacity: f.opacity, u_bias: (L.bias ?? 0) + (f.k.bias ?? 0), u_sat: L.sat ?? 1, u_contrast: L.contrast ?? 1, u_bright: (L.bright ?? 0) + (f.k.bright ?? 0),
    u_tint: R.rgba(L.tint || '#ffffff'), u_crop: cropRect(L.crop, L.shot),
    u_inkOn: ink ? 1 : 0, u_ink: R.rgba(ink?.color || '@red'), u_reveal: f.k.reveal ?? ink?.reveal ?? 1,
    u_rough: ink?.rough ?? 6, u_revealDir: ink?.dir || [1, 0], u_time: f.t, u_inkKeep: ink?.keep ? 1 : 0,
    u_maskOn: L.mask ? 1 : 0, u_mask: L.mask ? [L.mask.cx ?? 0.5, L.mask.cy ?? 0.5, L.mask.rx ?? 0.5, L.mask.ry ?? 0.5] : [0.5, 0.5, 0.5, 0.5], u_maskSoft: L.mask?.soft ?? 0.3,
  };
}

// Rectángulo en escenario según fit (cover/contain) o x,y,w,h explícitos.
export function placeRect(L, tw, th) {
  const ar = tw / th;
  if (L.fit === 'cover' || L.fit === 'contain' || (!L.w && !L.h)) {
    const over = L.overscan ?? 1;
    let w = STAGE_W, h = STAGE_W / ar;
    if ((L.fit === 'contain') ? h > STAGE_H : h < STAGE_H) { h = STAGE_H; w = h * ar; }
    return { x: L.x ?? 0, y: L.y ?? 0, w: w * over, h: h * over };
  }
  const w = L.w ?? L.h * ar, h = L.h ?? L.w / ar;
  return { x: L.x ?? 0, y: L.y ?? 0, w, h };
}

export const image = {
  async prepare(R, L) {
    if (L.video) {
      const src = R.scene.assets?.[L.asset];
      if (!src) throw new Error(`Capa video: falta el medio «${L.asset}»`);
      const video = await loadVideo(new URL(src, R.sceneURL));
      return { tex: R.gl.texture(video), w: video.videoWidth, h: video.videoHeight, video, videoTime: -1 };
    }
    const img = R.images[L.asset];
    if (!img) throw new Error(`Capa image: falta el medio «${L.asset}»`);
    return { tex: R.tex(L.asset), w: img.width, h: img.height };
  },
  draw(R, L, st, f) {
    const g = R.gl, r = placeRect(L, st.w, st.h), a = L.anchor || [0.5, 0.5];
    const ax = a[0], ay = a[1];
    const m = mul(f.M, spriteMatrix(r.x + (ax - 0.5) * r.w, r.y + (ay - 0.5) * r.h, r.w, r.h, L.rot || 0, ax, ay, L.flipX));
    const p = g.program('image', FS_IMAGE);
    g.use(p, { u_m: m, ...imageUniforms(R, L, f, st.tex) }); g.draw();
  },
};

export const solid = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl, p = g.program('solid', FS_SOLID);
    // ocupa toda la pantalla (no sigue a la cámara)
    const m = new Float32Array([2, 0, 0, 0, -2, 0, -1, 1, 1]);
    g.use(p, { u_m: m, u_a: R.rgba(L.color || L.top || '#000'), u_b: R.rgba(L.bottom || L.color || '#000'), u_opacity: f.opacity }); g.draw();
  },
};

// Textura de una fuente: asset | textura con nombre (scene.textures) | plano (portal).
export function sourceTexture(R, src, f) {
  if (src.shot) return R.renderShot(src.shot, (src.time === 'local' ? f.t : f.T) + (src.offset || 0), 'src:' + src.shot, src.size || [1280, 720], { zoom: src.zoom });
  if (src.texture) return R.namedTexture(src.texture);
  if (src.asset) return R.tex(src.asset);
  throw new Error('Fuente de textura sin asset, texture ni shot');
}

// Esquinas relativas a otra capa image (rel = [[u,v] x4] dentro de su imagen): huecos de marcos, pantallas.
export function parentCorners(R, L) {
  const P = R.scene.shots.flatMap(s => s.layers).find(x => x.id === L.parent);
  if (!P) throw new Error(`Capa quad: no existe la capa padre «${L.parent}»`);
  const img = R.images[P.asset], r = placeRect(P, img.width, img.height);
  return L.rel.map(([u, v]) => [r.x - r.w / 2 + (P.flipX ? 1 - u : u) * r.w, r.y - r.h / 2 + v * r.h]);
}
export const quad = {
  prepare(R, L) {
    if (L.asset && !R.images[L.asset]) throw new Error(`Capa quad: falta el medio «${L.asset}»`);
    if (L.parent) L.corners = parentCorners(R, L);
    return {};
  },
  draw(R, L, st, f) {
    const g = R.gl;
    const corners = L.cornerKeys ? sampleKeys(L.cornerKeys, f.t).c : L.corners;
    const tex = sourceTexture(R, L, f);
    if (L.shadow) {
      const s = L.shadow, off = s.offset || [0.15, 0.2], grow = s.grow ?? 0.25;
      const cx = corners.reduce((a, c) => a + c[0], 0) / 4, cy = corners.reduce((a, c) => a + c[1], 0) / 4;
      const sc = corners.map(c => [cx + (c[0] - cx) * (1 + grow * 0.3) + off[0], cy + (c[1] - cy) * (1 + grow * 0.3) + off[1]]);
      g.use(g.program('shadow', FS_SHADOW), { u_m: mul(f.M, squareToQuad(sc)), u_opacity: (s.opacity ?? 0.5) * f.opacity, u_soft: s.soft ?? 0.12 }); g.draw();
    }
    g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, squareToQuad(corners)), ...imageUniforms(R, L, f, tex) }); g.draw();
  },
};

// Portal: otro plano visto a través de un rectángulo (ventana, pantalla, cartel vivo).
export const portal = {
  prepare(R, L) { if (!R.scene.shotsById[L.shot]) throw new Error(`Capa portal: no existe el plano «${L.shot}»`); return {}; },
  draw(R, L, st, f) {
    // fill: 'screen' → el plano fuente se renderiza con la proporción de salida (y su encuadre vertical) y cubre la vista
    const screen = L.fill === 'screen', g = R.gl;
    const tex = sourceTexture(R, screen ? { ...L, size: [R.current?.w ?? R.canvas.width, R.current?.h ?? R.canvas.height] } : L, f);
    const w = screen ? STAGE_H * f.aspect : (L.w ?? STAGE_W), h = screen ? STAGE_H : (L.h ?? w * 9 / 16);
    g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, spriteMatrix(screen ? 0 : (L.x ?? 0), screen ? 0 : (L.y ?? 0), w, h, L.rot || 0)), ...imageUniforms(R, L, f, tex) }); g.draw();
  },
};

export const text = {
  async prepare(R, L) {
    if (L.font) await ensureFont(R.engineBase, L.font);
    const c = textCanvas({ ...L, color: R.color(L.color || '#fff'), stroke: R.color(L.stroke || '#000'), shadow: L.shadow ? R.color(L.shadow) : null, px: 220 });
    return { tex: R.gl.texture(c), w: c.width, h: c.height, lyricIndex: -1 };
  },
  draw(R, L, st, f) {
    if (L.lyricWords) {
      const index = L.lyricWords.findIndex(word => f.T >= word.start && f.T < word.end);
      if (index !== st.lyricIndex) {
        const word = L.lyricWords[index];
        const highlight = word ? { offset: word.offset, length: word.length, color: R.color(L.lyricHighlightColor || '#ffd54a') } : null;
        const c = textCanvas({ ...L, color: R.color(L.color || '#fff'), stroke: R.color(L.stroke || '#000'), shadow: L.shadow ? R.color(L.shadow) : null, px: 220, highlight });
        R.gl.update(st.tex, c, true); st.w = c.width; st.h = c.height; st.lyricIndex = index;
      }
    }
    const g = R.gl, h = L.h ?? 1, w = h * st.w / st.h, a = L.anchor || [0.5, 0.5];
    g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, spriteMatrix(L.x ?? 0, L.y ?? 0, w, h, L.rot || 0, a[0], a[1])), ...imageUniforms(R, { ...L, tint: '#fff' }, f, st.tex) }); g.draw();
  },
};

// Pilar oscuro en primer plano (columna, marco): se usa como objeto que tapa en barridos.
export const pillar = {
  prepare() { return {}; },
  draw(R, L, st, f) {
    const g = R.gl;
    g.use(g.program('pillar', FS_PILLAR), { u_m: mul(f.M, spriteMatrix(L.x ?? 0, L.y ?? 0, L.w ?? 3, L.h ?? 12, L.rot || 0)), u_color: R.rgba(L.color || '#0b0a09'), u_edge: R.rgba(L.edge || '#3a2a1c'), u_soft: L.soft ?? 0.08, u_opacity: f.opacity }); g.draw();
  },
};

export const identity = ident;

// Sovereign · transiciones entre dos planos (A sale, B entra). p = progreso 0..1 ya con curva.
import { GLSL_NOISE } from '../core/gl.js';

const HEAD = `#version 300 es
precision highp float;
uniform sampler2D u_a,u_b; uniform float u_p,u_hasA,u_hasB,u_aspect,u_t; uniform vec4 u_color; in vec2 v_uv; out vec4 o;
${GLSL_NOISE}
vec4 A(vec2 uv){ return u_hasA>.5?texture(u_a,uv):u_color; }
vec4 B(vec2 uv){ return u_hasB>.5?texture(u_b,uv):u_color; }
`;

export const SHADERS = {
  crossfade: HEAD + `void main(){ o=mix(A(v_uv),B(v_uv),u_p); }`,
  fade: HEAD + `uniform float u_hold;
void main(){ float h=u_hold*.5; float pa=clamp(u_p/(.5-h),0.,1.), pb=clamp((u_p-.5-h)/(.5-h),0.,1.);
  o = u_p<.5 ? mix(A(v_uv),u_color,pa) : mix(u_color,B(v_uv),pb); }`,
  ink: HEAD + `uniform float u_scale,u_edge; uniform vec2 u_dir; uniform vec4 u_ink;
void main(){
  vec2 q=v_uv*vec2(u_aspect,1.);
  float n=fbm(q*u_scale+vec2(3.1,1.7))*.75+dot(v_uv-.5,u_dir)*.5+.15;
  float th=mix(-.3,1.3,u_p);
  float m=smoothstep(th-.02,th+.02,n);
  float rim=smoothstep(u_edge,0.,abs(n-th));
  vec4 c=mix(B(v_uv),A(v_uv),m);
  float grain=fbm(q*60.);
  o=mix(c,vec4(u_ink.rgb*(.7+.5*grain),1.),rim*u_ink.a);
}`,
  whip: HEAD + `uniform vec2 u_dir; uniform float u_len;
void main(){
  float s=u_p<.5?u_p*2.:(1.-u_p)*2.;
  vec2 off=u_dir*s*s*u_len;
  vec2 shift=u_p<.5?u_dir*u_p*u_p*.6:-u_dir*(1.-u_p)*(1.-u_p)*.6;
  vec4 acc=vec4(0.);
  for(int i=0;i<24;i++){ float k=float(i)/23.-.5; vec2 uv=v_uv+shift+off*k; acc+= u_p<.5?A(uv):B(uv); }
  o=acc/24.;
}`,
  zoomflash: HEAD + `uniform float u_len,u_flash; uniform vec2 u_center;
void main(){
  float s=u_p<.5?u_p*2.:(1.-u_p)*2.;
  vec2 d=(v_uv-u_center);
  vec4 acc=vec4(0.);
  for(int i=0;i<24;i++){ float k=1.-float(i)/23.*s*u_len; vec2 uv=u_center+d*k; acc+= u_p<.5?A(uv):B(uv); }
  acc/=24.;
  float f=exp(-pow((u_p-.5)/.12,2.))*u_flash;
  o=mix(acc,vec4(1.,.98,.92,1.),f);
}`,
  startear: HEAD + `uniform vec2 u_center; uniform float u_points,u_rot,u_rough,u_rim; uniform vec4 u_paper;
float starR(float a){ float k=u_points; float s=abs(fract((a/6.2831853)*k+u_rot)-.5)*2.; return mix(.45,1.,pow(s,1.6)); }
void main(){
  vec2 d=(v_uv-u_center)*vec2(u_aspect,1.);
  float a=atan(d.y,d.x), r=length(d);
  float R=starR(a)*u_p*u_p*2.6;
  float jag=(fbm(vec2(a*9.,r*14.))-.5)*u_rough*(.2+u_p);
  float e=r-(R+jag);
  float inside=smoothstep(.004,-.004,e);
  float rim=smoothstep(u_rim,0.,abs(e+u_rim*.5))*step(e,u_rim*.2)*step(-u_rim*1.4,e);
  vec4 c=mix(A(v_uv),B(v_uv),inside);
  float fib=fbm(vec2(a*40.,r*80.));
  vec4 paper=vec4(u_paper.rgb*(.85+.25*fib),1.);
  c=mix(c,paper,rim*(.75+.25*fib));
  c.rgb*=1.-smoothstep(.0,.05,-e)*(1.-smoothstep(.05,.12,-e))*.25*step(e,0.);
  o=c;
}`,
  // franjas de bandera que tapan A banda por banda y se retiran sobre B (colores alternos)
  blinds: HEAD + `uniform float u_count,u_stagger,u_vertical; uniform vec4 u_c1,u_c2;
void main(){
  vec2 q=u_vertical>.5?vec2(1.-v_uv.y,v_uv.x):v_uv;
  float i=floor(q.y*u_count), fi=i/max(1.,u_count-1.);
  float x=mod(i,2.)<.5?q.x:1.-q.x;
  float a=clamp(u_p*2.*(1.+u_stagger)-u_stagger*fi,0.,1.), b=clamp((u_p-.5)*2.*(1.+u_stagger)-u_stagger*fi,0.,1.);
  vec4 band=mod(i,2.)<.5?u_c1:u_c2;
  float sh=.88+.12*smoothstep(0.,.5,fract(q.y*u_count));
  band.rgb*=sh;
  vec4 c=u_p<.5?(x<a?band:A(v_uv)):(x<b?B(v_uv):band);
  o=c;
}`,
  // iris de noticiero: círculo que se cierra sobre A y se abre sobre B
  iris: HEAD + `uniform vec2 u_center; uniform float u_rim; uniform vec4 u_rimColor;
void main(){
  vec2 d=(v_uv-u_center)*vec2(u_aspect,1.);
  float R=length(vec2(u_aspect,1.))*.62, r=length(d);
  float rad=u_p<.5?R*(1.-u_p*2.):R*(u_p-.5)*2.;
  float inside=smoothstep(rad+.003,rad-.003,r);
  vec4 c=mix(u_color,u_p<.5?A(v_uv):B(v_uv),inside);
  float rim=smoothstep(u_rim,0.,abs(r-rad))*step(.002,rad);
  o=mix(c,u_rimColor,rim*u_rimColor.a);
}`,
  // corte con fallo de señal: franjas horizontales desplazadas, canales RGB separados y líneas de ruido
  glitch: HEAD + `uniform float u_slices,u_shift,u_split,u_seed,u_steps,u_bars;
void main(){
  float s=sin(u_p*3.14159265), k=floor(u_p*u_steps);
  float band=floor(v_uv.y*u_slices*(.6+.8*h21(vec2(k,u_seed))));
  float r=h21(vec2(band,k+u_seed)), on=step(.45,r);
  vec2 uv=vec2(fract(v_uv.x+(r-.5)*2.*u_shift*s*on),v_uv.y);
  float pick=step(.5,u_p+(h21(vec2(band*1.7,k))-.5)*.6*s);
  float sp=u_split*s*(.4+.6*on);
  vec3 c=vec3(mix(A(uv+vec2(sp,0.)),B(uv+vec2(sp,0.)),pick).r, mix(A(uv),B(uv),pick).g, mix(A(uv-vec2(sp,0.)),B(uv-vec2(sp,0.)),pick).b);
  float line=step(1.-u_bars*s*.22,h21(vec2(floor(v_uv.y*110.),k*3.1+u_seed)));
  c=mix(c,vec3(.95,.9,.82)*h21(vec2(v_uv.x*40.,k)),line*.7);
  c*=1.-.16*s*step(.5,fract(v_uv.y*180.));
  o=vec4(c,1.);
}`,
};

export function transitionUniforms(R, T, p) {
  const u = { u_p: p, u_color: R.rgba(T.color || '#000000'), u_t: p };
  switch (T.type) {
    case 'fade': u.u_hold = T.hold ?? 0.1; break;
    case 'ink': u.u_scale = T.scale ?? 3.2; u.u_edge = T.edge ?? 0.045; u.u_dir = T.dir || [0.8, 0.2]; u.u_ink = R.rgba(T.ink || '@red', T.inkAlpha ?? 1); break;
    case 'whip': { const a = (T.angle ?? 0) * Math.PI / 180; u.u_dir = [Math.cos(a), Math.sin(a)]; u.u_len = T.length ?? 0.35; break; }
    case 'zoomflash': u.u_len = T.length ?? 0.5; u.u_flash = T.flash ?? 1; u.u_center = T.center || [0.5, 0.5]; break;
    case 'blinds': u.u_count = T.count ?? 13; u.u_stagger = T.stagger ?? 0.6; u.u_vertical = T.vertical ? 1 : 0; u.u_c1 = R.rgba(T.color1 || '@red'); u.u_c2 = R.rgba(T.color2 || '@paperLight'); break;
    case 'iris': u.u_center = T.center || [0.5, 0.5]; u.u_rim = T.rim ?? 0.012; u.u_rimColor = R.rgba(T.rimColor || '@paper', T.rimAlpha ?? 0.9); break;
    case 'glitch': u.u_slices = T.slices ?? 18; u.u_shift = T.shift ?? 0.12; u.u_split = T.split ?? 0.012; u.u_seed = T.seed ?? 1; u.u_steps = T.steps ?? 10; u.u_bars = T.bars ?? 0.6; break;
    case 'startear': u.u_center = T.center || [0.5, 0.5]; u.u_points = T.points ?? 5; u.u_rot = T.rotation ?? 0.25; u.u_rough = T.rough ?? 0.18; u.u_rim = T.rim ?? 0.035; u.u_paper = R.rgba(T.paper || '@paper'); break;
  }
  return u;
}

// Sovereign · acabado de película/cartel: gradación por paleta, grano, polvo, rayas, viñeta, parpadeo,
// vaivén de proyector y bandas. Todo depende del número de cuadro (determinista).
export const FS_FINISH = `#version 300 es
precision highp float;
uniform sampler2D u_src; uniform vec2 u_res; uniform float u_frame,u_t;
uniform float u_mode,u_sat,u_contrast,u_bright,u_warm,u_redKeep,u_blueKeep,u_vig,u_vigSoft,u_grain,u_grainSize,u_flicker,u_dust,u_scratch,u_weave,u_letter,u_ca,u_fade,u_gate,u_leak;
uniform vec3 u_paper,u_ink; uniform vec4 u_tint;
in vec2 v_uv; out vec4 o;
float h11(float n){ return fract(sin(n*127.1)*43758.5453); }
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
void main(){
  float fr=u_frame;
  vec2 uv=v_uv+vec2(h11(fr*1.3)-.5,h11(fr*2.7)-.5)*u_weave/u_res;
  vec3 c;
  if(u_ca>0.){ vec2 d=(uv-.5)*u_ca; c=vec3(texture(u_src,uv+d).r,texture(u_src,uv).g,texture(u_src,uv-d).b); } else c=texture(u_src,uv).rgb;
  float l=dot(c,vec3(.299,.587,.114));
  float red=smoothstep(.06,.28,c.r-max(c.g,c.b)*.9);
  if(u_mode>.5&&u_mode<1.5){ vec3 s=mix(u_ink,u_paper,l); c=mix(s,c,u_sat); }
  else if(u_mode>1.5&&u_mode<2.5){ vec3 s=mix(u_ink,u_paper,l); c=mix(s,c*vec3(1.08,.92,.9),red*u_redKeep); }
  else if(u_mode>2.5&&u_mode<3.5){ c=mix(vec3(l),c,red*u_redKeep); }
  else if(u_mode>3.5){ float rs=smoothstep(.1,.32,c.r-max(c.g*1.9,c.b*1.2)); float bs=smoothstep(.04,.16,c.b-max(c.r,c.g)*1.12)*smoothstep(.06,.18,c.b); vec3 s=mix(u_ink,u_paper,smoothstep(0.,1.,l)); s=mix(s,c,u_sat); vec3 c0=c; c=mix(s,c0*vec3(1.05,.95,.95),rs*u_redKeep); c=mix(c,c0*vec3(.92,.96,1.08),bs*u_blueKeep); }
  else { c=mix(vec3(l),c,u_sat); }
  c=(c-.5)*u_contrast+.5+u_bright;
  c*=vec3(1.+u_warm*.07,1.+u_warm*.01,1.-u_warm*.09);
  c=mix(c,u_tint.rgb,u_tint.a);
  c*=1.+(h11(floor(u_t*24.)+.5)-.5)*u_flicker;
  vec2 q=(uv-.5)*vec2(u_res.x/u_res.y,1.); float r=length(q)/length(vec2(u_res.x/u_res.y,1.)*.5);
  c*=1.-u_vig*smoothstep(1.-u_vigSoft,1.15,r);
  vec2 px=gl_FragCoord.xy;
  float g=h21(floor(px/u_grainSize)+vec2(fr*17.,fr*31.))-.5;
  c+=g*u_grain*(1.-l*.45);
  // polvo: una mota posible por celda y por cuadro
  vec2 grid=vec2(28.,16.); vec2 cell=floor(uv*grid); float hc=h21(cell+fr*1.618);
  if(hc<u_dust*.04){ vec2 cp=(cell+vec2(h21(cell+fr),h21(cell-fr)))/grid; float rad=(.6+h21(cell*3.+fr)*2.2)/u_res.y; float d=length((uv-cp)*vec2(u_res.x/u_res.y,1.));
    float m=smoothstep(rad,rad*.3,d); c=mix(c, hc<u_dust*.02?vec3(.95,.9,.8):vec3(.08,.06,.05), m*.7); }
  // rayas verticales
  for(int i=0;i<2;i++){ float hi=h11(fr*3.1+float(i)*9.7); if(hi<u_scratch){ float x=h11(fr*7.3+float(i)); float w=1.2/u_res.x; float m=smoothstep(w,0.,abs(uv.x-x))*(.5+.5*sin(uv.y*40.+fr)); c=mix(c,vec3(.92,.88,.8),m*.35); } }
  // ventanilla del proyector: esquinas redondeadas oscuras que tiemblan un poco
  if(u_gate>0.){ vec2 g2=abs(v_uv-.5)*2.; vec2 e=max(g2-vec2(.84,.78),0.)/vec2(.16,.22); float gd=length(e)+(h11(fr*.7)-.5)*.05; c*=1.-u_gate*smoothstep(.1,1.,gd); }
  // fuga de luz cálida que deriva por el cuadro
  if(u_leak>0.){ float ph=u_t*.23; vec2 lp=vec2(-.1+.25*sin(ph*1.3),.2+.5*sin(ph*.7+1.)); float ld=length((v_uv-lp)*vec2(u_res.x/u_res.y,1.)); c+=u_leak*(.55+.45*sin(u_t*.9+sin(u_t*.37)*2.))*vec3(1.,.42,.12)*exp(-ld*ld*3.); }
  c=mix(c,vec3(0.),u_fade);
  if(u_letter>0.){ float bar=(1.-(u_res.x/u_res.y)/u_letter)*.5; if(bar>0.&&(v_uv.y<bar||v_uv.y>1.-bar)) c=vec3(0.); }
  o=vec4(clamp(c,0.,1.),1.);
}`;

const MODES = { none: 0, sepia: 1, redblack: 2, bw: 3, poster: 4 };
export function finishUniforms(R, F, frame, t, w, h) {
  return {
    u_res: [w, h], u_frame: frame, u_t: t, u_mode: MODES[F.grade] ?? 0, u_sat: F.saturation ?? 1, u_contrast: F.contrast ?? 1, u_bright: F.brightness ?? 0,
    u_warm: F.warmth ?? 0, u_redKeep: F.redKeep ?? 1, u_blueKeep: F.blueKeep ?? 0, u_vig: F.vignette ?? 0.5, u_vigSoft: F.vignetteSoft ?? 0.55, u_grain: F.grain ?? 0.08,
    u_grainSize: F.grainSize ?? 1.5, u_flicker: F.flicker ?? 0.04, u_dust: F.dust ?? 0.5, u_scratch: F.scratches ?? 0.15, u_weave: F.weave ?? 1.2,
    u_letter: F.letterbox ?? 0, u_ca: F.aberration ?? 0, u_fade: F.fade ?? 0, u_gate: F.gate ?? 0, u_leak: F.leak ?? 0,
    u_paper: R.rgba(F.paper || '@paper').slice(0, 3), u_ink: R.rgba(F.ink || '@ink').slice(0, 3), u_tint: R.rgba(F.tint || '#000000', F.tintAmount ?? 0),
  };
}

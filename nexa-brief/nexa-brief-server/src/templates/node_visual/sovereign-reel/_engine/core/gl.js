// Sovereign · envoltura mínima de WebGL2: programas, texturas, destinos de render y mallas.
// Todo se dibuja con alfa premultiplicado.

const VS_SPRITE = `#version 300 es
in vec2 a_uv; uniform mat3 u_m; out vec2 v_uv;
void main(){ vec3 p=u_m*vec3(a_uv,1.); gl_Position=vec4(p.xy,0.,p.z); v_uv=a_uv; }`;

export const GLSL_NOISE = `
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vnoise(vec2 p){ vec2 i=floor(p), f=fract(p); vec2 u=f*f*(3.-2.*f);
  return mix(mix(h21(i),h21(i+vec2(1,0)),u.x), mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),u.x), u.y); }
float fbm(vec2 p){ float a=.5, s=0.; for(int i=0;i<5;i++){ s+=a*vnoise(p); p=p*2.03+vec2(1.7,9.2); a*=.5; } return s; }
`;

export class GL {
  constructor(canvas) {
    const gl = canvas.getContext('webgl2', { alpha: false, antialias: true, premultipliedAlpha: true, preserveDrawingBuffer: true });
    if (!gl) throw new Error('Este navegador no tiene WebGL2: el motor Sovereign lo necesita.');
    this.gl = gl; this.canvas = canvas;
    this.programs = new Map(); this.targets = new Map(); this.grids = new Map();
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    this.quad = this._mesh(new Float32Array([0, 0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 1]));
    this.points = gl.createBuffer(); this.pointsVao = gl.createVertexArray();
    this.white = this.texture(Object.assign(document.createElement('canvas'), { width: 2, height: 2 }), { fill: '#fff' });
  }
  _mesh(data) {
    const gl = this.gl, vao = gl.createVertexArray(), buf = gl.createBuffer();
    gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0); gl.bindVertexArray(null);
    return { vao, count: data.length / 2 };
  }
  grid(nx, ny) {
    const key = nx + 'x' + ny;
    if (!this.grids.has(key)) {
      const v = [];
      for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
        const u0 = i / nx, u1 = (i + 1) / nx, v0 = j / ny, v1 = (j + 1) / ny;
        v.push(u0, v0, u1, v0, u0, v1, u0, v1, u1, v0, u1, v1);
      }
      this.grids.set(key, this._mesh(new Float32Array(v)));
    }
    return this.grids.get(key);
  }
  program(name, fs, vs = VS_SPRITE) {
    if (this.programs.has(name)) return this.programs.get(name);
    const gl = this.gl;
    const sh = (type, src) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`Shader ${name}: ${gl.getShaderInfoLog(s)}`);
      return s;
    };
    const p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs));
    gl.bindAttribLocation(p, 0, 'a_uv'); gl.bindAttribLocation(p, 1, 'a_p'); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`Programa ${name}: ${gl.getProgramInfoLog(p)}`);
    const prog = { p, loc: new Map(), name };
    this.programs.set(name, prog);
    return prog;
  }
  use(prog, uniforms = {}) {
    const gl = this.gl; gl.useProgram(prog.p);
    let unit = 0;
    for (const [k, v] of Object.entries(uniforms)) {
      if (!prog.loc.has(k)) prog.loc.set(k, gl.getUniformLocation(prog.p, k));
      const l = prog.loc.get(k);
      if (l === null || v === undefined) continue;
      if (v instanceof WebGLTexture) { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, v); gl.uniform1i(l, unit++); }
      else if (v && v.int !== undefined) gl.uniform1i(l, v.int);
      else if (v && v.v2) gl.uniform2fv(l, v.v2);
      else if (typeof v === 'number') gl.uniform1f(l, v);
      else if (v instanceof Float32Array && v.length === 9) gl.uniformMatrix3fv(l, false, v);
      else if (v.length === 2) gl.uniform2fv(l, v);
      else if (v.length === 3) gl.uniform3fv(l, v);
      else if (v.length === 4) gl.uniform4fv(l, v);
      else gl.uniform1fv(l, v);
    }
  }
  draw(mesh = this.quad) { const gl = this.gl; gl.bindVertexArray(mesh.vao); gl.drawArrays(gl.TRIANGLES, 0, mesh.count); gl.bindVertexArray(null); }
  blend(mode = 'normal') {
    const gl = this.gl;
    if (mode === 'add') gl.blendFunc(gl.ONE, gl.ONE);
    else if (mode === 'screen') gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR);
    else if (mode === 'multiply') gl.blendFunc(gl.DST_COLOR, gl.ONE_MINUS_SRC_ALPHA);
    else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  }
  texture(src, { mipmap = true, wrap = 'clamp', fill } = {}) {
    const gl = this.gl;
    if (fill) { const c = src.getContext('2d'); c.fillStyle = fill; c.fillRect(0, 0, src.width, src.height); }
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
    const w = wrap === 'repeat' ? gl.REPEAT : gl.CLAMP_TO_EDGE;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, w); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, w);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    if (mipmap) { gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); }
    else gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    t.width = src.width; t.height = src.height;
    return t;
  }
  update(t, src, mipmap = false) {
    const gl = this.gl; gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
    if (mipmap) gl.generateMipmap(gl.TEXTURE_2D);
  }
  // Destino de render con nombre (se reutiliza entre cuadros).
  target(name, w, h) {
    const gl = this.gl;
    let t = this.targets.get(name);
    if (t && t.w === w && t.h === h) return t;
    if (t) { gl.deleteFramebuffer(t.fb); gl.deleteTexture(t.tex); }
    const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    t = { fb, tex, w, h, name }; tex.width = w; tex.height = h;
    this.targets.set(name, t);
    return t;
  }
  bind(target, clear) {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, target ? target.fb : null);
    gl.viewport(0, 0, target ? target.w : this.canvas.width, target ? target.h : this.canvas.height);
    if (clear) { gl.clearColor(clear[0], clear[1], clear[2], clear[3] ?? 1); gl.clear(gl.COLOR_BUFFER_BIT); }
  }
  // Puntos (partículas): a_uv = posición NDC, segundo atributo = [tamaño px, alfa, mezcla color].
  drawPoints(data, count) {
    const gl = this.gl;
    gl.bindVertexArray(this.pointsVao); gl.bindBuffer(gl.ARRAY_BUFFER, this.points);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 20, 8);
    gl.drawArrays(gl.POINTS, 0, count); gl.bindVertexArray(null);
  }
}

// Sovereign · matrices 3x3 (column-major) para 2D proyectivo.
// Escenario: 16 x 9 unidades, origen al centro, x a la derecha, y hacia abajo.

export const STAGE_W = 16, STAGE_H = 9;

export const ident = () => new Float32Array([1, 0, 0, 0, 1, 0, 0, 0, 1]);
export function mul(a, b) {
  const o = new Float32Array(9);
  for (let c = 0; c < 3; c++) for (let r = 0; r < 3; r++)
    o[c * 3 + r] = a[r] * b[c * 3] + a[3 + r] * b[c * 3 + 1] + a[6 + r] * b[c * 3 + 2];
  return o;
}
export const translate = (x, y) => new Float32Array([1, 0, 0, 0, 1, 0, x, y, 1]);
export const scale = (x, y = x) => new Float32Array([x, 0, 0, 0, y, 0, 0, 0, 1]);
export function rotate(r) { const c = Math.cos(r), s = Math.sin(r); return new Float32Array([c, s, 0, -s, c, 0, 0, 0, 1]); }
export const chain = (...ms) => ms.reduce((a, b) => mul(a, b));

// Cuadrado unidad (0..1) → cuadrilátero [TL, TR, BR, BL] (homografía).
export function squareToQuad(p) {
  const [x0, y0] = p[0], [x1, y1] = p[1], [x2, y2] = p[2], [x3, y3] = p[3];
  const dx1 = x1 - x2, dx2 = x3 - x2, dy1 = y1 - y2, dy2 = y3 - y2;
  const sx = x0 - x1 + x2 - x3, sy = y0 - y1 + y2 - y3;
  let g = 0, h = 0;
  if (Math.abs(sx) > 1e-9 || Math.abs(sy) > 1e-9) {
    const den = dx1 * dy2 - dx2 * dy1;
    g = (sx * dy2 - dx2 * sy) / den;
    h = (dx1 * sy - sx * dy1) / den;
  }
  const a = x1 - x0 + g * x1, b = x3 - x0 + h * x3, c = x0;
  const d = y1 - y0 + g * y1, e = y3 - y0 + h * y3, f = y0;
  return new Float32Array([a, d, g, b, e, h, c, f, 1]);
}
export function apply(m, x, y) {
  const X = m[0] * x + m[3] * y + m[6], Y = m[1] * x + m[4] * y + m[7], W = m[2] * x + m[5] * y + m[8];
  return [X / W, Y / W];
}

// Cámara → matriz escenario → NDC. aspect = ancho/alto de la salida.
// En vertical (aspect < 1) se ve la franja central de alto completo; cam.x permite reencuadrar.
export function viewMatrix(cam, aspect) {
  const hv = STAGE_H / cam.zoom, wv = hv * aspect;
  return chain(scale(2 / wv, -2 / hv), rotate(-(cam.rot || 0) * Math.PI / 180), translate(-cam.x, -cam.y));
}

// Rectángulo de un sprite: centro (x,y), tamaño (w,h), giro en grados, ancla 0..1.
export function spriteMatrix(x, y, w, h, rotDeg = 0, ax = 0.5, ay = 0.5, flipX = false) {
  return chain(translate(x, y), rotate(rotDeg * Math.PI / 180), scale(flipX ? -w : w, h), translate(-ax, -ay));
}

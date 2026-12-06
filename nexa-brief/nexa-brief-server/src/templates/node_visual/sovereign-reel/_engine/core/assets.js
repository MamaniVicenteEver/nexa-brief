// Sovereign · carga de medios y texturas generadas por código (banderas, estrellas, aviones, carteles, textos).
// Las texturas generadas dependen solo del JSON: mismo JSON, mismos píxeles.

import { rgba, rand } from './math.js';

export const loadImage = async url => {
  const img = new Image(); img.crossOrigin = 'anonymous'; img.src = url;
  try { await img.decode(); } catch { throw new Error(`No se pudo cargar la imagen ${url}`); }
  return img;
};
export const canvas2d = (w, h) => { const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; };
export const css = c => (Array.isArray(c) ? `rgba(${Math.round(c[0] * 255)},${Math.round(c[1] * 255)},${Math.round(c[2] * 255)},${c[3] ?? 1})` : c);

// ---------------------------------------------------------------- emblemas vectoriales (presets/emblems.json)
const emblemCache = new Map();
export function emblemShape(emblems, id) {
  if (emblemCache.has(id)) return emblemCache.get(id);
  const e = emblems[id];
  if (!e) throw new Error(`Emblema desconocido: ${id}`);
  const paths = e.paths.map(d => new Path2D(d));
  // Caja real: se dibuja una vez en 1024 px y se mide el alfa.
  const S = 1024, c = canvas2d(S, S), g = c.getContext('2d');
  const [a, b, cc, d, ee, f] = e.matrix || [1, 0, 0, 1, 0, 0];
  const sc = S / Math.max(e.box[2], e.box[3]) * 0.9;
  g.setTransform(sc, 0, 0, sc, -e.box[0] * sc + S * 0.05, -e.box[1] * sc + S * 0.05); g.transform(a, b, cc, d, ee, f);
  g.fillStyle = '#000'; paths.forEach(p => g.fill(p, 'evenodd'));
  const px = g.getImageData(0, 0, S, S).data;
  let x0 = S, y0 = S, x1 = 0, y1 = 0;
  for (let y = 0; y < S; y += 2) for (let x = 0; x < S; x += 2) if (px[(y * S + x) * 4 + 3] > 8) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  const toSvg = v => v / sc;
  const shape = { paths, matrix: [a, b, cc, d, ee, f], box: [e.box[0] - S * 0.05 / sc + toSvg(x0), e.box[1] - S * 0.05 / sc + toSvg(y0), toSvg(x1 - x0), toSvg(y1 - y0)] };
  emblemCache.set(id, shape);
  return shape;
}
// Dibuja el emblema centrado en (x,y) con alto `size` (px del canvas destino).
export function drawEmblem(g, emblems, id, x, y, size, color) {
  if (id === 'star') { starPath(g, x, y, size / 2, size / 2 * 0.382, -90); g.fillStyle = css(color); g.fill(); return; }
  const s = emblemShape(emblems, id), k = size / Math.max(s.box[2], s.box[3]);
  g.save(); g.translate(x - (s.box[0] + s.box[2] / 2) * k, y - (s.box[1] + s.box[3] / 2) * k); g.scale(k, k);
  g.transform(...s.matrix); g.fillStyle = css(color); s.paths.forEach(p => g.fill(p, 'evenodd')); g.restore();
}
export function starPath(g, x, y, R, r, rotDeg = -90) {
  g.beginPath();
  for (let i = 0; i < 10; i++) {
    const a = (rotDeg + i * 36) * Math.PI / 180, rad = i % 2 ? r : R;
    g[i ? 'lineTo' : 'moveTo'](x + Math.cos(a) * rad, y + Math.sin(a) * rad);
  }
  g.closePath();
}

// ---------------------------------------------------------------- texturas generadas
// Bandera: campo + emblemas, o una imagen de bandera (assets) como campo.
export function flagCanvas(spec, ctx) {
  const W = 1024, H = Math.round(W / (spec.ratio || 2)), c = canvas2d(W, H), g = c.getContext('2d');
  const C = v => css(ctx.color ? ctx.color(v) : v); // admite @paleta en todos los colores de la tela
  if (spec.image) g.drawImage(ctx.images[spec.image], 0, 0, W, H);
  else {
    const stripes = spec.stripes;
    if (stripes && stripes.length) {
      const vertical = spec.stripesDir === 'vertical';
      stripes.forEach((col, i) => { g.fillStyle = C(col); if (vertical) g.fillRect(i * W / stripes.length, 0, W / stripes.length + 1, H); else g.fillRect(0, i * H / stripes.length, W, H / stripes.length + 1); });
    } else { g.fillStyle = C(spec.field || '@red'); g.fillRect(0, 0, W, H); }
    // cantón (rectángulo arriba a la izquierda) con grilla de estrellas opcional: banderas tipo EE. UU., Chile, Liberia
    const k = spec.canton;
    if (k) {
      const cw = (k.w ?? 0.4) * W, ch = (k.h ?? 0.54) * H; g.fillStyle = C(k.color || '#3c3b6e'); g.fillRect(0, 0, cw, ch);
      const st = k.stars;
      if (st) for (let r = 0; r < (st.rows ?? 9); r++) {
        const odd = st.stagger && r % 2 === 1, cols = (st.cols ?? 6) - (odd ? 1 : 0);
        for (let i = 0; i < cols; i++) {
          const x = (i + (odd ? 1 : 0.5)) * cw / (st.cols ?? 6), y = (r + 0.5) * ch / (st.rows ?? 9);
          drawEmblem(g, ctx.emblems, st.id || 'star', x, y, (st.size ?? 0.06) * H, C(st.color || '#ffffff'));
        }
      }
    }
    for (const e of spec.emblems || []) drawEmblem(g, ctx.emblems, e.id, e.x * W, e.y * H, e.size * H, C(e.color || '@gold'));
  }
  // textura de tela: hilos finos + leve variación
  const id = g.getImageData(0, 0, W, H), d = id.data;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = (y * W + x) * 4, n = (rand(7, x * 7 + y * 131) - 0.5) * 10 + ((x % 3 === 0) ? -3 : 0) + ((y % 3 === 0) ? -3 : 0);
    d[i] = Math.max(0, Math.min(255, d[i] + n)); d[i + 1] = Math.max(0, Math.min(255, d[i + 1] + n)); d[i + 2] = Math.max(0, Math.min(255, d[i + 2] + n));
  }
  g.putImageData(id, 0, 0);
  return c;
}

// Estrella biselada (caras claras y oscuras alternas), estilo insignia.
export function starCanvas(spec) {
  const S = 1024, c = canvas2d(S, S), g = c.getContext('2d'), R = S * 0.48, r = R * (spec.inner ?? 0.382);
  const light = css(spec.light || spec.color || '#d42a1f'), dark = css(spec.dark || '#8e130e');
  for (let i = 0; i < 10; i++) {
    const a0 = (-90 + i * 36) * Math.PI / 180, a1 = (-90 + (i + 1) * 36) * Math.PI / 180;
    const p0 = i % 2 ? r : R, p1 = (i + 1) % 2 ? r : R;
    g.beginPath(); g.moveTo(S / 2, S / 2); g.lineTo(S / 2 + Math.cos(a0) * p0, S / 2 + Math.sin(a0) * p0); g.lineTo(S / 2 + Math.cos(a1) * p1, S / 2 + Math.sin(a1) * p1); g.closePath();
    g.fillStyle = i % 2 ? dark : light; g.fill();
  }
  if (spec.stroke) { starPath(g, S / 2, S / 2, R, r); g.lineWidth = S * (spec.strokeWidth ?? 0.012); g.strokeStyle = css(spec.stroke); g.stroke(); }
  return c;
}

// Silueta de avión (vista inferior), para escuadrillas lejanas sin imagen.
export function planeCanvas(spec) {
  const W = 512, H = 256, c = canvas2d(W, H), g = c.getContext('2d');
  g.fillStyle = css(spec.color || '#1a1512');
  g.beginPath(); g.ellipse(W * 0.5, H * 0.5, W * 0.36, H * 0.05, 0, 0, Math.PI * 2); g.fill(); // fuselaje
  g.beginPath(); g.moveTo(W * 0.40, H * 0.47); g.lineTo(W * 0.47, H * 0.04); g.lineTo(W * 0.55, H * 0.04); g.lineTo(W * 0.56, H * 0.47);
  g.lineTo(W * 0.56, H * 0.53); g.lineTo(W * 0.55, H * 0.96); g.lineTo(W * 0.47, H * 0.96); g.lineTo(W * 0.40, H * 0.53); g.closePath(); g.fill(); // alas
  g.beginPath(); g.moveTo(W * 0.15, H * 0.48); g.lineTo(W * 0.19, H * 0.28); g.lineTo(W * 0.23, H * 0.28); g.lineTo(W * 0.24, H * 0.72); g.lineTo(W * 0.19, H * 0.72); g.lineTo(W * 0.15, H * 0.52); g.closePath(); g.fill(); // cola
  [0.25, 0.75].forEach(v => { g.beginPath(); g.ellipse(W * 0.53, H * v, W * 0.05, H * 0.035, 0, 0, Math.PI * 2); g.fill(); }); // motores
  return c;
}

// Texto con fuente cargada; devuelve canvas ajustado al texto.
export function textCanvas(spec) {
  const size = spec.px || 160, font = `${spec.weight || 700} ${size}px ${spec.font || 'SovereignDisplay'}`;
  const m = canvas2d(4, 4).getContext('2d'); m.font = font;
  const lines = String(spec.text || '').split('\n');
  const ls = (spec.letterSpacing || 0) * size;
  const widths = lines.map(l => m.measureText(l).width + ls * Math.max(0, l.length - 1));
  const pad = size * 0.25 + (spec.strokeWidth || 0) * size, lh = size * (spec.lineHeight || 1.05);
  const c = canvas2d(Math.max(...widths) + pad * 2, lh * lines.length + pad * 2), g = c.getContext('2d');
  g.font = font; g.textBaseline = 'middle';
  lines.forEach((l, i) => {
    let x = spec.align === 'left' ? pad : spec.align === 'right' ? c.width - pad - widths[i] : (c.width - widths[i]) / 2;
    const startX = x, y = pad + lh * (i + 0.5);
    for (const ch of ls ? [...l] : [l]) {
      if (spec.shadow) { g.fillStyle = css(spec.shadow); g.fillText(ch, x + size * 0.04, y + size * 0.05); }
      if (spec.strokeWidth) { g.lineWidth = spec.strokeWidth * size; g.strokeStyle = css(spec.stroke || '#000'); g.lineJoin = 'round'; g.strokeText(ch, x, y); }
      g.fillStyle = css(spec.color || '#fff'); g.fillText(ch, x, y);
      x += ls ? g.measureText(ch).width + ls : 0;
    }
    // Optional word highlight for timed lyrics. Repaint the same glyphs through
    // a measured clip, preserving the ordinary text path when absent.
    if (spec.highlight && !ls) {
      const chars = [...l], lineStart = lines.slice(0, i).reduce((n, line) => n + [...line].length + 1, 0);
      const from = Math.max(0, spec.highlight.offset - lineStart);
      const to = Math.min(chars.length, spec.highlight.offset + spec.highlight.length - lineStart);
      if (to > from) {
        const left = m.measureText(chars.slice(0, from).join('')).width;
        const right = m.measureText(chars.slice(0, to).join('')).width;
        g.save(); g.beginPath(); g.rect(startX + left, 0, Math.max(0, right - left), c.height); g.clip();
        g.fillStyle = css(spec.highlight.color || '#ffd54a'); g.fillText(l, startX, y); g.restore();
      }
    }
  });
  return c;
}

// Cartel impreso: capas de imagen en un recuadro, márgenes de papel, emblemas y titular.
export function posterCanvas(spec, ctx) {
  const W = spec.width || 1100, H = spec.height || 1500, c = canvas2d(W, H), g = c.getContext('2d');
  g.fillStyle = css(spec.paper || '#efe6d2'); g.fillRect(0, 0, W, H);
  const [fx, fy, fw, fh] = (spec.frame || [0.06, 0.05, 0.88, 0.74]).map((v, i) => v * (i % 2 ? H : W));
  g.save(); g.beginPath(); g.rect(fx, fy, fw, fh); g.clip();
  for (const L of spec.layers || []) {
    const img = ctx.images[L.image]; if (!img) continue;
    const s = Math.max(fw / img.width, fh / img.height) * (L.scale || 1);
    const w = img.width * s, h = img.height * s;
    g.globalAlpha = L.opacity ?? 1;
    g.drawImage(img, fx + (fw - w) * (L.ax ?? 0.5) + (L.dx || 0) * fw, fy + (fh - h) * (L.ay ?? 0.5) + (L.dy || 0) * fh, w, h);
  }
  g.globalAlpha = 1;
  for (const e of spec.emblems || []) drawEmblem(g, ctx.emblems, e.id, fx + e.x * fw, fy + e.y * fh, e.size * fh, e.color || '#c8201c');
  g.restore();
  if (spec.headline) {
    const t = textCanvas({ ...spec.headline, px: (spec.headline.size || 0.09) * H });
    const maxW = W * 0.9, k = Math.min(1, maxW / t.width);
    const cy = (spec.headline.y ?? 0.89) * H;
    g.save(); g.translate(W / 2, cy); g.rotate((spec.headline.rot || 0) * Math.PI / 180); g.drawImage(t, -t.width * k / 2, -t.height * k / 2, t.width * k, t.height * k); g.restore();
  }
  // papel envejecido
  const id = g.getImageData(0, 0, W, H), d = id.data, age = spec.age ?? 0.5;
  for (let i = 0, p = 0; i < d.length; i += 4, p++) {
    const x = p % W, y = (p / W) | 0, n = (rand(3, p) - 0.5) * 18 * age;
    const edge = Math.min(x, y, W - 1 - x, H - 1 - y) / Math.min(W, H), dark = edge < 0.03 ? (0.03 - edge) * 900 * age : 0;
    d[i] = Math.max(0, d[i] + n - dark); d[i + 1] = Math.max(0, d[i + 1] + n - dark * 1.1); d[i + 2] = Math.max(0, d[i + 2] + n - dark * 1.3);
  }
  g.putImageData(id, 0, 0);
  return c;
}

export const resolveColor = (palette, c) => (typeof c === 'string' && c.startsWith('@') ? (palette[c.slice(1)] ?? '#ff00ff') : c);
export const toRGBA = (palette, c, a) => rgba(resolveColor(palette, c), a);

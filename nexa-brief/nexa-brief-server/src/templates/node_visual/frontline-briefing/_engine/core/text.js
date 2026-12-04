// Frontline · texto: bloques en canvas (etiquetas, rótulos 2D, subtítulos) y títulos 3D extruidos.
import * as THREE from '../vendor/three.module.js';
import { grungeCanvas } from './assets.js';

// Mide y dibuja líneas de texto en un canvas nuevo. spec.lines: [{text, font, size, color, italic, tracking, stroke, strokeColor, shadow}]
export function textCanvas(assets, spec, scale = 2) {
  const lines = (spec.lines || [spec]).map(l => ({ font: 'display', size: 64, color: '#ffffff', tracking: 0, ...l, text: String(l.text ?? '') }));
  const meas = document.createElement('canvas').getContext('2d');
  const gap = spec.gap ?? 0.12;
  const pad = spec.pad ?? [0, 0];
  let W = 0, H = 0;
  const m = lines.map(l => {
    meas.font = assets.css(l.font, l.size * scale, { italic: l.italic });
    const tr = (l.tracking || 0) * l.size * scale;
    const w = [...l.text].reduce((s, ch) => s + meas.measureText(ch).width + tr, -tr);
    const h = l.size * scale * (l.lineHeight ?? 1.0);
    W = Math.max(W, w); H += h; return { w: Math.max(0, w), h, tr };
  });
  H += Math.max(0, lines.length - 1) * gap * lines[0].size * scale;
  const px = pad[0] * scale, py = pad[1] * scale, blur = Math.max(0, ...lines.map(l => (l.shadow ? (l.shadow.blur ?? 12) + Math.abs(l.shadow.y ?? 4) : 0))) * scale;
  const strokeMax = Math.max(0, ...lines.map(l => (l.stroke || 0))) * scale;
  const c = document.createElement('canvas');
  c.width = Math.ceil(W + px * 2 + blur * 2 + strokeMax * 2 + 4); c.height = Math.ceil(H + py * 2 + blur * 2 + strokeMax * 2 + 4);
  const g = c.getContext('2d');
  if (spec.bg) { g.fillStyle = spec.bg; roundRect(g, blur, blur, c.width - blur * 2, c.height - blur * 2, (spec.radius || 0) * scale); g.fill(); }
  let y = py + blur + strokeMax + 2;
  const align = spec.align || 'center';
  lines.forEach((l, i) => {
    const mm = m[i]; g.font = assets.css(l.font, l.size * scale, { italic: l.italic }); g.textBaseline = 'alphabetic';
    let x = align === 'left' ? px + blur + strokeMax + 2 : align === 'right' ? c.width - px - blur - strokeMax - 2 - mm.w : (c.width - mm.w) / 2;
    const base = y + mm.h * 0.8;
    const drawRun = fn => { let xx = x; for (const ch of l.text) { fn(ch, xx, base); xx += g.measureText(ch).width + mm.tr; } };
    if (l.shadow) { g.save(); g.shadowColor = l.shadow.color || 'rgba(0,0,0,0.8)'; g.shadowBlur = (l.shadow.blur ?? 12) * scale; g.shadowOffsetX = (l.shadow.x ?? 0) * scale; g.shadowOffsetY = (l.shadow.y ?? 4) * scale; g.fillStyle = l.color; drawRun((ch, xx, yy) => g.fillText(ch, xx, yy)); g.restore(); }
    if (l.stroke) { g.lineWidth = l.stroke * scale * 2; g.lineJoin = 'round'; g.strokeStyle = l.strokeColor || '#000'; drawRun((ch, xx, yy) => g.strokeText(ch, xx, yy)); }
    g.fillStyle = l.color; drawRun((ch, xx, yy) => g.fillText(ch, xx, yy));
    y += mm.h + gap * lines[0].size * scale;
  });
  if (spec.distress) distress(g, c.width, c.height, spec.distress, spec.seed ?? 5);
  return { canvas: c, w: c.width / scale, h: c.height / scale };
}

export function distress(g, w, h, amount = 0.5, seed = 5) {
  const gr = grungeCanvas(512, seed, 1);
  g.save(); g.globalCompositeOperation = 'destination-out'; g.globalAlpha = Math.min(1, amount);
  const p = g.createPattern(invert(gr), 'repeat'); g.fillStyle = p; g.fillRect(0, 0, w, h); g.restore();
}
const invCache = new WeakMap();
function invert(c) {
  if (invCache.has(c)) return invCache.get(c);
  const o = document.createElement('canvas'); o.width = c.width; o.height = c.height; const g = o.getContext('2d');
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height); const a = d.data;
  for (let i = 0; i < a.length; i += 4) { const v = 255 - a[i]; a[i] = a[i + 1] = a[i + 2] = 0; a[i + 3] = v > 40 ? Math.min(255, v * 1.6) : 0; }
  g.putImageData(d, 0, 0); invCache.set(c, o); return o;
}
export function roundRect(g, x, y, w, h, r) { g.beginPath(); if (!r) { g.rect(x, y, w, h); return; } g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }

// Geometría de título 3D: extruida, centrada en X, base en Y=0, cara frontal hacia +Z.
const geoCache = new Map();
export function text3DGeometry(font, text, { size = 1, depth = 0.2, curve = 5, bevel = 0, tracking = 0, italic = 0, align = 'center' } = {}) {
  const key = [font.data.familyName, text, size, depth, curve, bevel, tracking, italic, align].join('|');
  if (geoCache.has(key)) return geoCache.get(key);
  let shapes = [];
  if (tracking) {
    let x = 0; const scale = size / font.data.resolution;
    for (const ch of text) {
      const sh = font.generateShapes(ch, size); const m = new THREE.Matrix3().makeTranslation(x, 0);
      for (const s of sh) { s.getPoints(); shapes.push(translateShape(s, x)); }
      const gl = font.data.glyphs[ch] || font.data.glyphs['?']; x += (gl ? gl.ha * scale : size * 0.5) + tracking * size; void m;
    }
  } else shapes = font.generateShapes(text, size);
  const g = new THREE.ExtrudeGeometry(shapes, { depth, curveSegments: curve, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel * 0.6, bevelSegments: 1 });
  g.computeBoundingBox(); const bb = g.boundingBox;
  const dx = align === 'left' ? -bb.min.x : align === 'right' ? -bb.max.x : -(bb.min.x + bb.max.x) / 2;
  g.translate(dx, 0, -depth);
  if (italic) g.applyMatrix4(new THREE.Matrix4().makeShear(0, 0, Math.tan(italic * Math.PI / 180), 0, 0, 0));
  g.computeBoundingBox(); g.userData = { width: bb.max.x - bb.min.x, height: bb.max.y - Math.min(0, bb.min.y), capHeight: bb.max.y };
  geoCache.set(key, g); return g;
}
function translateShape(s, x) {
  const t = new THREE.Shape(s.getPoints(8).map(p => new THREE.Vector2(p.x + x, p.y)));
  t.holes = s.holes.map(h => new THREE.Path(h.getPoints(8).map(p => new THREE.Vector2(p.x + x, p.y))));
  return t;
}

// Sovereign · tablero-mapa: territorios agrupados (países actuales de Natural Earth), relieve, cuadrícula,
// flechas que crecen y fichas de pie que pueden romperse. Plano inclinado por homografía (4 esquinas).
import { mul, squareToQuad, apply, spriteMatrix } from '../core/mat.js';
import { sampleKeys, clamp, ease, rand } from '../core/math.js';
import { canvas2d, css } from '../core/assets.js';
import { FS_IMAGE, imageUniforms } from './basic.js';
import { particles } from './fx.js';

const loadScript = src => new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => no(new Error('No se pudo cargar ' + src)); document.head.append(s); });
export async function ensureGeo(engineBase) {
  if (!window.d3?.geoPath) { await loadScript(new URL('vendor/d3-array.min.js', engineBase)); await loadScript(new URL('vendor/d3-geo.min.js', engineBase)); }
  if (!window.topojson) await loadScript(new URL('vendor/topojson-client.min.js', engineBase));
  if (!window.KIT_WORLD_50m) await loadScript(new URL('vendor/countries-50m.js', engineBase));
}

function drawBase(R, L, W, H) {
  const d3 = window.d3, world = window.KIT_WORLD_50m;
  const feats = window.topojson.feature(world, world.objects.countries).features;
  const [[lon0, lat0], [lon1, lat1]] = L.bbox || [[-12, 34], [62, 66]];
  const proj = (L.projection === 'mercator' ? d3.geoMercator() : d3.geoConicConformal().parallels([40, 60]).rotate([-(lon0 + lon1) / 2, 0]));
  if (L.angle) proj.angle(L.angle);
  const edge = []; for (let i = 0; i <= 8; i++) { const f = i / 8; edge.push([lon0 + (lon1 - lon0) * f, lat0], [lon0 + (lon1 - lon0) * f, lat1], [lon0, lat0 + (lat1 - lat0) * f], [lon1, lat0 + (lat1 - lat0) * f]); }
  proj.fitExtent([[0, 0], [W, H]], { type: 'MultiPoint', coordinates: edge }); // puntos del borde: evita el anillo invertido
  const c = canvas2d(W, H), g = c.getContext('2d'), path = d3.geoPath(proj, g);
  g.fillStyle = css(R.color(L.sea || '#0c0d10')); g.fillRect(0, 0, W, H);
  const byName = new Map(feats.map(f => [f.properties.name, f]));
  const groups = L.groups || [];
  const groupOf = new Map(); groups.forEach(gp => gp.countries.forEach(n => groupOf.set(n, gp)));
  const ext = (L.extrude ?? 0.012) * H;
  // tierra neutral
  for (const f of feats) if (!groupOf.has(f.properties.name)) {
    g.save(); g.translate(0, ext * 0.6); g.beginPath(); path(f); g.fillStyle = css(R.color(L.landShadow || '#1b1a18')); g.fill(); g.restore();
    g.beginPath(); path(f); g.fillStyle = css(R.color(L.land || '#3a3733')); g.fill();
  }
  // grupos: relieve (sombra desplazada) + relleno + cuadrícula opcional
  for (const gp of groups) {
    const fs = gp.countries.map(n => byName.get(n)).filter(Boolean);
    const shape = () => { g.beginPath(); fs.forEach(f => path(f)); };
    g.save(); g.translate(0, ext); shape(); g.fillStyle = css(R.color(gp.side || '#160a08')); g.fill(); g.restore();
    shape(); g.fillStyle = css(R.color(gp.color || '@red')); g.fill();
    if (gp.grid) {
      g.save(); shape(); g.clip(); g.strokeStyle = css(R.color(gp.grid.color || '#d9d2c4')); g.globalAlpha = gp.grid.alpha ?? 0.6; g.lineWidth = gp.grid.width ?? 2;
      const s = (gp.grid.size ?? 0.035) * W;
      for (let x = 0; x < W; x += s) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }
      for (let y = 0; y < H; y += s * 0.9) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
      g.restore();
    }
    if (gp.highlight) { g.save(); g.translate(0, -ext * 0.25); shape(); g.strokeStyle = css(R.color(gp.highlight)); g.globalAlpha = 0.5; g.lineWidth = 3; g.stroke(); g.restore(); }
  }
  // fronteras
  g.strokeStyle = css(R.color(L.border || '#0a0908')); g.lineWidth = L.borderWidth ?? 2; g.globalAlpha = 0.8;
  g.beginPath(); path(window.topojson.mesh(world, world.objects.countries, (a, b) => a !== b)); g.stroke(); g.globalAlpha = 1;
  return { canvas: c, proj };
}

function arrowPoints(proj, pts) { return pts.map(p => proj(p)); }
function drawArrow(g, pts, p, A, H, R) {
  if (p <= 0) return;
  // longitud acumulada y recorte por progreso
  const seg = []; let total = 0;
  for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); seg.push(d); total += d; }
  let left = total * p; const out = [pts[0]];
  for (let i = 1; i < pts.length && left > 0; i++) {
    const d = seg[i - 1], k = Math.min(1, left / d);
    out.push([pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * k, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * k]); left -= d;
  }
  const w = (A.width ?? 0.022) * H, tip = out[out.length - 1], prev = out[Math.max(0, out.length - 2)];
  const ang = Math.atan2(tip[1] - prev[1], tip[0] - prev[0]), head = w * (A.head ?? 2.4);
  const base = [tip[0] - Math.cos(ang) * head, tip[1] - Math.sin(ang) * head];
  const body = out.slice(0, -1).concat([base]);
  const strokeBody = (col, lw, dy = 0) => { g.beginPath(); body.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](q[0], q[1] + dy)); g.strokeStyle = col; g.lineWidth = lw; g.lineCap = 'butt'; g.lineJoin = 'round'; g.stroke(); };
  const headPath = (dy = 0, grow = 0) => { g.beginPath(); g.moveTo(tip[0] + Math.cos(ang) * grow, tip[1] + Math.sin(ang) * grow + dy); g.lineTo(base[0] + Math.cos(ang + Math.PI / 2) * (head * 0.75 + grow), base[1] + Math.sin(ang + Math.PI / 2) * (head * 0.75 + grow) + dy); g.lineTo(base[0] - Math.cos(ang + Math.PI / 2) * (head * 0.75 + grow), base[1] - Math.sin(ang + Math.PI / 2) * (head * 0.75 + grow) + dy); g.closePath(); };
  const sh = w * 0.5, dark = css(R.color(A.side || '#5a0b07')), fill = css(R.color(A.color || '@red'));
  strokeBody('rgba(0,0,0,.45)', w * 1.25, sh * 1.6); headPath(sh * 1.6, w * 0.15); g.fillStyle = 'rgba(0,0,0,.45)'; g.fill();
  strokeBody(dark, w, sh); headPath(sh); g.fillStyle = dark; g.fill();
  strokeBody(fill, w, 0); headPath(0); g.fillStyle = fill; g.fill();
}

export const mapboard = {
  async prepare(R, L) {
    await ensureGeo(R.engineBase);
    const W = L.texW ?? 2048, H = L.texH ?? 1024;
    const base = drawBase(R, L, W, H);
    const live = canvas2d(W, H);
    const tokens = (L.tokens || []).map(t => { const img = R.images[t.asset]; if (!img) throw new Error(`Ficha sin medio «${t.asset}»`); return { ...t, tex: R.tex(t.asset), ar: img.width / img.height, px: base.proj(t.at) }; });
    const arrows = (L.arrows || []).map(a => ({ ...a, pts: arrowPoints(base.proj, a.path) }));
    const st = { W, H, base, live, tex: R.gl.texture(base.canvas), tokens, arrows, lastKey: null };
    return st;
  },
  draw(R, L, st, f) {
    const g = R.gl;
    // flechas: redibujar solo si cambia su progreso
    const progress = st.arrows.map(a => ease(a.ease || 'inOutCubic', clamp((f.t - (a.t0 ?? 0)) / Math.max(0.01, (a.t1 ?? 1) - (a.t0 ?? 0)))));
    const key = progress.map(p => p.toFixed(3)).join(',');
    if (key !== st.lastKey) {
      const c = st.live.getContext('2d'); c.drawImage(st.base.canvas, 0, 0);
      st.arrows.forEach((a, i) => drawArrow(c, a.pts, progress[i], a, st.H, R));
      g.update(st.tex, st.live, true); st.lastKey = key; // con mipmaps: si no, al alejar la cámara las flechas desaparecen
    }
    const corners = L.cornerKeys ? sampleKeys(L.cornerKeys, f.t).c : (L.corners || [[-10, -1], [10, -1], [14, 6], [-14, 6]]);
    const Hm = squareToQuad(corners);
    g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, Hm), ...imageUniforms(R, { bias: L.bias ?? 0.3 }, f, st.tex) }); g.draw();
    // fichas de pie sobre el tablero (orden de atrás hacia delante)
    const scaleAt = (u, v) => { const a = apply(Hm, u, v), b = apply(Hm, u + 0.01, v); return Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.01; };
    const ref = scaleAt(0.5, 0.5);
    const items = st.tokens.map(t => { const u = t.px[0] / st.W, v = t.px[1] / st.H; return { t, u, v, pos: apply(Hm, u, v), s: scaleAt(u, v) / ref }; }).sort((a, b) => a.v - b.v);
    for (const it of items) {
      const t = it.t, h = (t.height ?? 2) * it.s, w = h * t.ar;
      const brk = t.break, bp = brk ? clamp((f.t - brk.at) / (brk.dur ?? 0.8)) : 0;
      const rise = t.rise ? ease('outCubic', clamp((f.t - (t.rise.at ?? 0)) / (t.rise.dur ?? 0.6))) : 1;
      if (rise <= 0 || bp >= 1) continue;
      const fl = { ...f, opacity: f.opacity * rise, k: { reveal: 1 - bp } };
      const Ln = { ink: brk && bp > 0 ? { color: '#000000', keep: true, rough: 7, dir: [0.3, -1] } : null };
      g.use(g.program('image', FS_IMAGE), { u_m: mul(f.M, spriteMatrix(it.pos[0] + (t.dx || 0), it.pos[1] + (t.dy || 0) + (1 - rise) * h * 0.3, w, h, t.rot || 0, 0.5, t.anchorY ?? 0.92)), ...imageUniforms(R, Ln, fl, t.tex) });
      g.draw();
      if (brk && bp > 0) particles.draw(R, { preset: 'debris', at: brk.at, count: 70, origin: [it.pos[0], it.pos[1] - h * 0.5], speed: 3.5, cone: 2.6, gravity: 7, size: 0.07, color: brk.color || '#c9a25a', color2: '#5a4320', alpha: 1, seed: 9 }, null, f);
    }
  },
};

/* Stencil engine — kit: pure drawing helpers (SVG strings).
   Everything here is a pure function of its arguments: no time, no state. */
(function (root) {
  "use strict";
  const K = {};

  // ---------- math ----------
  K.clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
  K.seg = (t, a, b) => (b === a ? (t >= b ? 1 : 0) : K.clamp((t - a) / (b - a)));
  K.lerp = (a, b, p) => a + (b - a) * p;
  K.mixPt = (a, b, p) => [K.lerp(a[0], b[0], p), K.lerp(a[1], b[1], p)];
  K.rad = (d) => (d * Math.PI) / 180;
  K.f = (n) => (Math.round(n * 100) / 100).toString();

  // Una fracción de escala o progreso puede mover cientos de píxeles.
  K.scalar = (n) => (Math.round(n * 1e6) / 1e6).toString();

  K.ease = {
    linear: (p) => p,
    in: (p) => p * p * p,
    out: (p) => 1 - Math.pow(1 - p, 3),
    inOut: (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
    inQuad: (p) => p * p,
    outQuad: (p) => 1 - (1 - p) * (1 - p),
    inOutQuad: (p) => (p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2),
    outExpo: (p) => (p >= 1 ? 1 : 1 - Math.pow(2, -10 * p)),
    inExpo: (p) => (p <= 0 ? 0 : Math.pow(2, 10 * p - 10)),
    inOutExpo: (p) =>
      p <= 0 ? 0 : p >= 1 ? 1 : p < 0.5 ? Math.pow(2, 20 * p - 10) / 2 : (2 - Math.pow(2, -20 * p + 10)) / 2,
    outBack: (p) => {
      const c1 = 1.70158, c3 = c1 + 1;
      return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2);
    },
  };
  K.ez = (name) => K.ease[name] || K.ease.inOut;

  /** Keyframe track: [[t, value], ...] with optional easing per segment ([t, v, "ease"]). */
  K.track = (keys, t) => {
    if (!keys || !keys.length) return 0;
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 1; i < keys.length; i++) {
      const a = keys[i - 1], b = keys[i];
      if (t <= b[0]) {
        const p = K.ez(b[2] || "inOut")(K.seg(t, a[0], b[0]));
        if (Array.isArray(a[1])) return a[1].map((v, j) => K.lerp(v, b[1][j], p));
        return K.lerp(a[1], b[1], p);
      }
    }
    return keys[keys.length - 1][1];
  };

  /** Deterministic PRNG (mulberry32). */
  K.rng = (seed) => {
    let a = (seed >>> 0) || 1;
    return () => {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };

  // ---------- svg primitives ----------
  K.attrs = (o) =>
    Object.keys(o || {})
      .filter((k) => o[k] !== undefined && o[k] !== null && o[k] !== false)
      .map((k) => {
        const value = o[k];
        const format = k === "opacity" ? K.scalar : K.f;
        return `${k}="${typeof value === "number" ? format(value) : value}"`;
      })
      .join(" ");
  K.pts = (arr) => arr.map((p) => K.f(p[0]) + "," + K.f(p[1])).join(" ");
  K.poly = (pts, fill, extra) => `<polygon points="${K.pts(pts)}" fill="${fill}" ${K.attrs(extra)}/>`;
  K.rect = (x, y, w, h, fill, extra) =>
    `<rect ${K.attrs({ x, y, width: Math.max(0, w), height: Math.max(0, h), fill })} ${K.attrs(extra)}/>`;
  K.circle = (cx, cy, r, fill, extra) => `<circle ${K.attrs({ cx, cy, r: Math.max(0, r), fill })} ${K.attrs(extra)}/>`;
  K.ellipse = (cx, cy, rx, ry, fill, extra) =>
    `<ellipse ${K.attrs({ cx, cy, rx: Math.max(0, rx), ry: Math.max(0, ry), fill })} ${K.attrs(extra)}/>`;
  K.path = (d, fill, extra) => `<path d="${d}" fill="${fill}" ${K.attrs(extra)}/>`;
  K.line = (x1, y1, x2, y2, stroke, w, extra) =>
    `<line ${K.attrs({ x1, y1, x2, y2, stroke, "stroke-width": w, "stroke-linecap": "round" })} ${K.attrs(extra)}/>`;
  K.g = (inner, transform, extra) =>
    `<g${transform ? ` transform="${transform}"` : ""} ${K.attrs(extra)}>${inner}</g>`;
  K.tf = (x, y, s = 1, r = 0, sx) =>
    `translate(${K.f(x)} ${K.f(y)})` + (r ? ` rotate(${K.f(r)})` : "") +
    (sx !== undefined ? ` scale(${K.scalar(sx)} ${K.scalar(s)})` : s !== 1 ? ` scale(${K.scalar(s)})` : "");
  K.esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  /** Shape from the shared library (shapes.json → paths): drawn in its own box, placed at (x,y) by anchor. */
  K.shape = (lib, name, x, y, h, fill, o = {}) => {
    const s = lib.paths[name];
    if (!s) return "";
    const sc = h / s.box[1];
    const ax = (o.anchor || s.anchor || [0.5, 1])[0] * s.box[0];
    const ay = (o.anchor || s.anchor || [0.5, 1])[1] * s.box[1];
    const flip = o.flip ? -1 : 1;
    const inner = (s.d ? `<path d="${s.d}" fill="${fill}"/>` : "") +
      (s.cut ? `<path d="${s.cut}" fill="${o.cutFill || "none"}"/>` : "") +
      (s.line ? `<path d="${s.line}" fill="none" stroke="${o.lineFill || fill}" stroke-width="${s.lineWidth || 2}" stroke-linecap="round"/>` : "");
    return K.g(inner, `translate(${K.f(x)} ${K.f(y)}) rotate(${K.f(o.rot || 0)}) scale(${K.scalar(sc * flip)} ${K.scalar(sc)}) translate(${K.f(-ax)} ${K.f(-ay)})`, { opacity: o.opacity });
  };

  /**
   * Silueta PNG de la biblioteca (resources/siluetas): negro con alfa, pintada con UN color del tema.
   * item: entrada de catalogo.json (aspect, anchor). (x, y) = punto de anclaje; h = alto de la imagen en px
   * (o.w = ancho en px, manda sobre h). o: { uid, flip, rot, opacity, anchor }.
   * El alfa de la imagen hace de máscara (mask-type:alpha), así el color sale siempre de la paleta.
   */
  K.silBox = (item, x, y, h, o = {}) => {
    const w = o.w ? o.w : h * item.aspect;
    const hh = o.w ? o.w / item.aspect : h;
    const an = o.anchor || item.anchor || [0.5, 0.5];
    return { x: x - an[0] * w, y: y - an[1] * hh, w, h: hh, ax: an[0] * w, ay: an[1] * hh };
  };
  K.sil = (item, url, x, y, h, fill, o = {}) => {
    const b = K.silBox(item, x, y, h, o);
    const box = `x="${K.f(-b.ax)}" y="${K.f(-b.ay)}" width="${K.f(b.w)}" height="${K.f(b.h)}"`;
    const inner =
      `<mask id="${o.uid}" style="mask-type:alpha" maskUnits="userSpaceOnUse" ${box}>` +
      `<image href="${url}" ${box} preserveAspectRatio="none"/></mask>` +
      `<rect ${box} fill="${fill}" mask="url(#${o.uid})"/>`;
    const tf = `translate(${K.f(x)} ${K.f(y)})` + (o.rot ? ` rotate(${K.f(o.rot)})` : "") + (o.flip ? " scale(-1 1)" : "");
    return K.g(inner, tf, { opacity: o.opacity });
  };

  /** Polygon (normalized 0..1 points) scaled to a box. */
  K.boxPoly = (pts, x, y, w, h) => pts.map((p) => [x + p[0] * w, y + p[1] * h]);

  // ---------- emblems ----------
  K.starPts = (cx, cy, R, r, rot = -90, n = 5) => {
    const out = [];
    for (let i = 0; i < n * 2; i++) {
      const a = K.rad(rot + (i * 180) / n);
      const rr = i % 2 ? (r === undefined ? R * 0.382 : r) : R;
      out.push([cx + Math.cos(a) * rr, cy + Math.sin(a) * rr]);
    }
    return out;
  };
  K.star = (cx, cy, R, fill, rot = -90, inner) => K.poly(K.starPts(cx, cy, R, inner, rot), fill);

  /** Generic glyphs for emblems; all drawn in a unit circle of radius r. */
  K.glyph = (name, cx, cy, r, fill, bg) => {
    switch (name) {
      case "star":
        return K.star(cx, cy, r, fill);
      case "chevrons": {
        let s = "";
        for (let i = 0; i < 3; i++) {
          const y = cy - r * 0.55 + i * r * 0.42;
          s += K.poly([[cx - r * 0.72, y], [cx, y + r * 0.42], [cx + r * 0.72, y], [cx + r * 0.72, y + r * 0.24], [cx, y + r * 0.66], [cx - r * 0.72, y + r * 0.24]], fill);
        }
        return s;
      }
      case "arrow":
        return K.poly([[cx, cy - r * 0.85], [cx + r * 0.62, cy - r * 0.05], [cx + r * 0.22, cy - r * 0.05], [cx + r * 0.22, cy + r * 0.8], [cx - r * 0.22, cy + r * 0.8], [cx - r * 0.22, cy - r * 0.05], [cx - r * 0.62, cy - r * 0.05]], fill);
      case "sun": {
        let s = K.circle(cx, cy, r * 0.36, fill);
        for (let i = 0; i < 12; i++) {
          const a = K.rad(i * 30);
          s += K.poly([[cx + Math.cos(a - 0.12) * r * 0.48, cy + Math.sin(a - 0.12) * r * 0.48], [cx + Math.cos(a) * r * 0.9, cy + Math.sin(a) * r * 0.9], [cx + Math.cos(a + 0.12) * r * 0.48, cy + Math.sin(a + 0.12) * r * 0.48]], fill);
        }
        return s;
      }
      case "laurel": {
        // two leaf branches rising from the bottom along the circle, star in the middle
        let s = "";
        for (let i = 0; i < 7; i++) {
          const th = K.rad(108 + i * 19), R = r * 0.74;
          const x = cx + Math.cos(th) * R, y = cy + Math.sin(th) * R;
          const rot = 108 + i * 19 + 90 - 28;
          [[x, rot], [2 * cx - x, 180 - rot]].forEach((q) =>
            (s += K.ellipse(q[0], y, r * 0.2, r * 0.085, fill, { transform: `rotate(${K.f(q[1])} ${K.f(q[0])} ${K.f(y)})` })));
        }
        return s + K.star(cx, cy - r * 0.02, r * 0.4, fill);
      }
      case "bars": {
        let s = "";
        for (let i = 0; i < 3; i++) s += K.rect(cx - r * 0.62, cy - r * 0.5 + i * r * 0.38, r * 1.24, r * 0.22, fill);
        return s;
      }
      default:
        return "";
    }
  };

  /** Roundel: concentric rings + glyph. o = {rings:[r0..], fg, bg, glyph, glyphScale} radii as fraction of R. */
  K.roundel = (cx, cy, R, o = {}) => {
    const fg = o.fg, bg = o.bg;
    const rings = o.rings || [1, 0.86, 0.74];
    let s = "";
    rings.forEach((rf, i) => (s += K.circle(cx, cy, R * rf, i % 2 === 0 ? fg : bg)));
    const gr = R * (o.glyphScale || 0.62);
    s += K.glyph(o.glyph || "star", cx, cy, gr, rings.length % 2 === 0 ? fg : bg, rings.length % 2 === 0 ? bg : fg);
    return o.rot ? K.g(s, `rotate(${K.f(o.rot)} ${K.f(cx)} ${K.f(cy)})`) : s;
  };

  // ---------- figures (forward kinematics silhouettes) ----------
  const DIM = {
    thigh: 24, shin: 23, foot: 8.5, torso: 31, neck: 5, upper: 17, fore: 16,
  };
  const dDown = (a) => [Math.sin(K.rad(a)), Math.cos(K.rad(a))];
  const add = (p, v, k) => [p[0] + v[0] * k, p[1] + v[1] * k];

  /** Tapered capsule between a (radius r1) and b (radius r2). */
  K.capsule = (a, b, r1, r2) => {
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const L = Math.hypot(dx, dy) || 0.001;
    const nx = -dy / L, ny = dx / L;
    const p1 = [a[0] + nx * r1, a[1] + ny * r1], p2 = [b[0] + nx * r2, b[1] + ny * r2];
    const p3 = [b[0] - nx * r2, b[1] - ny * r2], p4 = [a[0] - nx * r1, a[1] - ny * r1];
    return `M${K.f(p1[0])} ${K.f(p1[1])}L${K.f(p2[0])} ${K.f(p2[1])}A${K.f(r2)} ${K.f(r2)} 0 0 0 ${K.f(p3[0])} ${K.f(p3[1])}L${K.f(p4[0])} ${K.f(p4[1])}A${K.f(r1)} ${K.f(r1)} 0 0 0 ${K.f(p1[0])} ${K.f(p1[1])}Z`;
  };

  /** Solve joints of a pose. pose = {lean, head, armF, armB, legF, legB} (degrees). */
  K.joints = (pose, build) => {
    const b = build || {};
    const view = pose.view === undefined ? 0.45 : pose.view;
    const T = pose.lean || 0;
    const pelvis = [0, 0];
    const up = [Math.sin(K.rad(T)), -Math.cos(K.rad(T))];
    const perp = [Math.cos(K.rad(T)), Math.sin(K.rad(T))];
    const neck = add(pelvis, up, DIM.torso);
    const sw = (b.shoulders || 9) * view, hw = (b.hips || 6) * view;
    const chest = add(neck, up, -3);
    const sF = add(chest, perp, sw), sB = add(chest, perp, -sw);
    const hF = add(pelvis, perp, hw), hB = add(pelvis, perp, -hw);
    const H = T + (pose.head || 0);
    const hdir = [Math.sin(K.rad(H)), -Math.cos(K.rad(H))];
    const headC = add(neck, hdir, DIM.neck + 7);
    const arm = (s, a) => {
      const e = add(s, dDown(a[0]), DIM.upper);
      const h = add(e, dDown(a[0] + a[1]), DIM.fore);
      return { s, e, h, a: a[0] + a[1] };
    };
    const leg = (hp, l) => {
      const k = add(hp, dDown(l[0]), DIM.thigh);
      const an = add(k, dDown(l[0] + l[1]), DIM.shin);
      const ft = add(an, dDown(l[0] + l[1] + 90 + (l[2] || 0)), DIM.foot);
      return { h: hp, k, an, ft };
    };
    return {
      pelvis, neck, chest, headC, H, T, up, perp,
      aF: arm(sF, pose.armF || [8, 10]), aB: arm(sB, pose.armB || [-8, 10]),
      lF: leg(hF, pose.legF || [4, 0]), lB: leg(hB, pose.legB || [-4, 0]),
      sF, sB, hF, hB,
    };
  };

  /**
   * Silhouette figure. o = {x, y (ground under feet), h (px height of a standing figure), fill,
   *   flip, build:{shoulders,hips,slim}, hair:"short|long|bun", props:[...] , detail (cut color)}
   */
  K.figure = (pose, o) => {
    const J = K.joints(pose, o.build);
    const fill = o.fill;
    const slim = o.build && o.build.slim ? 0.82 : 1;
    let d = "";
    const cap = (a, b, r1, r2) => (d += `<path d="${K.capsule(a, b, r1 * slim, r2 * slim)}"/>`);
    // back limbs first (same color: order only matters for props)
    cap(J.lB.h, J.lB.k, 6.6, 4.6); cap(J.lB.k, J.lB.an, 4.5, 2.8); cap(J.lB.an, J.lB.ft, 2.8, 2.1);
    cap(J.aB.s, J.aB.e, 4.3, 3.3); cap(J.aB.e, J.aB.h, 3.3, 2.4);
    // torso
    const tw = o.build && o.build.suit ? 1.25 : 1;
    cap(J.pelvis, J.chest, 7.2 * tw, 9.2 * tw);
    cap(J.neck, add(J.neck, J.up, 6), 3.3, 3.1);
    cap(J.lF.h, J.lF.k, 6.6, 4.6); cap(J.lF.k, J.lF.an, 4.5, 2.8); cap(J.lF.an, J.lF.ft, 2.8, 2.1);
    cap(J.aF.s, J.aF.e, 4.3, 3.3); cap(J.aF.e, J.aF.h, 3.3, 2.4);
    let s = `<g fill="${fill}">${d}</g>`;
    // head
    s += K.ellipse(J.headC[0], J.headC[1], 6.3 * slim, 7.6, fill, { transform: `rotate(${K.f(J.H)} ${K.f(J.headC[0])} ${K.f(J.headC[1])})` });
    // hands
    s += K.circle(J.aF.h[0], J.aF.h[1], 2.9 * slim, fill) + K.circle(J.aB.h[0], J.aB.h[1], 2.9 * slim, fill);
    // hair
    if (o.hair) {
      const hc = J.headC, back = add(hc, [Math.cos(K.rad(J.H)), Math.sin(K.rad(J.H))], -3.5);
      if (o.hair === "long") s += K.path(K.capsule(add(back, J.up, 3), add(back, J.up, -15), 6.4, 4.2), fill);
      if (o.hair === "bun") s += K.circle(add(back, J.up, -1)[0] - 2, add(back, J.up, -1)[1], 4.6, fill);
      if (o.hair === "short") s += K.ellipse(back[0], back[1] - 1, 6.6, 6.8, fill);
    }
    // props
    (o.props || []).forEach((p) => (s += K.prop(p, J, fill, o.detail)));
    // place: ground = lowest ankle/foot
    const lowest = Math.max(J.lF.an[1], J.lB.an[1], J.lF.ft[1], J.lB.ft[1]) + 2.8;
    const sc = (o.h || 100) / 100;
    const fx = o.flip ? -1 : 1;
    return K.g(s, `translate(${K.f(o.x)} ${K.f(o.y)}) rotate(${K.f(o.rot || 0)}) scale(${K.scalar(sc * fx)} ${K.scalar(sc)}) translate(0 ${K.f(-lowest)})`, { opacity: o.opacity });
  };

  K.prop = (p, J, fill, detail) => {
    const arm = p.hand === "back" ? J.aB : J.aF;
    const h = arm.h;
    switch (p.type) {
      case "disc": {
        const r = p.r || 11;
        const c = add(h, dDown(arm.a), p.offset === undefined ? 2 : p.offset);
        let s = K.circle(c[0], c[1], r, fill);
        if (detail) {
          s += K.circle(c[0], c[1], r * 0.8, detail) + K.circle(c[0], c[1], r * 0.62, fill);
          if (p.mark) s += K.star(c[0], c[1], r * 0.45, p.mark);
        }
        return p.edge ? K.g(s, `translate(${K.f(c[0])} ${K.f(c[1])}) scale(${K.scalar(p.edge)} 1) translate(${K.f(-c[0])} ${K.f(-c[1])})`) : s;
      }
      case "pistol": {
        const a = arm.a;
        const g = `M0 -2 L13 -2 L13 2 L4 2 L3 7 L0 7 Z`;
        return K.g(K.path(g, fill), `translate(${K.f(h[0])} ${K.f(h[1])}) rotate(${K.f(90 - a + (p.rot || 0))})`);
      }
      case "wings": {
        // wingsuit-like wings from the chest along both arms (figure units, y down)
        const s0 = J.chest, sp = (p.span || 44) / 44;
        const wing = (dir) =>
          K.poly([[0, -2], [dir * 14, -12], [dir * 44, -30], [dir * 41, -22], [dir * 35, -19], [dir * 32, -11], [dir * 24, -6], [dir * 17, 6], [dir * 6, 22]].map((q) => [q[0] * sp, q[1] * sp]), fill);
        return K.g(wing(1) + wing(-1), `translate(${K.f(s0[0])} ${K.f(s0[1])}) rotate(${K.f(p.rot || 0)})`);
      }
      case "cape": {
        const n = J.neck, b = add(J.pelvis, J.perp, -10);
        return K.poly([add(n, J.perp, 4), add(n, J.perp, -4), [b[0] - (p.flow || 14), b[1] + 14], [b[0] + 2, b[1] + 18]], fill);
      }
      default:
        return "";
    }
  };

  /** Circuit traces: right-angle polylines with end pads, drawn progressively (p 0..1). */
  K.circuits = (o) => {
    const r = K.rng(o.seed || 1);
    let s = "";
    for (let i = 0; i < o.count; i++) {
      let x = o.x + (r() - 0.5) * o.spread, y = o.y + (r() - 0.5) * o.spread * 0.8;
      const pts = [[x, y]];
      let dir = o.dir || 0;
      for (let k = 0; k < 4; k++) {
        const L = o.len * (0.3 + r() * 0.7);
        const a = K.rad(dir + (k % 2 ? 45 * (r() > 0.5 ? 1 : -1) : 0));
        x += Math.cos(a) * L; y += Math.sin(a) * L;
        pts.push([x, y]);
      }
      const pp = K.clamp(o.p * 1.4 - (i / o.count) * 0.4);
      if (pp <= 0) continue;
      s += `<polyline points="${K.pts(pts)}" fill="none" stroke="${o.color}" stroke-width="${K.f(o.width || 2)}" pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="${K.scalar(1 - pp)}"/>`;
      if (pp > 0.95) s += `<circle cx="${K.f(x)}" cy="${K.f(y)}" r="${K.f((o.width || 2) * 1.8)}" fill="none" stroke="${o.color}" stroke-width="${K.f((o.width || 2) * 0.8)}"/>`;
    }
    return o.opacity === undefined ? s : `<g opacity="${K.scalar(o.opacity)}">${s}</g>`;
  };

  // ---------- light / perspective ----------
  /** Perspective quad: trapezoid from a door/rect projected to a floor vanishing point. */
  K.quad = (a, b, c, d, fill) => K.poly([a, b, c, d], fill);

  root.StencilKit = K;
})(window);

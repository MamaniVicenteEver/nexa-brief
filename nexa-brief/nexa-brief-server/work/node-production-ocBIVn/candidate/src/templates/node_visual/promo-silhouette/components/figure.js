/* figure — una o más figuras en pose (ver shapes.json → poses) con sombra proyectada, barras diagonales,
   piso en cuña y cámara. Es el componente más reutilizable del motor. */
Stencil.register("figure", {
  label: "Figura en pose",
  defaults: {
    figures: [{ pose: "stand", x: 0.5, y: 0.9, h: 0.7, fill: "ink", build: "hero" }],
    shadow: null,
    bars: [],
    floor: null,
    rope: null,
    zoom: [[0, 1]],
    focus: [0.5, 0.5],
    pan: [[0, [0, 0]]]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const v = (x) => (Array.isArray(x) ? K.track(x, t) : x);
    let s = "";
    if (P.floor) s += K.poly(P.floor.pts.map((q) => [q[0] * W, q[1] * H]), c.c(P.floor.color || "paper"));
    (P.bars || []).forEach((b) => {
      const k = K.ease.out(K.seg(t, b.at || 0, (b.at || 0) + (b.dur || 0.5)));
      const len = b.len * W * k;
      s += K.g(K.rect(0, -b.w * H / 2, len, b.w * H, c.c(b.color || "ink")), `translate(${K.f(b.x * W)} ${K.f(b.y * H)}) rotate(${K.f(b.rot)})`);
    });
    if (P.rope) {
      const r = P.rope, k = 1 - K.seg(t, r.out, r.out + 0.2);
      if (k > 0) s += K.line(r.from[0] * W, r.from[1] * H, r.to[0] * W, r.to[1] * H, c.ink, 3, { opacity: k });
    }
    P.figures.forEach((f, i) => {
      if (f.at !== undefined && t < f.at) return;
      if (f.until !== undefined && t >= f.until) return;
      const o = {
        x: v(f.x) * W, y: v(f.y) * H, h: v(f.h) * H, fill: c.c(f.fill || "ink"), build: f.build, flip: f.flip, hair: f.hair,
        sil: f.sil, silScale: f.silScale, silAnchor: f.silAnchor,
        rot: v(f.rot || 0), detail: f.detail ? c.c(f.detail) : c.paper,
        props: (f.props || []).map((p) => Object.assign({}, p, p.mark ? { mark: c.c(p.mark) } : {})),
        opacity: f.fadeIn ? K.seg(t, f.at || 0, (f.at || 0) + f.fadeIn) : undefined,
      };
      const sh = f.shadow || (i === 0 ? P.shadow : null);
      if (sh) {
        const id = `${c.id}-sh${i}`;
        const shadowFig = K.g(c.fig(f.pose, Object.assign({}, o, { fill: sh.color ? c.c(sh.color) : c.ink, opacity: undefined })),
          `translate(${K.f(o.x)} ${K.f(o.y)}) skewX(${K.f(sh.skew || -55)}) scale(1 ${K.f(-(sh.squash || 0.3))}) translate(${K.f(-o.x)} ${K.f(-o.y)})`);
        s += shadowFig;
        if (sh.stars) {
          const r = K.rng(sh.seed || 9);
          let st = "";
          for (let k = 0; k < sh.stars; k++) st += K.star(o.x - r() * o.h * 1.4, o.y + r() * o.h * 0.3, o.h * 0.035, c.c(sh.starColor || "paper"), -90 + r() * 40);
          s += `<mask id="${id}" maskUnits="userSpaceOnUse" x="-2000" y="-2000" width="8000" height="8000"><g style="fill:#fff">${shadowFig.replace(/fill="[^"]*"/g, 'fill="#fff"')}</g></mask><g mask="url(#${id})">${st}</g>`;
        }
      }
      s += c.fig(f.pose, o);
    });
    const pan = K.track(P.pan, t);
    return c.cam(s, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H, pan[0] * W, pan[1] * H);
  },
});

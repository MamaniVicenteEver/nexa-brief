/* shatter — la figura salta y atraviesa un vidrio: astillas que vuelan, galones al fondo, piso en cuña. */
Stencil.register("shatter", {
  label: "Salto que rompe el vidrio",
  defaults: {
    seed: 3,
    impact: [0.58, 0.42],
    chevrons: { x: 0.68, count: 3, w: 0.07, gap: 0.05, drift: 0.04 },
    figure: { pose: "leap", sil: "person-leap-shield", h: 0.62, x: [[0, 0.27], [3, 0.4, "linear"]], y: 0.86, build: "hero" },
    shards: 34,
    floor: true
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    const ch = P.chevrons;
    for (let i = 0; i < ch.count; i++) {
      const x = (ch.x + i * (ch.w + ch.gap) + ch.drift * t) * W, w = ch.w * W;
      s += K.poly([[x, -0.1 * H], [x + w, -0.1 * H], [x + w + 0.18 * W, 0.5 * H], [x + w, 1.1 * H], [x, 1.1 * H], [x + 0.18 * W, 0.5 * H]], c.ink);
    }
    if (P.floor) s += K.poly([[-10, 0.86 * H], [0.42 * W, 0.8 * H], [0.36 * W, H + 10], [-10, H + 10]], c.ink);
    // glass pane edge
    s += K.poly([[0.55 * W, -10], [0.575 * W, -10], [0.6 * W, H * 0.5], [0.585 * W, H + 10], [0.56 * W, H + 10], [0.575 * W, 0.5 * H]], c.ink, { opacity: 1 - K.seg(t, 0.2, 0.5) });
    const r = K.rng(P.seed), ix = P.impact[0] * W, iy = P.impact[1] * H;
    for (let i = 0; i < P.shards; i++) {
      const a = r() * Math.PI * 2, sp = (0.1 + r() * 0.5) * W, sz = (0.006 + r() * 0.03) * H, rot = r() * 360;
      const k = K.ease.out(K.seg(t, 0.15 + r() * 0.2, 2.8));
      if (k <= 0) continue;
      const x = ix + Math.cos(a) * sp * k * 0.6 + sp * 0.3 * k, y = iy + Math.sin(a) * sp * k * 0.4 + k * k * 0.1 * H;
      const pts = [[0, -sz], [sz * 0.7, sz * 0.3], [-sz * 0.5, sz * 0.8]];
      s += K.g(K.poly(pts, c.ink), `translate(${K.f(x)} ${K.f(y)}) rotate(${K.f(rot + k * 300)})`);
    }
    const f = P.figure;
    s += c.fig(f.pose, { x: K.track(f.x, t) * W, y: f.y * H, h: f.h * H, fill: c.ink, build: f.build, detail: c.accent, sil: f.sil, silScale: f.silScale,
      props: [{ type: "disc", hand: "front", r: 13, edge: 0.25, offset: 6 }] });
    return s;
  },
});

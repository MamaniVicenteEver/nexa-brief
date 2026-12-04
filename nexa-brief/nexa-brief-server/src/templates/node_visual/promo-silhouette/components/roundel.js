/* roundel — emblema circular: entra desde muy cerca, se asienta, puede cambiar de color, girar de canto y moverse. */
Stencil.register("roundel", {
  label: "Emblema circular",
  defaults: {
    x: [[0, 0.5]], y: [[0, 0.5]],
    r: [[0, 2.4], [0.6, 0.2, "outExpo"]],
    edge: [[0, 1]],
    rings: [1, 0.86, 0.72, 0.6],
    glyph: "star",
    fg: "paper", bg: "ink",
    recolor: null,
    spin: 0
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const x = K.track(P.x, t) * W, y = K.track(P.y, t) * H, R = K.track(P.r, t) * H;
    const sx = K.track(P.edge, t);
    const draw = (fg) => K.roundel(x, y, R, { fg, bg: c.c(P.bg), rings: P.rings, glyph: P.glyph, rot: P.spin * t });
    let s = draw(c.c(P.fg));
    if (P.recolor) {
      const k = K.seg(t, P.recolor.at, P.recolor.at + (P.recolor.dur || 0.4));
      if (k > 0) s += `<g opacity="${K.scalar(k)}">${draw(c.c(P.recolor.to))}</g>`;
    }
    return sx === 1 ? s : K.g(s, `translate(${K.f(x)} 0) scale(${K.scalar(sx)} 1) translate(${K.f(-x)} 0)`);
  },
});

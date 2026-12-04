/* angled-panel — panel claro inclinado que guarda el crédito, emblema circular al lado; al final el panel
   sale y el emblema rueda fuera. */
Stencil.register("angled-panel", {
  label: "Panel inclinado + emblema",
  defaults: {
    panel: [[-0.02, -0.02], [0.43, -0.02], [0.425, 0.83], [-0.02, 0.86]],
    emblem: { x: 0.625, y: 0.45, r: 0.29, glyph: "chevrons" },
    drift: 0.025,
    exitAt: 2.35
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const pe = K.ease.in(K.seg(t, P.exitAt, c.d));
    const dx = -P.drift * W * c.p - pe * 0.6 * W;
    let s = K.poly(P.panel.map((q) => [q[0] * W + dx, q[1] * H]), c.fill("paper"));
    const e = P.emblem;
    const ex = e.x * W + pe * 0.7 * W + P.drift * W * c.p * 0.5;
    const R = e.r * H;
    s += K.roundel(ex, e.y * H, R, { fg: c.paper, bg: c.ink, rings: [1, 0.9], glyph: e.glyph, glyphScale: 0.68, rot: pe * 220 });
    return s;
  },
});

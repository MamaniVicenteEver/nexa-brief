/* flag-crest — franjas de bandera con quiebre, estrellas, escudo circular, trazos de circuito y una figura
   de traje que sube desde abajo. */
Stencil.register("flag-crest", {
  label: "Bandera + escudo + figura",
  defaults: {
    crest: { x: 0.73, y: 0.45, r: 0.27, glyph: "chevrons" },
    stripes: [
      { y: 0.36, h: 0.075 }, { y: 0.5, h: 0.075 }
    ],
    kink: 0.33,
    stars: [{ x: 0.37, y: 0.04, r: 0.035 }, { x: 0.41, y: 0.1, r: 0.03 }, { x: 0.35, y: 0.13, r: 0.025 }],
    diagonal: true,
    circuits: { at: 1.2, dur: 2.2, color: "detail" },
    figure: { shape: "suit-bust", sil: "bust-suit-man", x: 0.53, h: 0.42, at: 1.5, dur: 0.7 },
    zoom: [[0, 1.65], [2.0, 1.0, "inOut"], [4.8, 0.97, "linear"]],
    focus: [0.68, 0.4]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    if (P.diagonal) s += K.poly([[-0.05 * W, 0.05 * H], [0.05 * W, -0.02 * H], [0.33 * W, 0.42 * H], [0.24 * W, 0.47 * H]], c.ink);
    s += K.rect(0.33 * W, -0.02 * H, 0.1 * W, 0.17 * H, c.ink);
    P.stars.forEach((st) => (s += K.star(st.x * W, st.y * H, st.r * H, c.paper)));
    const kx = P.kink * W, cr = P.crest;
    P.stripes.forEach((b, i) => {
      const y = b.y * H, h = b.h * H, rise = 0.17 * H;
      s += K.poly([[0.3 * W, y], [kx, y], [kx + 0.08 * W, y - rise], [cr.x * W, y - rise + 0.2 * H * (i + 0.2)], [cr.x * W, y - rise + 0.2 * H * (i + 0.2) + h], [kx + 0.08 * W, y - rise + h], [kx, y + h], [0.3 * W, y + h]], c.ink);
    });
    const ci = P.circuits;
    if (ci) s += K.circuits({ seed: 4, count: 12, x: (cr.x + 0.11) * W, y: cr.y * H, spread: 0.3 * H, len: 0.05 * W, dir: 20, color: c.c(ci.color), width: 2.5, p: K.seg(t, ci.at, ci.at + ci.dur) });
    s += K.roundel(cr.x * W, cr.y * H, cr.r * H, { fg: c.ink, bg: c.paper, rings: [1, 0.86, 0.8], glyph: cr.glyph, glyphScale: 0.6 });
    const f = P.figure;
    const k = K.ease.out(K.seg(t, f.at, f.at + f.dur));
    if (k > 0) s += c.shape(f.shape, f.x * W, H + (1 - k) * f.h * H + 4, f.h * H, c.ink, { cutFill: c.paper, lineFill: c.ink, sil: f.sil, silScale: f.silScale });
    return c.cam(s, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H);
  },
});

/* bust-row — fila de bustos que suben desde abajo, escalonados, de menor a mayor. */
Stencil.register("bust-row", {
  label: "Fila de bustos",
  defaults: {
    shape: "bust-soldier",
    sil: "bust-front-soldier",
    busts: [
      { x: 0.515, h: 0.5, at: 0.1 }, { x: 0.67, h: 0.6, at: 0.35 }, { x: 0.855, h: 0.72, at: 0.6 }
    ],
    rise: 0.5,
    zoom: [[0, 1], [2.2, 1.0], [3.0, 1.35, "inOut"]],
    focus: [0.75, 1]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    P.busts.forEach((b) => {
      const k = K.ease.out(K.seg(t, b.at, b.at + P.rise));
      if (k <= 0) return;
      s += c.shape(P.shape, b.x * W, H + (1 - k) * b.h * H, b.h * H, c.ink, { lineFill: c.paper, sil: P.sil, silScale: P.silScale });
    });
    return c.cam(s, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H);
  },
});

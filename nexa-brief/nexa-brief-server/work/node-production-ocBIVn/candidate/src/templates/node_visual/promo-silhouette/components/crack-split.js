/* crack-split — una grieta negra irregular entra desde un borde y se abre hasta tragarse el cuadro. */
Stencil.register("crack-split", {
  label: "Grieta que parte el cuadro",
  defaults: {
    seed: 7,
    color: "ink",
    edge: [[0, 1.08], [0.5, 0.82, "outExpo"], [2.9, 0.76, "linear"], [3.5, -0.1, "inExpo"]],
    jag: 0.07,
    blob: { x: 0.7, y: -0.02, r: 0.16 }
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const ex = K.track(P.edge, t) * W;
    const r = K.rng(P.seed);
    const n = 16;
    const pts = [[W + 50, -50]];
    for (let i = 0; i <= n; i++) {
      const y = -20 + (i / n) * (H + 40);
      const j = (r() - 0.5) * P.jag * W + Math.sin(i * 1.7) * P.jag * W * 0.4;
      pts.push([ex + j, y]);
    }
    pts.push([W + 50, H + 50]);
    let s = K.poly(pts, c.c(P.color));
    if (P.blob) {
      const b = P.blob, k = K.ease.out(K.seg(t, 0.2, 0.9));
      const bp = [];
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2, rr = b.r * H * k * (0.7 + r() * 0.5);
        bp.push([b.x * W + Math.cos(a) * rr * 1.4, b.y * H + Math.sin(a) * rr]);
      }
      s += K.poly(bp, c.c(P.color));
    }
    return s;
  },
});

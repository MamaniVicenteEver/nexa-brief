/* bar-sweep — barras gruesas con quiebre que barren el cuadro y se juntan en una sola banda que lleva el crédito. */
Stencil.register("bar-sweep", {
  label: "Barras que barren y forman banda",
  defaults: {
    color: "ink",
    from: "right",
    bars: [
      { y: 0.06, h: 0.1, delay: 0.0 }, { y: 0.3, h: 0.1, delay: 0.08 },
      { y: 0.53, h: 0.11, delay: 0.16 }, { y: 0.77, h: 0.11, delay: 0.24 }
    ],
    kink: { x: 0.68, dy: -0.07 },
    sweep: 0.55,
    band: { y: 0.33, h: 0.43, tilt: -0.1, at: 1.05, dur: 0.6 },
    topEdge: { h: 0.05 }
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const pb = K.ease.inOut(K.seg(t, P.band.at, P.band.at + P.band.dur));
    let s = "";
    P.bars.forEach((b) => {
      const pin = K.ease.out(K.seg(t, b.delay, b.delay + P.sweep));
      const y = K.lerp(b.y, P.band.y, pb) * H;
      const h = K.lerp(b.h, P.band.h, pb) * H;
      const ky = K.lerp(P.kink.dy, P.band.tilt * 0.5, pb) * H;
      const kx = P.kink.x * W;
      const xL = P.from === "right" ? W * (1 - pin) - 40 : -40;
      const xR = P.from === "right" ? W + 40 : W * pin + 40;
      if (pin <= 0) return;
      const yAt = (x) => (x < kx ? 0 : ((x - kx) / (W - kx)) * ky * 2);
      const pts = [[xL, y + yAt(xL)]];
      if (kx > xL && kx < xR) pts.push([kx, y]);
      pts.push([xR, y + yAt(xR)], [xR, y + h + yAt(xR)]);
      if (kx > xL && kx < xR) pts.push([kx, y + h]);
      pts.push([xL, y + h + yAt(xL)]);
      s += K.poly(pts, c.c(P.color));
    });
    if (P.topEdge && pb > 0) s += K.rect(-10, -10, W + 20, P.topEdge.h * H * pb + 10, c.c(P.color));
    return s;
  },
});

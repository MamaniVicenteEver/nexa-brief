/* glass-lines — vidrio agrietado en línea fina: rayos y anillos que se dibujan desde el punto de impacto. */
Stencil.register("glass-lines", {
  label: "Vidrio agrietado (línea)",
  defaults: {
    seed: 11,
    center: [0.1, 0.62],
    rays: 15,
    rings: 4,
    width: 2.2,
    draw: [0, 1.2],
    frame: [[[0.12, 0.0], [0.42, 0.14], [0.62, 0.0]], [[0.42, 0.14], [0.5, 0.3]], [[0.62, 0.0], [0.7, 0.18], [1.02, 0.12]], [[0.7, 0.18], [0.69, 0.33]]],
    zoom: [[0, 1], [3, 1.06, "linear"]]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const r = K.rng(P.seed), cx = P.center[0] * W, cy = P.center[1] * H;
    const rays = [];
    for (let i = 0; i < P.rays; i++) {
      const a = (i / P.rays) * Math.PI * 2 + (r() - 0.5) * 0.3;
      const L = (0.25 + r() * 0.6) * W;
      const pts = [[cx, cy]];
      for (let k = 1; k <= 5; k++) {
        const rr = (L * k) / 5, j = (r() - 0.5) * 0.12;
        pts.push([cx + Math.cos(a + j) * rr, cy + Math.sin(a + j) * rr * 0.9]);
      }
      rays.push(pts);
    }
    const p = K.ease.out(K.seg(t, P.draw[0], P.draw[1]));
    const line = (pts, w, pp) => `<polyline points="${K.pts(pts)}" fill="none" stroke="${c.ink}" stroke-width="${K.f(w)}" stroke-linejoin="round" pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="${K.scalar(1 - pp)}"/>`;
    let s = "";
    rays.forEach((pts) => (s += line(pts, P.width, p)));
    for (let k = 1; k <= P.rings; k++) {
      const ring = [];
      for (let i = 0; i < P.rays; i += 1 + (k % 2)) ring.push(rays[i][Math.min(k, 5)]);
      ring.push(ring[0]);
      s += line(ring, P.width * 0.8, K.ease.out(K.seg(t, P.draw[0] + 0.15 * k, P.draw[1] + 0.2 * k)));
    }
    P.frame.forEach((fr, i) => (s += line(fr.map((q) => [q[0] * W, q[1] * H]), P.width * 1.4, K.ease.out(K.seg(t, 0.2 + i * 0.1, 1.3 + i * 0.1)))));
    return c.cam(s, K.track(P.zoom, t), cx, cy);
  },
});

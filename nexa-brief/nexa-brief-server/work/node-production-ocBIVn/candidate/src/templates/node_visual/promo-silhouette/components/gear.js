/* gear — engranajes y anillos dentados gigantes que giran muy cerca de cámara. */
Stencil.register("gear", {
  label: "Engranajes en primer plano",
  defaults: {
    gears: [
      { x: 0.66, y: -0.05, R: 0.62, r: 0.4, teeth: 18, spin: 9, color: "ink", hole: false },
      { x: 0.06, y: 0.2, R: 0.14, r: 0.08, teeth: 10, spin: -30, color: "ink", hole: true },
      { x: 0.5, y: 1.15, R: 0.55, r: 0.42, teeth: 16, spin: -6, color: "ink", hole: false }
    ],
    zoom: [[0, 1], [3.0, 1.12, "linear"], [4.4, 2.8, "inExpo"]],
    focus: [0.45, 0.4]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    P.gears.forEach((g) => {
      const cx = g.x * W, cy = g.y * H, R = g.R * H, r = g.r * H, n = g.teeth;
      const rot = K.rad(g.spin * t);
      let d = "";
      for (let i = 0; i < n * 4; i++) {
        const a = rot + (i / (n * 4)) * Math.PI * 2;
        const rr = i % 4 < 2 ? R : R * 0.86;
        d += (i ? "L" : "M") + K.f(cx + Math.cos(a) * rr) + " " + K.f(cy + Math.sin(a) * rr);
      }
      d += "Z";
      if (g.hole) d += `M${K.f(cx - r)} ${K.f(cy)}a${K.f(r)} ${K.f(r)} 0 1 0 ${K.f(2 * r)} 0a${K.f(r)} ${K.f(r)} 0 1 0 ${K.f(-2 * r)} 0Z`;
      s += `<path d="${d}" fill="${c.c(g.color)}" fill-rule="evenodd"/>`;
    });
    return c.cam(s, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H);
  },
});

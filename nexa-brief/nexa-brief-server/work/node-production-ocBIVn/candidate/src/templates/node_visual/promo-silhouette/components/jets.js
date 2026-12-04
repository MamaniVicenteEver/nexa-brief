/* jets — siluetas de aviones que entran con estela larga; uno grande y luego una formación. */
Stencil.register("jets", {
  label: "Aviones con estela",
  defaults: {
    jets: [
      { y: 0.5, h: 0.2, t0: 0.0, t1: 2.2, x0: -0.2, x1: 1.35, arc: 0, ease: "linear" },
      { y: 0.2, h: 0.1, t0: 1.6, t1: 3.4, x0: -0.15, x1: 0.95, arc: -0.25 },
      { y: 0.33, h: 0.1, t0: 1.65, t1: 3.45, x0: -0.2, x1: 0.9, arc: -0.25 },
      { y: 0.47, h: 0.1, t0: 1.7, t1: 3.5, x0: -0.25, x1: 0.85, arc: -0.25 }
    ],
    trail: 1.4,
    sil: "jet-side"
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    P.jets.forEach((j) => {
      if (t < j.t0) return;
      const p = K.seg(t, j.t0, j.t1);
      const e = K.ez(j.ease || "out")(p);
      const x = K.lerp(j.x0, j.x1, e) * W;
      const y = j.y * H + j.arc * H * Math.sin(p * Math.PI * 0.9);
      const dy = j.arc * H * Math.cos(p * Math.PI * 0.9) * 0.9 * Math.PI;
      const rot = (Math.atan2(dy, (j.x1 - j.x0) * W) * 180) / Math.PI * 0.6;
      const it = c.silItem(P.sil);
      const len = it ? j.h * H * it.aspect : j.h * H * 220 / 60;
      const tail = x - len * 0.5;
      const th = j.h * H * 0.3;
      // trail: tapered wedge behind the jet
      s += K.g(K.poly([[tail - P.trail * W, j.h * H * 0.05], [tail + 6, th * 0.5], [tail + 6, -th * 0.35], [tail - P.trail * W, -j.h * H * 0.01]], c.ink), `translate(0 ${K.f(y)}) rotate(${K.f(rot)} ${K.f(x)} 0)`);
      s += c.shape("jet", x, y, j.h * H, c.ink, { rot, sil: P.sil, silAnchor: [0.5, 0.5] });
    });
    return s;
  },
});

/* star-burst — estrellas que aparecen con rebote cerca del crédito, giran y se encogen al salir. */
Stencil.register("star-burst", {
  label: "Estrellas que estallan",
  defaults: {
    color: "paper",
    stars: [
      { x: 0.36, y: 0.68, r: 0.13, at: 0.25, out: 2.3, spin: 18 },
      { x: 0.64, y: 0.52, r: 0.07, at: 0.55, out: 2.15, spin: -24 }
    ],
    accent: { x: 0.505, y: 0.61, r: 0.012, at: 1.4, out: 2.6 }
  },
  render(c) {
    const K = c.K, t = c.t;
    let s = "";
    c.P.stars.forEach((st) => {
      const pin = K.ease.outBack(K.seg(t, st.at, st.at + 0.4));
      const pout = K.ease.in(K.seg(t, st.out, st.out + 0.45));
      const k = pin * (1 - pout);
      if (k <= 0.001) return;
      const rot = -90 + (st.spin || 0) * t + pout * 140;
      s += K.star(st.x * c.W, st.y * c.H, st.r * c.H * k, c.c(st.color || c.P.color), rot);
    });
    const a = c.P.accent;
    if (a) {
      const k = K.ease.outBack(K.seg(t, a.at, a.at + 0.3)) * (1 - K.seg(t, a.out, a.out + 0.3));
      if (k > 0) s += K.star(a.x * c.W, a.y * c.H, a.r * c.H * k, c.accent, -90 + t * 40);
    }
    return s;
  },
});

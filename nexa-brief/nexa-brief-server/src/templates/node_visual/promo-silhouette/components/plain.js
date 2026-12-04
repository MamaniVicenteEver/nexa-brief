/* plain — fondo liso (el fondo lo pone la escena con "bg"); útil para créditos solos y "presenta". */
Stencil.register("plain", {
  label: "Fondo liso",
  defaults: { stars: [] },
  render(c) {
    const K = c.K;
    let s = "";
    (c.P.stars || []).forEach((st) => {
      const k = K.ease.outBack(K.seg(c.t, st.at || 0, (st.at || 0) + 0.35));
      if (k > 0) s += K.star(st.x * c.W, st.y * c.H, st.r * c.H * k, c.c(st.color || "paper"), -90 + (st.rot || 0));
    });
    return s;
  },
});

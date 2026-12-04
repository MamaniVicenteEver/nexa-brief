/* hero-bust — busto enorme de perfil con insignia en el pecho; la cámara arranca en el pecho y se abre. */
Stencil.register("hero-bust", {
  label: "Busto con insignia",
  defaults: {
    shape: "head-profile",
    sil: "bust-profile-insignia", silFlip: false,
    x: 0.8, h: 1.3, flip: true,
    insignia: { stripes: 3, star: true },
    zoom: [[0, 2.3], [1.2, 1.55, "inOut"], [2.6, 1.0, "inOut"], [4.2, 0.96, "linear"]],
    focus: [0.72, 0.92]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    if (c.silItem(P.sil)) {
      const g = c.sil(P.sil, P.x * W, H, P.h * H, c.ink, { flip: P.silFlip });
      return c.cam(g, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H);
    }
    const sp = c.S.paths[P.shape];
    const sc = (P.h * H) / sp.box[1], fx = P.flip ? -1 : 1;
    let inner = `<path d="${sp.d}" fill="${c.ink}"/>`;
    const ins = P.insignia;
    if (ins) {
      for (let i = 0; i < ins.stripes; i++)
        inner += `<path d="M${60 + i * 2} ${170 + i * 9}Q125 ${162 + i * 9} 192 ${170 + i * 9}L192 ${175 + i * 9}Q125 ${167 + i * 9} ${60 + i * 2} ${175 + i * 9}Z" fill="${c.paper}"/>`;
      if (ins.star) inner += K.star(118, 177, 15, c.ink) + K.star(118, 177, 11, c.paper);
    }
    const g = K.g(inner, `translate(${K.f(P.x * W)} ${K.f(H)}) scale(${K.f(sc * fx)} ${K.f(sc)}) translate(-100 -200)`);
    return c.cam(g, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H);
  },
});

/* profile-portrait — cabeza de perfil enorme con un parche y su cinta en línea clara; trazos de circuito que se apagan. */
Stencil.register("profile-portrait", {
  label: "Retrato de perfil",
  defaults: {
    shape: "head-profile",
    sil: "bust-profile-eyepatch", silFlip: false,
    x: 0.42, h: 1.55, flip: true, y: 1.32,
    patch: true,
    circuits: { color: "detail", fade: [0, 1.6] },
    push: [[0, 1.0], [2.3, 1.05, "linear"]]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    const ci = P.circuits;
    if (ci) s += K.circuits({ seed: 8, count: 8, x: 0.03 * W, y: 0.12 * H, spread: 0.2 * H, len: 0.03 * W, dir: 30, color: c.c(ci.color), width: 2.2, p: 1, opacity: 1 - K.seg(t, ci.fade[0], ci.fade[1]) });
    if (c.silItem(P.sil)) {
      const g = c.sil(P.sil, P.x * W, P.y * H, P.h * H, c.ink, { flip: P.silFlip });
      return s + c.cam(g, K.track(P.push, t), P.x * W, 0.4 * H);
    }
    const sp = c.S.paths[P.shape];
    const sc = (P.h * H) / sp.box[1], fx = P.flip ? -1 : 1;
    let inner = `<path d="${sp.d}" fill="${c.ink}"/>`;
    if (P.patch) {
      inner += `<path d="M150 63C142 58 128 59 121 64C118 70 122 78 131 80C140 81 148 76 151 70Z" fill="${c.ink}" stroke="${c.paper}" stroke-width="1.1"/>`;
      inner += `<path d="M122 63L76 24" stroke="${c.paper}" stroke-width="1.6" fill="none"/>`;
    }
    const g = K.g(inner, `translate(${K.f(P.x * W)} ${K.f(P.y * H)}) scale(${K.f(sc * fx)} ${K.f(sc)}) translate(-100 -200)`);
    return s + c.cam(g, K.track(P.push, t), P.x * W, 0.4 * H);
  },
});

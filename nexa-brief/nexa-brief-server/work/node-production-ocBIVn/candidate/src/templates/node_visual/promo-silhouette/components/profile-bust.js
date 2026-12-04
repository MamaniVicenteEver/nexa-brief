/* profile-bust — busto de perfil que sostiene un arma hacia arriba; columnas negras que corren al lado. */
Stencil.register("profile-bust", {
  label: "Busto de perfil con columnas",
  defaults: {
    shape: "head-profile-bun",
    sil: "bust-profile-woman-gun", silFlip: false,
    x: 0.5, h: 0.98, flip: true,
    hands: true,
    columns: [
      { x: [[0, 0.72], [3.4, 0.66, "linear"]], w: 0.09 },
      { x: [[0, 0.98], [3.4, 0.93, "linear"]], w: 0.02 }
    ],
    enter: [[0, 0.06], [0.6, 0, "out"]]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    P.columns.forEach((col) => (s += K.rect(K.track(col.x, t) * W, -10, col.w * W, H + 20, c.ink)));
    const dy0 = K.track(P.enter, t) * H;
    if (c.silItem(P.sil)) return s + c.sil(P.sil, P.x * W, H + dy0, P.h * H, c.ink, { flip: P.silFlip });
    const sp = c.S.paths[P.shape];
    const sc = (P.h * H) / sp.box[1], fx = P.flip ? -1 : 1;
    let inner = `<path d="${sp.d}" fill="${c.ink}"/>`;
    if (P.hands) {
      // two hands clasped in front of the face, gun pointing up
      inner += `<path d="${K.capsule([118, 205], [168, 150], 14, 12)}" fill="${c.ink}"/>`;
      inner += `<path d="${K.capsule([176, 160], [178, 132], 11, 10)}" fill="${c.ink}"/>`;
      inner += `<path d="M170 132L172 84L186 84L188 100L184 104L184 132Z" fill="${c.ink}"/>`;
    }
    const dy = K.track(P.enter, t) * H;
    s += K.g(inner, `translate(${K.f(P.x * W)} ${K.f(H + dy)}) scale(${K.f(sc * fx)} ${K.f(sc)}) translate(-100 ${-sp.box[1]})`);
    return s;
  },
});

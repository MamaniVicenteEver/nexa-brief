/* title-roundel — título final grande con contorno sobre un emblema circular gigante; ambos se asientan. */
Stencil.register("title-roundel", {
  label: "Título sobre emblema",
  defaults: {
    title: "SILHOUETTE",
    subtitle: "THE SEQUENCE",
    glyph: "star",
    r: [[0, 2.6], [0.65, 0.92, "outExpo"], [2.0, 0.9, "linear"]],
    scale: [[0, 2.6], [0.6, 1.0, "outExpo"], [2.0, 0.97, "linear"]],
    y: 0.5,
    size: 0.2
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const R = K.track(P.r, t) * H, cx = W / 2, cy = H * 0.5;
    let s = K.circle(cx, cy, R, c.paper) + K.circle(cx, cy, R * 0.8, c.ink) + K.star(cx, cy + R * 0.04, R * 0.78, c.paper);
    const fam = "'Barlow Condensed', 'Arial Narrow', sans-serif";
    const sz = P.size * H;
    const txt = (str, y, size, ls) => {
      const base = `x="${K.f(cx)}" y="${K.f(y)}" text-anchor="middle" font-family="${fam}" font-weight="800" font-size="${K.f(size)}" letter-spacing="${K.f(ls)}"`;
      return `<text ${base} fill="${c.ink}" stroke="${c.ink}" stroke-width="${K.f(size * 0.16)}" stroke-linejoin="round">${K.esc(str)}</text>` +
        `<text ${base} fill="${c.ink}" stroke="${c.paper}" stroke-width="${K.f(size * 0.07)}" stroke-linejoin="round">${K.esc(str)}</text>` +
        `<text ${base} fill="${c.ink}">${K.esc(str)}</text>`;
    };
    let tt = txt(P.title, P.y * H + sz * 0.34, sz, sz * 0.04);
    if (P.subtitle) tt += txt(P.subtitle, P.y * H + sz * 0.34 + sz * 0.62, sz * 0.36, sz * 0.06);
    const k = K.track(P.scale, t);
    return s + K.g(tt, `translate(${K.f(cx)} ${K.f(cy)}) scale(${K.scalar(k)}) translate(${K.f(-cx)} ${K.f(-cy)})`);
  },
});

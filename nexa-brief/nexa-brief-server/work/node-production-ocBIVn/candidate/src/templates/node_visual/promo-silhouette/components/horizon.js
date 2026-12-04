/* horizon — mitad clara arriba, mitad negra abajo. Figura pequeña sobre el horizonte con su reflejo,
   dos emblemas (uno arriba, otro reflejado abajo) y una ciudad que crece a lo largo del horizonte. */
Stencil.register("horizon", {
  label: "Horizonte con reflejo",
  defaults: {
    horizon: 0.51,
    figure: { x: 0.565, h: 0.13, pose: "stand", sil: "person-stand", build: "hero" },
    emblemTop: { x: 0.627, y: 0.38, r: 0.05, glyph: "chevrons" },
    emblemBottom: { x: 0.627, y: 0.63, r: 0.05, glyph: "sun" },
    pole: true,
    zoom: [[0, 1], [3.0, 1.0], [4.4, 1.85, "inOut"], [7.8, 2.05, "linear"]],
    skyline: [[2.6, 0], [4.8, 0.5, "out"], [6.6, 1.0, "inOut"]],
    focus: [0.58, 0.51]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const yh = P.horizon * H;
    let s = K.rect(-W, -H, W * 3, yh + H, c.fill("paper")) + K.rect(-W, yh, W * 3, H * 2, c.ink);
    // skyline grows from the figure outward, mirrored below
    const sk = K.track(P.skyline, t);
    if (sk > 0) {
      const cx = P.figure.x * W, half = sk * W * 0.55;
      const id = c.id + "-sky";
      s += `<clipPath id="${id}"><rect x="${K.f(cx - half * 0.35)}" y="${K.f(yh - 60)}" width="${K.f(half * 1.35)}" height="120"/></clipPath>`;
      let row = "";
      for (let i = -2; i < 3; i++) row += c.shape("skyline", cx - 40 + i * 400 * 0.5 * 1, yh, 20, c.ink, { anchor: [0, 1] });
      let mir = "";
      for (let i = -2; i < 3; i++) mir += c.shape("skyline", cx - 40 + i * 400 * 0.5, yh, 20, c.paper, { anchor: [0, 1] });
      s += `<g clip-path="url(#${id})">${row}<g transform="translate(0 ${K.f(2 * yh)}) scale(1 -1)">${mir}</g></g>`;
    }
    const f = P.figure;
    const fig = (color) => c.fig(f.pose, { x: f.x * W, y: yh, h: f.h * H, fill: color, build: f.build, sil: f.sil, silScale: f.silScale });
    s += fig(c.ink);
    s += `<g transform="translate(0 ${K.f(2 * yh)}) scale(1 -1)">${fig(c.paper)}</g>`;
    if (P.pole) {
      s += K.rect(P.emblemTop.x * W - 1.2, yh - 0.075 * H, 2.4, 0.075 * H, c.ink);
      s += K.rect(P.emblemTop.x * W - 1.2, yh, 2.4, 0.075 * H, c.paper);
    }
    const et = P.emblemTop, eb = P.emblemBottom;
    s += K.roundel(et.x * W, et.y * H, et.r * H, { fg: c.ink, bg: c.paper, rings: [1, 0.88], glyph: et.glyph });
    s += K.roundel(eb.x * W, eb.y * H, eb.r * H, { fg: c.paper, bg: c.ink, rings: [1, 0.88], glyph: eb.glyph });
    return c.cam(s, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H);
  },
});

/* frame-lines — marcos gruesos inclinados que giran despacio; a mitad de escena los colores se invierten. */
Stencil.register("frame-lines", {
  label: "Marcos inclinados",
  defaults: {
    frames: [
      { cx: 0.78, cy: 0.42, w: 0.62, h: 1.1, rot: -4, sw: 0.016 },
      { cx: 0.6, cy: 0.5, w: 1.1, h: 1.5, rot: -2, sw: 0.006 }
    ],
    squares: [{ x: 0.86, y: 0.34, s: 0.05, rot: 8 }],
    invertAt: 3.3,
    after: {
      frames: [
        { cx: 0.6, cy: 0.62, w: 0.82, h: 1.16, rot: -9, sw: 0.012 },
        { cx: 0.02, cy: 0.4, w: 0.25, h: 1.6, rot: 18, sw: 0.03 }
      ],
      squares: []
    },
    rot: [[0, -3], [3.3, 2, "linear"], [7.2, -2, "linear"]],
    zoom: [[0, 1.3], [3.3, 1.0, "out"], [3.31, 1.2], [7.2, 1.0, "out"]]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const inv = t >= P.invertAt;
    const bg = inv ? c.fill("paper") : c.ink, fg = inv ? c.ink : c.paper;
    const set = inv ? P.after : P;
    let s = K.rect(-W, -H, W * 3, H * 3, bg);
    set.frames.forEach((f) => {
      const sw = f.sw * W;
      s += K.g(`<rect x="${K.f(-f.w * W / 2)}" y="${K.f(-f.h * H / 2)}" width="${K.f(f.w * W)}" height="${K.f(f.h * H)}" fill="none" stroke="${fg}" stroke-width="${K.f(sw)}"/>`,
        `translate(${K.f(f.cx * W)} ${K.f(f.cy * H)}) rotate(${K.f(f.rot)})`);
    });
    (set.squares || []).forEach((q) => (s += K.g(K.rect(-q.s * H / 2, -q.s * H / 2, q.s * H, q.s * H, fg), `translate(${K.f(q.x * W)} ${K.f(q.y * H)}) rotate(${K.f(q.rot + t * 6)})`)));
    return c.cam(s, K.track(P.zoom, t), W / 2, H / 2, 0, 0, K.track(P.rot, t));
  },
});

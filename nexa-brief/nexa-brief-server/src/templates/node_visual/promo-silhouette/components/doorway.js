/* doorway — muro en sombra con vanos de luz; la luz cae al piso en perspectiva y una figura espera en el vano.
   La cámara se acerca despacio y al final atraviesa el marco. */
Stencil.register("doorway", {
  label: "Vano de luz con figura",
  defaults: {
    openings: [[-0.05, 0.345], [0.445, 0.615], [0.655, 0.785], [0.885, 1.05]],
    horizon: 0.72,
    vanish: [1.35, -0.35],
    figure: { x: 0.725, h: 0.56, pose: "stand-guard", sil: "person-stand-shield", build: "hero", disc: true, flip: false },
    zoom: [[0, 1], [4.2, 1.1, "linear"], [4.8, 2.6, "inExpo"]],
    focus: [0.73, 0.5]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P;
    const yh = P.horizon * H;
    const vp = [P.vanish[0] * W, P.vanish[1] * H];
    let s = K.rect(0, 0, W, H, c.ink);
    P.openings.forEach((o) => {
      const x0 = o[0] * W, x1 = o[1] * W;
      s += K.rect(x0, -10, x1 - x0, yh + 12, c.fill("paper"));
      // light on the floor: project away from the vanishing point
      const proj = (x, y) => { const k = (y - vp[1]) / (yh - vp[1]); return [vp[0] + (x - vp[0]) * k, y]; };
      s += K.poly([[x0, yh], [x1, yh], proj(x1, H * 1.6), proj(x0, H * 1.6)], c.fill("paper"));
    });
    const f = P.figure;
    if (f) {
      const fx = f.x * W;
      // shadow of the figure inside the beam
      s += K.poly([[fx - 0.012 * W, yh], [fx + 0.012 * W, yh], [fx - 0.16 * W, H * 1.2], [fx - 0.2 * W, H * 1.2]], c.ink);
      s += c.fig(f.pose, {
        x: fx, y: yh + 0.005 * H, h: f.h * H, fill: c.ink, build: f.build, flip: f.flip, detail: c.paper, sil: f.sil, silScale: f.silScale,
        props: f.disc ? [{ type: "disc", hand: "front", r: 12, offset: 1, mark: c.detail, edge: 0.78 }] : [],
      });
    }
    const z = K.track(P.zoom, c.t);
    return c.cam(s, z, P.focus[0] * W, P.focus[1] * H);
  },
});

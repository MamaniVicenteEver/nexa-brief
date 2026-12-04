/* spiral-tunnel — túnel de marcos cuadrados que giran y se acercan sin fin; figura corriendo al fondo. */
Stencil.register("spiral-tunnel", {
  label: "Túnel en espiral",
  defaults: {
    center: [0.6, 0.55],
    frames: 9,
    reach: 1.75,
    fade: [1.25, 1.7],
    ratio: 0.74,
    twist: 7,
    speed: 0.55,
    spin: 6,
    band: 0.22,
    color: "ink",
    figure: { pose: "run", sil: "person-run-shield", h: 0.46, disc: true, build: "hero" },
    stars: [{ x: 0.52, y: 0.03, r: 0.05 }, { x: 0.47, y: 0.06, r: 0.03 }]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const cx = P.center[0] * W, cy = P.center[1] * H;
    const phase = (t * P.speed) % 1;
    let s = "";
    for (let k = P.frames; k >= 0; k--) {
      const kk = k - phase;
      const size = H * P.reach * Math.pow(P.ratio, kk);
      const rot = P.twist * kk + P.spin * t;
      const inner = size * (1 - P.band * 0.5);
      const sq = (z) => [[-z, -z * 0.78], [z, -z * 0.78], [z, z * 0.78], [-z, z * 0.78]];
      const d = "M" + sq(size / 2).map((q) => K.f(q[0]) + " " + K.f(q[1])).join("L") + "Z" +
        "M" + sq(inner / 2).map((q) => K.f(q[0]) + " " + K.f(q[1])).join("L") + "Z";
      // the mouth of the tunnel fades out so the edges of the frame stay clear for the credit
      const op = 1 - K.seg(size, P.fade[0] * H, P.fade[1] * H);
      if (op <= 0) continue;
      s += `<path d="${d}" fill="${c.c(P.color)}" fill-rule="evenodd" opacity="${K.scalar(op)}" transform="translate(${K.f(cx)} ${K.f(cy)}) rotate(${K.f(rot)})"/>`;
    }
    const f = P.figure;
    if (f) s += c.fig(f.pose, { x: cx, y: cy + f.h * H * 0.55, h: f.h * H, fill: c.c(P.color), build: f.build, detail: c.paper, sil: f.sil, silScale: f.silScale,
      props: f.disc ? [{ type: "disc", hand: "front", r: 11, mark: c.c(P.color) }] : [] });
    (P.stars || []).forEach((st) => (s += K.star(st.x * W, st.y * H, st.r * H, c.c(P.color))));
    return s;
  },
});

/* corridor — panel de color con marcos en perspectiva; una figura lanza un disco que vuelve hacia cámara. */
Stencil.register("corridor", {
  label: "Pasillo de marcos con lanzamiento",
  defaults: {
    panel: [[0.02, 0.1], [0.6, 0.04], [0.62, 0.95], [0.02, 0.86]],
    frames: [[0.1, 0.16], [0.26, 0.3]],
    vanish: [-0.25, 0.5],
    figure: { pose: "throw", sil: "person-throw", x: 0.31, y: 0.71, h: 0.38, flip: true, build: "hero" },
    disc: { from: [0.27, 0.42], mid: [0.12, 0.38], back: [-0.05, 0.12], at: 0.0, out: 1.4, ret: 2.35, r: 0.03 },
    drift: [[0, 0], [3, -0.03, "linear"]]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const dx = K.track(P.drift, t) * W;
    const p = P.panel.map((q) => [q[0] * W + dx, q[1] * H]);
    let s = K.poly(p, c.fill("accent"));
    // inner frames: insets that shrink toward a vanishing point on the left
    const vp = [P.vanish[0] * W + dx, P.vanish[1] * H];
    const inset = (k) => p.map((q) => [K.lerp(q[0], vp[0], k), K.lerp(q[1], vp[1], k)]);
    const ring = (a, b) => `<path d="M${inset(a).map((q) => K.f(q[0]) + " " + K.f(q[1])).join("L")}ZM${inset(b).map((q) => K.f(q[0]) + " " + K.f(q[1])).join("L")}Z" fill="${c.ink}" fill-rule="evenodd"/>`;
    P.frames.forEach((fr) => (s += ring(fr[0], fr[1])));
    const f = P.figure;
    s += c.fig(f.pose, { x: f.x * W + dx, y: f.y * H, h: f.h * H, fill: c.ink, build: f.build, flip: f.flip, sil: f.sil, silScale: f.silScale });
    const d = P.disc;
    let pos, rr, sx, op = 1;
    if (t < d.out) {
      const q = K.ease.out(K.seg(t, d.at, d.out));
      pos = K.mixPt(d.from, d.mid, q); rr = d.r; sx = 0.25 + 0.15 * Math.sin(t * 9);
    } else if (t < d.ret) {
      const q = K.ease.inOut(K.seg(t, d.out, d.ret));
      pos = K.mixPt(d.mid, [d.mid[0] + 0.02, d.mid[1] + 0.02], q); rr = d.r; sx = 0.3;
    } else {
      const q = K.ease.in(K.seg(t, d.ret, c.d));
      pos = K.mixPt(d.mid, d.back, q); rr = K.lerp(d.r, 0.42, q); sx = K.lerp(0.3, 1, q);
    }
    const cx = pos[0] * W + dx, cy = pos[1] * H, R = rr * H;
    s += K.g(K.roundel(cx, cy, R, { fg: c.paper, bg: c.ink, rings: [1, 0.82, 0.62], glyph: "star" }), `translate(${K.f(cx)} ${K.f(cy)}) rotate(-25) scale(${K.scalar(sx)} 1) translate(${K.f(-cx)} ${K.f(-cy)})`);
    return s;
  },
});

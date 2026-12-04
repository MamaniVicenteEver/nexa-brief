/* reel — máquina de cinta en primer plano; la cámara se abre a una fila de máquinas y el piso negro sube. */
Stencil.register("reel", {
  label: "Máquinas de cinta",
  defaults: {
    count: 5,
    row: { y: 0.84, w: 0.1, gap: 0.098, x0: 0.07 },
    focusIndex: 2,
    zoom: [[0, 4.1], [1.5, 3.7, "linear"], [2.05, 1.0, "inOutExpo"], [4.0, 1.0]],
    rise: [[0, 0], [3.95, 0], [4.6, 1.0, "inExpo"]],
    spin: 40
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const machine = (x, yb, w, k) => {
      const h = w * 1.0, y = yb - h;
      let m = K.rect(x, y, w, h, c.ink);
      m += K.poly([[x + w * 0.1, y + w * 0.06], [x + w * 0.2, y + w * 0.06], [x + w * 0.27, y + h], [x + w * 0.21, y + h]], c.paper);
      m += K.poly([[x + w * 0.9, y + w * 0.06], [x + w * 0.8, y + w * 0.06], [x + w * 0.73, y + h], [x + w * 0.79, y + h]], c.paper);
      m += K.rect(x + w * 0.12, y + w * 0.02, w * 0.76, w * 0.02, c.paper);
      const cx = x + w / 2, cy = y + h * 0.52, R = w * 0.33;
      m += K.circle(cx, cy, R, c.paper) + K.circle(cx, cy, R * 0.28, c.ink);
      for (let i = 0; i < 3; i++) {
        const a0 = K.rad(t * P.spin * (k % 2 ? -1 : 1) + i * 120 - 22), a1 = a0 + K.rad(44);
        m += K.poly([[cx + Math.cos(a0) * R * 0.5, cy + Math.sin(a0) * R * 0.5], [cx + Math.cos(a0) * R * 0.9, cy + Math.sin(a0) * R * 0.9],
          [cx + Math.cos(a1) * R * 0.9, cy + Math.sin(a1) * R * 0.9], [cx + Math.cos(a1) * R * 0.5, cy + Math.sin(a1) * R * 0.5]], c.ink);
      }
      return m;
    };
    const rw = P.row;
    let s = "";
    for (let i = 0; i < P.count; i++) s += machine((rw.x0 + i * (rw.w + rw.gap)) * W, rw.y * H, rw.w * W, i);
    s += K.rect(-W, rw.y * H, W * 3, H, c.ink);
    const fx = (rw.x0 + P.focusIndex * (rw.w + rw.gap) + rw.w / 2) * W, fy = (rw.y - rw.w * W / H * 0.5) * H;
    const z = K.track(P.zoom, t);
    s = K.g(s, `translate(${K.f(W / 2)} ${K.f(H * 0.5)}) scale(${K.scalar(z)}) translate(${K.f(-K.lerp(W / 2, fx, K.clamp((z - 1) / 3)))} ${K.f(-K.lerp(H * 0.5, fy, K.clamp((z - 1) / 3)))})`);
    const rise = K.track(P.rise, t);
    if (rise > 0) s += K.rect(-10, H * (1 - rise), W + 20, H * rise + 10, c.ink);
    return s;
  },
});

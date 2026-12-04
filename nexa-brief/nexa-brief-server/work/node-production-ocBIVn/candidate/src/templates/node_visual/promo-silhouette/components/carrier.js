/* carrier — máquina gigante (fortaleza volante genérica) que cruza el cuadro; turbinas que giran. */
Stencil.register("carrier", {
  label: "Máquina gigante que cruza",
  defaults: {
    hull: { top: 0.2, bottom: 0.86 },
    turbines: [{ x: 0.715, y: 0.18, r: 0.2 }, { x: 0.715, y: 0.82, r: 0.2 }],
    move: [[0, -0.08], [2.2, 0.06, "linear"]],
    spin: 70,
    // silueta PNG de la biblioteca: el casco es la imagen; las turbinas giran dentro de sus huecos (catalogo.json → holes)
    sil: "carrier-flying", size: 1.15, x: 0.55, y: 0.5, blades: 14
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const dx = K.track(P.move, t) * W;
    const it = c.silItem(P.sil);
    if (it && it.holes && it.holes.length) {
      const h = P.size * H, cx0 = P.x * W + dx, cy0 = P.y * H;
      const b = K.silBox(it, cx0, cy0, h);
      let s = c.sil(P.sil, cx0, cy0, h, c.ink);
      it.holes.forEach((hole, j) => {
        const cx = b.x + hole.x * b.w, cy = b.y + hole.y * b.h, R = hole.r * b.h * 0.97;
        const rot = t * P.spin * (j % 2 ? -1 : 1), n = P.blades;
        for (let i = 0; i < n; i++) {
          const a0 = K.rad(rot + (i * 360) / n), a1 = K.rad(rot + (i * 360) / n + 11);
          s += K.poly([[cx + Math.cos(a0) * R * 0.3, cy + Math.sin(a0) * R * 0.3], [cx + Math.cos(a0) * R, cy + Math.sin(a0) * R],
            [cx + Math.cos(a1) * R, cy + Math.sin(a1) * R], [cx + Math.cos(a1) * R * 0.3, cy + Math.sin(a1) * R * 0.3]], c.ink);
        }
        s += K.circle(cx, cy, R * 0.34, c.ink);
      });
      return s;
    }
    const top = P.hull.top * H, bot = P.hull.bottom * H, mid = (top + bot) / 2;
    let s = "";
    // hull with nose and fins
    s += K.poly([[-0.2 * W, top], [0.48 * W, top], [0.5 * W, top - 0.12 * H], [0.535 * W, top - 0.12 * H], [0.56 * W, top],
      [0.64 * W, top], [0.66 * W, top - 0.06 * H], [0.8 * W, top - 0.06 * H], [0.86 * W, mid - 0.15 * H], [0.93 * W, mid - 0.13 * H],
      [0.96 * W, mid - 0.02 * H], [1.0 * W, mid - 0.02 * H], [1.0 * W, mid + 0.02 * H], [0.96 * W, mid + 0.02 * H], [0.93 * W, mid + 0.13 * H],
      [0.86 * W, mid + 0.15 * H], [0.8 * W, bot + 0.06 * H], [0.66 * W, bot + 0.06 * H], [0.64 * W, bot], [0.56 * W, bot],
      [0.535 * W, bot + 0.12 * H], [0.5 * W, bot + 0.12 * H], [0.48 * W, bot], [-0.2 * W, bot]], c.ink);
    // small hull details
    for (let i = 0; i < 6; i++) s += K.rect(0.868 * W + i * 0.012 * W, mid - 0.17 * H - (i % 2) * 0.02 * H, 0.006 * W, 0.03 * H, c.ink);
    P.turbines.forEach((tb, j) => {
      const cx = tb.x * W, cy = tb.y * H, R = tb.r * H;
      s += K.circle(cx, cy, R * 1.12, c.ink) + K.circle(cx, cy, R, c.paper);
      const n = 14, rot = t * P.spin * (j % 2 ? -1 : 1);
      for (let i = 0; i < n; i++) {
        const a = K.rad(rot + (i * 360) / n), b = K.rad(rot + (i * 360) / n + 11);
        s += K.poly([[cx + Math.cos(a) * R * 0.3, cy + Math.sin(a) * R * 0.3], [cx + Math.cos(a) * R * 1.01, cy + Math.sin(a) * R * 1.01],
          [cx + Math.cos(b) * R * 1.01, cy + Math.sin(b) * R * 1.01], [cx + Math.cos(b) * R * 0.3, cy + Math.sin(b) * R * 0.3]], c.ink);
      }
      s += K.circle(cx, cy, R * 0.34, c.ink);
    });
    return K.g(s, `translate(${K.f(dx)} 0)`);
  },
});

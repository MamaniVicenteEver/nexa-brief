/* windows — sala oscura con ventanales claros (mapa arriba, sillas abajo) y una figura en el panel derecho. */
Stencil.register("windows", {
  label: "Ventanales de sala",
  defaults: {
    panels: [{ x: 0.31, w: 0.065 }, { x: 0.395, w: 0.1 }, { x: 0.52, w: 0.15 }],
    side: { x: 0.7, w: 0.32 },
    bottom: 0.86,
    enter: [0.0, 0.9],
    map: { x: 0.49, y: 0.12, w: 0.34 },
    chairSil: "chair-office",
    figure: { shape: "bust-front", sil: "bust-front-woman", x: 0.86, h: 0.95, necklace: true }
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const k = K.ease.out(K.seg(t, P.enter[0], P.enter[1]));
    const dy = (1 - k) * H * 0.9;
    let s = "";
    const id = c.id + "-win";
    let clip = "";
    P.panels.forEach((p) => {
      const x = p.x * W, w = p.w * W, bot = P.bottom * H + dy, r = w / 2;
      clip += `<path d="M${K.f(x)} -10L${K.f(x + w)} -10L${K.f(x + w)} ${K.f(bot - r)}A${K.f(r)} ${K.f(r * 0.5)} 0 0 1 ${K.f(x)} ${K.f(bot - r)}Z"/>`;
    });
    s += `<clipPath id="${id}">${clip}</clipPath><g clip-path="url(#${id})">${K.rect(0, -10, W, H + 20, c.fill("paper"))}` +
      c.shape("world", P.map.x * W, P.map.y * H + dy * 0.4, P.map.w * W * 0.5, c.ink) +
      P.panels.map((p, i) => c.shape("chair", (p.x + p.w * 0.5) * W, P.bottom * H + dy - p.w * W * 0.35, (0.1 + i * 0.03) * H, c.ink, { sil: P.chairSil })).join("") + `</g>`;
    const sd = P.side;
    s += K.rect(sd.x * W, -10 + dy * 0.6, sd.w * W, H + 20, c.fill("paper"));
    const f = P.figure;
    s += c.shape(f.shape, f.x * W, H + 6 + dy * 0.6, f.h * H, c.ink, { sil: f.sil, silScale: f.silScale });
    if (f.necklace && !c.silItem(f.sil)) { // la silueta PNG ya trae su collar
      const sc = (f.h * H) / 200, nx = f.x * W, ny = H + 6 + dy * 0.6 - f.h * H;
      for (let i = 0; i < 9; i++) {
        const a = K.rad(200 + i * 17.5);
        s += K.circle(nx + Math.cos(a) * 22 * sc * -1, ny + 100 * sc - Math.sin(a) * 10 * sc + 14 * sc, 2.4 * sc, c.paper);
      }
      s += K.rect(nx + 36 * sc, ny + 128 * sc, 10 * sc, 5 * sc, c.paper);
    }
    return s;
  },
});

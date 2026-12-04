/* aim-shadow — figura que apunta, y al fondo una figura pequeña con sombra larga en línea. */
Stencil.register("aim-shadow", {
  label: "Apunta con sombra larga",
  defaults: {
    main: { pose: "aim", sil: "person-aim-woman", x: 0.53, y: 0.88, h: 0.74, flip: true, hair: "bun", build: "slim", rise: [[0, 0.1], [0.5, 0, "out"]] },
    block: { x: 0.455, y: 0.6, w: 0.15, h: 0.45 },
    small: { sil: "person-stand-woman", x: 0.74, y: 0.79, h: 0.27, hair: "bun", build: "slim" },
    shadow: [[0.74, 0.79], [0.86, 0.755], [0.705, 0.79]],
    floorLine: [0.47, 0.79, 0.74]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";
    const m = P.main, dy = K.track(m.rise, t) * H;
    s += c.fig(m.pose, { x: m.x * W, y: m.y * H + dy, h: m.h * H, fill: c.ink, flip: m.flip, hair: m.hair, build: m.build, sil: m.sil, silScale: m.silScale,
      props: [{ type: "pistol", hand: "front" }] });
    const b = P.block;
    // el bloque era el cuerpo de la figura vectorial; con silueta PNG (cuerpo completo) sobra
    if (b && !c.silItem(m.sil)) s += K.rect(b.x * W, b.y * H + dy, b.w * W, b.h * H, c.ink);
    const fl = P.floorLine;
    s += K.rect(fl[0] * W, fl[1] * H - 2, (fl[2] - fl[0]) * W, 4, c.ink);
    const sm = P.small;
    s += c.fig("stand", { x: sm.x * W, y: sm.y * H, h: sm.h * H, fill: c.ink, hair: sm.hair, build: sm.build, sil: sm.sil, silScale: sm.silScale });
    const sh = P.shadow.map((q) => [q[0] * W, q[1] * H]);
    s += `<polyline points="${K.pts([sh[0], sh[1], sh[2], sh[0]])}" fill="none" stroke="${c.ink}" stroke-width="4" stroke-linejoin="miter"/>`;
    return s;
  },
});

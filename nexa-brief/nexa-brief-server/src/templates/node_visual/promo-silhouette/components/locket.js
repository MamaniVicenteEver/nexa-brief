/* locket — relicario/brújula que se abre y muestra un retrato; al final se balancea y sale. */
Stencil.register("locket", {
  label: "Relicario con retrato",
  defaults: {
    x: 0.5, y: 0.66, r: 0.19,
    portrait: "head-profile-bun",
    portraitSil: "bust-profile-woman-bun",
    open: [0.05, 0.6],
    exit: [2.35, 3.0],
    letters: ["N", "E", "S", "W"]
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const cx = P.x * W, cy = P.y * H, R = P.r * H;
    const op = K.ease.outBack(K.seg(t, P.open[0], P.open[1]));
    const ex = K.ease.in(K.seg(t, P.exit[0], P.exit[1]));
    let s = "";
    // chain loop
    s += `<path d="M${K.f(cx - R * 0.15)} ${K.f(cy + R * 1.02)}c${K.f(-R * 0.5)} ${K.f(R * 0.2)} ${K.f(-R * 0.3)} ${K.f(R * 0.5)} ${K.f(R * 0.1)} ${K.f(R * 0.42)}c${K.f(R * 0.4)} ${K.f(-R * 0.06)} ${K.f(R * 0.5)} ${K.f(R * 0.2)} ${K.f(R * 0.25)} ${K.f(R * 0.3)}" fill="none" stroke="${c.ink}" stroke-width="${K.f(R * 0.09)}" stroke-linecap="round"/>`;
    // base: compass
    s += K.ellipse(cx, cy + R * 0.12, R * 1.05, R * 0.86, c.ink);
    s += K.ellipse(cx, cy, R * 1.0, R * 0.8, c.ink);
    s += K.ellipse(cx, cy, R * 0.78, R * 0.6, c.paper);
    s += K.ellipse(cx, cy, R * 0.68, R * 0.5, "none", { stroke: c.ink, "stroke-width": R * 0.025 });
    for (let i = 0; i < 16; i++) {
      const a = K.rad(i * 22.5), rr = i % 2 ? 0.18 : 0.5;
      s += K.line(cx, cy, cx + Math.cos(a) * R * rr, cy + Math.sin(a) * R * rr * 0.76, c.ink, i % 2 ? 1.5 : 2.5);
    }
    const ty = c.theme;
    P.letters.forEach((L, i) => {
      const a = K.rad(-90 + i * 90), lx = cx + Math.cos(a) * R * 0.56, ly = cy + Math.sin(a) * R * 0.43;
      s += `<text x="${K.f(lx)}" y="${K.f(ly + R * 0.05)}" text-anchor="middle" font-family="Barlow Condensed, sans-serif" font-weight="700" font-size="${K.f(R * 0.15)}" fill="${c.ink}">${L}</text>`;
    });
    // hinge
    s += K.rect(cx - R * 0.16, cy - R * 0.95, R * 0.32, R * 0.22, c.ink);
    // lid with portrait (scaleY opens from the hinge)
    const lidCy = cy - R * 1.62, lidR = R * 0.82;
    let lid = K.circle(cx, lidCy, lidR, c.ink) + K.circle(cx, lidCy, lidR * 0.8, c.paper);
    const id = c.id + "-lid";
    lid += `<clipPath id="${id}"><circle cx="${K.f(cx)}" cy="${K.f(lidCy)}" r="${K.f(lidR * 0.8)}"/></clipPath>`;
    lid += `<g clip-path="url(#${id})">${c.shape(P.portrait, cx + lidR * 0.05, lidCy + lidR * 0.85, lidR * 1.45, c.ink, { flip: true, sil: P.portraitSil, silFlip: P.portraitSilFlip })}</g>`;
    s += K.g(lid, `translate(0 ${K.f(cy - R * 0.9)}) scale(1 ${K.scalar(op)}) translate(0 ${K.f(-(cy - R * 0.9))})`);
    return K.g(s, `translate(${K.f(-ex * W * 0.45)} ${K.f(ex * H * 0.35)}) rotate(${K.f(-ex * 55 + Math.sin(t * 2.2) * 2)} ${K.f(cx)} ${K.f(cy)})`);
  },
});

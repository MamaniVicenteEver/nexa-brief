/* shard-star — el negro entra en rayos hacia una estrella; quedan astillas claras alrededor de la estrella. */
Stencil.register("shard-star", {
  label: "Astillas con estrella",
  defaults: {
    seed: 5,
    star: { x: 0.25, y: 0.5, r: 0.2, at: 0.95 },
    burst: [[0, 3.0], [0.5, 2.2, "out"], [1.4, 0.85, "inOut"], [2.6, 0.42, "inOut"], [3.0, 0.4]],
    spikes: 22,
    rightShort: 0.55,
    pieces: 18
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    const r = K.rng(P.seed);
    const sx = P.star.x * W, sy = P.star.y * H;
    const R = K.track(P.burst, t) * H;
    let s = K.rect(0, 0, W, H, c.ink);
    // jagged burst of light that shrinks toward the star
    const pts = [];
    for (let i = 0; i < P.spikes * 2; i++) {
      const a = (i / (P.spikes * 2)) * Math.PI * 2 + (r() - 0.5) * 0.12;
      const right = Math.max(0, Math.cos(a)) * P.rightShort;
      const rr = (i % 2 ? R * (0.32 + r() * 0.12) : R * (0.6 + r() * 0.55)) * (1 - right);
      pts.push([sx + Math.cos(a) * rr * 1.3, sy + Math.sin(a) * rr]);
    }
    s += K.poly(pts, c.fill("paper"));
    // loose shards around
    for (let i = 0; i < P.pieces; i++) {
      const a = Math.PI * (0.35 + r() * 1.3), d0 = R * (0.5 + r() * 0.6), sz = (0.015 + r() * 0.045) * H;
      const k = K.ease.out(K.seg(t, P.star.at, P.star.at + 1.8));
      const x = sx + Math.cos(a) * d0 * (1 + k * 0.5) * 1.3, y = sy + Math.sin(a) * d0 * (1 + k * 0.5);
      s += K.g(K.poly([[0, -sz], [sz * 0.5, sz * 0.7], [-sz * 0.9, sz * 0.2]], c.paper), `translate(${K.f(x)} ${K.f(y)}) rotate(${K.f(r() * 360 + k * 60)})`);
    }
    const ks = K.ease.outBack(K.seg(t, P.star.at, P.star.at + 0.4));
    if (ks > 0) s += K.circle(sx, sy, P.star.r * H * ks * 1.12, c.ink) + K.star(sx, sy, P.star.r * H * ks, c.paper);
    return s;
  },
});

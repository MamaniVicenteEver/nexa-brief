/* _plantilla — punto de partida para un componente nuevo. NO está en data/components.json, así que el motor no la carga.
   Copiar a components/<tipo>.js, cambiar el tipo y seguir COMPONENTES.md y DESIGN.md.

   Primera línea del comentario: "<tipo> — qué dibuja y cómo se mueve, en una frase". */
Stencil.register("plantilla", {
  label: "Nombre corto en español",
  defaults: {
    // Posiciones en fracción del cuadro (0..1). Tamaños en fracción del alto (c.H).
    subject: { x: 0.62, y: 0.86, h: 0.6 },
    // Colores siempre por rol: "ink", "paper", "accent", "detail". Nunca "#rrggbb".
    color: "ink",
    // Entrada: segundos locales de la escena [inicio, fin].
    enter: [0.0, 0.6],
    // Cámara: pistas de claves [[t, valor, "curva"]]. Deriva lenta, 5 a 12 %.
    zoom: [[0, 1], [4, 1.08, "linear"]],
    focus: [0.62, 0.6],
  },
  render(c) {
    const K = c.K, W = c.W, H = c.H, P = c.P, t = c.t;
    let s = "";

    // 1. Entorno geométrico (opcional): bloques y diagonales en ink o paper.
    s += K.poly([[0, 0.86 * H], [0.42 * W, 0.8 * H], [0.36 * W, H + 10], [-10, H + 10]], c.ink);

    // 2. Protagonista: una silueta de un solo color. Entrada con "out" (o "outBack" solo para estrellas y emblemas).
    const k = K.ease.out(K.seg(t, P.enter[0], P.enter[1]));
    s += c.fig("stand", {
      x: P.subject.x * W,
      y: P.subject.y * H + (1 - k) * 0.2 * H,
      h: P.subject.h * H,
      fill: c.c(P.color),
      build: "hero",
    });

    // 3. Cámara: una sola, al final, envolviendo todo.
    return c.cam(s, K.track(P.zoom, t), P.focus[0] * W, P.focus[1] * H);
  },
});

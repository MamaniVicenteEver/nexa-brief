(function () {
  const K = Kit, B = K.binary;
  const { clamp, lerp, prog } = K;
  const tau = Math.PI * 2;
  const bit = (x, y, seed, a = 1, glyphScale = 1.44, s = 2) =>
    ({ x, y, g: K.hash(seed) % 2, a, s, c: 1, glyphScale });

  function line(G, ax, ay, bx, by, alpha, width = 1) {
    G.save();
    G.globalAlpha = clamp(alpha);
    G.strokeStyle = "#fff";
    G.lineWidth = width;
    G.beginPath();
    G.moveTo(ax, ay);
    G.lineTo(bx, by);
    G.stroke();
    G.restore();
  }

  function heading(ctx, text, x, y, width, alpha, size) {
    if (text) B.mono(ctx.g.top, text, x, y, { u: ctx.stage.u, size, weight: 800, color: "#fff", alpha, maxWidth: width });
  }

  K.register({
    name: "binary.grid", tags: ["cantidad", "iteración", "versiones"], layer: "main",
    summary: "Un tablero modular ensambla y enciende copias de un objeto. Un contador sigue cómo crece el conjunto.",
    example: { icon: "waves", count: 12, label: "ESTACIONES DE RELEVO", revealSec: 3.2 },
    params: {
      icon: { type: "icon", default: "bulb", doc: "Forma repetida." },
      count: { type: "number", default: 12, min: 2, max: 40, doc: "Cuántas copias." },
      label: { type: "string", default: "", doc: "Rótulo del contador (vacío = sin contador)." },
      revealSec: { type: "number", default: 2.4, doc: "Segundos hasta mostrar todas las copias." },
      morph: { type: "number", default: 0.9, doc: "Segundos de armado de cada copia." },
    },
    create(ctx, p) {
      const { u, cx, portrait, content: c } = ctx.stage, G = ctx.g.top;
      const n = Math.round(p.count);
      const cols = Math.min(n, Math.round(Math.sqrt(n * (portrait ? 0.72 : 1.50))));
      const rows = Math.ceil(n / cols);
      const gap = u * 1.1, top = c.y + c.h * (p.label ? 0.24 : 0.08);
      const h = (c.y + c.h - top - gap * (rows - 1)) / rows;
      const w = (c.w - gap * (cols - 1)) / cols;
      const cards = Array.from({ length: n }, (_, i) => {
        const row = Math.floor(i / cols), col = i % cols;
        const x = c.x + col * (w + gap), y = top + row * (h + gap);
        const showIndex = h >= u * 10 && w >= u * 10;
        const iconH = h * (showIndex ? 0.65 : 0.84);
        const side = Math.min(w * 0.89, iconH);
        const bx = { x: -side / 2, y: -side / 2, w: side, h: side };
        const points = B.sampleShape((g, ww, hh) => B.drawIcon(g, p.icon, ww, hh), bx, {
          cell: Math.min(u * 1.38, side * 0.15), jitter: 0.04, edge: true, res: 100,
        }).map(q => ({ ...q, c: 1, s: q.s ? 2 : 1, a: q.s ? 1 : 0.89,
          glyphScale: Math.min(1.30, side / (u * 9)) }));
        return { x, y, iconH, showIndex, points };
      });
      const morph = Math.max(0.08, p.morph);
      const step = Math.max(0, p.revealSec - morph) / (n - 1);
      return { render(lt, beat) {
        if (lt < 0 || lt >= beat.dur) return;
        const a = prog(lt, 0, 0.24), activated = Math.min(n, 1 + Math.floor(lt / (step || 0.01)));
        if (p.label) {
          if (portrait) {
            heading(ctx, p.label, cx, c.y + u * 2.6, c.w, a, 2.65);
            heading(ctx, String(activated).padStart(2, "0"), cx, c.y + c.h * 0.151, c.w, a, 6.0);
          } else {
            heading(ctx, p.label, c.x + c.w * 0.28, c.y + c.h * 0.112, c.w * 0.54, a, 3.25);
            heading(ctx, String(activated).padStart(2, "0"), c.x + c.w * 0.91, c.y + c.h * 0.112, c.w * 0.18, a, 5.8);
          }
        }
        cards.forEach(({ x, y, iconH, showIndex, points }, i) => {
          const q = prog(lt, i * step, morph, "out");
          const signal = Math.sin(Math.PI * q);
          G.save();
          G.fillStyle = q ? "#131313" : "#090909";
          G.globalAlpha = a;
          G.fillRect(x, y, w, h);
          G.strokeStyle = "#fff";
          G.lineWidth = Math.max(1, u * 0.14);
          G.globalAlpha = a * (0.19 + q * 0.28 + signal * 0.38);
          G.strokeRect(x, y, w, h);
          G.restore();
          line(G, x, y + h, x + w * q, y + h, a * (0.30 + signal * 0.62), Math.max(1, u * 0.22));
          if (!q) return;
          B.drawPts(G, points, x + w / 2, y + iconH * 0.60, { alpha: a * q, scale: lerp(0.64, 1, q) }, ctx);
          if (showIndex) heading(ctx, String(i + 1).padStart(2, "0"), x + w / 2, y + h * 0.86, w * 0.70, a * q * 0.80, 1.47);
        });
      } };
    },
  });

  K.register({
    name: "binary.tunnel", tags: ["transición", "profundidad", "tiempo"], layer: "main",
    summary: "Anillos de 0 y 1 avanzan hacia la cámara. Una onda de luz recorre la profundidad y mantiene despejado el centro.",
    example: { rings: 14, text: "A TRAVÉS DEL TIEMPO" },
    params: {
      rings: { type: "number", default: 14, min: 4, max: 30, doc: "Cantidad de anillos." },
      speed: { type: "number", default: 0.06, doc: "Velocidad de avance (zoom por segundo)." },
      text: { type: "string", default: "", doc: "Texto en el centro (opcional)." },
      morph: { type: "number", default: 1.2, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const { cx, cy, W, H, u } = ctx.stage, out = [];
      const outer = Math.hypot(W, H) * 0.53;
      const inner = u * (p.text ? 18 : 4);
      const rings = Math.round(p.rings);
      for (let k = 0; k < rings; k++) {
        const depth = k / (rings - 1);
        const radius = lerp(inner, outer, Math.pow(depth, 1.68));
        const n = Math.max(18, Math.round(tau * radius / lerp(u * 1.65, u * 3.35, depth)));
        for (let i = 0; i < n; i++) {
          const angle = i / n * tau + k * 0.1;
          out.push({ ...bit(cx + Math.cos(angle) * radius, cy + Math.sin(angle) * radius,
            k * 311 + i, lerp(0.43, 0.97, depth), lerp(0.86, 1.42, depth), depth < 0.28 ? 1 : 2), grp: k });
        }
      }
      return B.pack(out, ctx.family.binary.N);
    },
    groupAlpha(lt, b, p) {
      const rings = Math.round(p.rings), t = Math.max(0, lt) * (0.42 + Math.abs(p.speed));
      return Array.from({ length: rings }, (_, k) => {
        const phase = ((t - k / rings) % 1 + 1) % 1;
        return 0.57 + 0.43 * Math.pow(Math.sin(Math.PI * phase), 9);
      });
    },
    motion: (lt, b) => ({ s: Math.max(0.30, 1 + lt * (b.params?.speed ?? 0.06)), r: lt * 0.064 }),
    create(ctx, p) {
      const { cx, cy, u, content: c } = ctx.stage;
      return { render(lt, b) {
        if (lt < 0 || lt >= b.dur) return;
        heading(ctx, p.text, cx, cy, Math.min(c.w * 0.88, u * 31.6), prog(lt, 0.36, 0.65), 2.6);
      } };
    },
  });

  function trace(a, b, c, d, t) {
    const s = 1 - t;
    return [
      s ** 3 * a[0] + 3 * s ** 2 * t * b[0] + 3 * s * t ** 2 * c[0] + t ** 3 * d[0],
      s ** 3 * a[1] + 3 * s ** 2 * t * b[1] + 3 * s * t ** 2 * c[1] + t ** 3 * d[1],
    ];
  }

  K.register({
    name: "binary.rays", tags: ["opciones", "caminos", "contradicción", "pulso"], layer: "main",
    summary: "Un pulso viaja por circuitos de 0 y 1 hasta terminales visibles. El trazado puede ramificarse, cruzarse o abrirse alrededor del origen.",
    example: { mode: "fan", count: 7, highlight: 4, label: "UNA SEÑAL, SIETE RUTAS", drawSec: 2.25 },
    params: {
      mode: { type: "enum", options: ["fan", "x", "burst"], default: "fan", doc: "fan = ramificación, x = cruce, burst = salida radial." },
      count: { type: "number", default: 10, min: 2, max: 36, doc: "Cantidad de rutas (fan/burst)." },
      highlight: { type: "number", default: -1, doc: "Índice de la ruta resaltada (-1 = ninguna)." },
      label: { type: "string", default: "", doc: "Rótulo de la escena." },
      drawSec: { type: "number", default: 1.4, doc: "Segundos en desplegarse." },
      morph: { type: "number", default: 0.6, doc: "Segundos de entrada del origen." },
    },
    create(ctx, p) {
      const { cx, u, portrait, content: c } = ctx.stage, G = ctx.g.top;
      const n = p.mode === "x" ? 2 : Math.round(p.count);
      const x = f => c.x + f * c.w, y = f => c.y + f * c.h;
      const origin = p.mode !== "fan" ? [cx, y(0.56)] : portrait ? [cx, y(0.23)] : [x(0.09), y(0.54)];
      const routes = Array.from({ length: n }, (_, i) => {
        const f = i / (n - 1);
        if (p.mode === "x") {
          const a = [x(portrait ? 0.16 : 0.23), y(i ? 0.86 : 0.23)];
          const d = [x(portrait ? 0.84 : 0.77), y(i ? 0.23 : 0.86)];
          return [a, [x(0.44), a[1]], [x(0.56), d[1]], d];
        }
        if (p.mode === "burst") {
          const angle = i / n * tau;
          const radial = (r, turn = 0) => [origin[0] + Math.cos(angle + turn) * c.w * 0.43 * r, origin[1] + Math.sin(angle + turn) * c.h * 0.37 * r];
          return [radial(0.13), radial(0.42, 0.34), radial(0.69, 0.32), radial(1)];
        }
        if (portrait) {
          const end = x(0.06 + 0.88 * f);
          return [[cx + (end - cx) * 0.08, y(0.28)], [cx, y(0.48)], [end, y(0.56)], [end, y(0.89)]];
        }
        const end = y(0.17 + 0.76 * f);
        return [[x(0.13), origin[1] + (end - origin[1]) * 0.08], [x(0.38), origin[1]], [x(0.55), end], [x(0.92), end]];
      }).map((nodes, index) => {
        const [a, b, c, d] = nodes;
        const length = Math.hypot(d[0] - a[0], d[1] - a[1]);
        const steps = Math.max(1, Math.ceil(length / (u * (n > 15 ? 2.55 : 2.18))));
        const points = Array.from({ length: steps + 1 }, (_, k) => {
          const t = k / steps;
          return bit(...trace(a, b, c, d, t), index * 131 + k, 1, n > 16 ? 1.08 : 1.42, n > 20 ? 1 : 2);
        });
        return { points, a, d, crest: points.map(q => ({ ...q, glyphScale: q.glyphScale * 1.48 })) };
      });
      return { render(lt, beat) {
        if (lt < 0 || lt >= beat.dur) return;
        const a = prog(lt, 0.04, Math.max(0.15, p.morph)), r = u * (n > 15 ? 1.02 : 1.56);
        heading(ctx, p.label, cx, y(0.052), c.w, a, portrait ? 2.5 : 3.4);
        B.ring(G, ...origin, u * 3.55, { color: "#fff", alpha: a * 0.76, width: Math.max(1, u * 0.17) });
        if (p.mode !== "x") B.drawPts(G, [bit(...origin, 1, 1, 2.12)], 0, 0, { alpha: a }, ctx);
        routes.forEach(({ points, crest, a: start, d: end }, i) => {
          const selected = i === p.highlight;
          const q = prog(lt, i / n * p.drawSec * 0.24, Math.max(0.15, p.drawSec * 0.76), "inOut");
          const shown = Math.ceil(q * points.length);
          const pulseTime = Math.max(0.15, p.drawSec);
          const cycle = ((lt - pulseTime - i / n * 0.5) % 1.9 + 1.9) % 1.9;
          const pulse = Math.floor(cycle / 1.56 * points.length);
          const traveling = lt > pulseTime && (selected || p.highlight < 0 || p.highlight >= n);
          if (shown) {
            G.save();
            G.globalAlpha = a * (selected ? 0.35 : 0.14);
            G.lineWidth = Math.max(1, u * (selected ? 0.23 : 0.12));
            G.strokeStyle = "#fff";
            G.beginPath();
            G.moveTo(start[0], start[1]);
            for (let k = 1; k < shown; k++) G.lineTo(points[k].x, points[k].y);
            G.stroke();
            G.restore();
          }
          B.drawPts(G, points.slice(0, shown), 0, 0, { alpha: a * (selected ? 0.88 : 0.60) }, ctx);
          if (traveling) B.drawPts(G, crest.slice(Math.max(0, pulse - 3), pulse + 1), 0, 0, { alpha: a }, ctx);
          const hit = traveling && pulse >= points.length && pulse < points.length + 6;
          const alpha = a * (0.20 + q * (selected || hit ? 0.78 : 0.44));
          if (p.mode === "fan" && n <= 9) {
            G.save();
            G.globalAlpha = alpha;
            G.fillStyle = selected ? "#fff" : "#101010";
            G.strokeStyle = "#fff";
            G.lineWidth = Math.max(1, u * 0.13);
            const [tx, ty] = end;
            G.fillRect(tx - u * 2.2, ty - u * 2.0, u * 4.4, u * 4.0);
            G.strokeRect(tx - u * 2.2, ty - u * 2.0, u * 4.4, u * 4.0);
            G.restore();
            B.mono(G, String(i + 1), tx, ty, { u, size: 1.45, weight: 750, color: selected ? "#000" : "#fff",
              alpha, maxWidth: u * 3.5 });
          } else {
            B.ring(G, ...end, r, { color: "#fff", alpha, width: Math.max(1, u * 0.15) });
          }
          if (p.mode === "x") B.ring(G, ...start, r, { color: "#fff", alpha });
        });
      } };
    },
  });

  function bubbleBox(ctx, p) {
    return B.boxIn(ctx, p.size, ctx.stage.portrait ? 1.35 : 1.95);
  }

  K.register({
    name: "binary.bubble", tags: ["diálogo", "pregunta", "espera"], layer: "main",
    summary: "Globo de diálogo trazado en dígitos blancos. Admite una frase corta o tres marcas animadas de espera.",
    example: { text: "¿ALGUIEN\nNOS ESCUCHA?", size: 0.90 },
    params: {
      text: { type: "string", default: "", doc: "Texto dentro del globo. Usa un salto de línea para separar frases o déjalo vacío para mostrar espera." },
      size: { type: "number", default: 0.6, min: 0.3, max: 1, doc: "Fracción del contenido." },
      morph: { type: "number", default: 0.9, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const { u } = ctx.stage, bx = bubbleBox(ctx, p);
      const x = f => bx.x + bx.w * f, y = f => bx.y + bx.h * f;
      const v = (ax, ay) => [x(ax), y(ay)];
      const knots = [
        [v(0.15, 0.04), v(0.37, 0.04), v(0.63, 0.04), v(0.85, 0.04)],
        [v(0.85, 0.04), v(1.04, 0.04), v(1.04, 0.84), v(0.85, 0.84)],
        [v(0.85, 0.84), v(0.67, 0.84), v(0.48, 0.84), v(0.33, 0.84)],
        [v(0.33, 0.84), v(0.29, 0.91), v(0.23, 0.98), v(0.16, 1)],
        [v(0.16, 1), v(0.18, 0.95), v(0.20, 0.92), v(0.20, 0.84)],
        [v(0.20, 0.84), v(0.18, 0.84), v(0.16, 0.84), v(0.15, 0.84)],
        [v(0.15, 0.84), v(-0.04, 0.84), v(-0.04, 0.04), v(0.15, 0.04)],
      ];
      const samples = knots.flatMap(nodes => Array.from({ length: 35 }, (_, i) => trace(...nodes, i / 35)));
      const points = [];
      let remainder = 0;
      for (let i = 1; i < samples.length; i++) {
        const [ax, ay] = samples[i - 1], [bx, by] = samples[i];
        const distance = Math.hypot(bx - ax, by - ay);
        for (; remainder < distance; remainder += u * 1.92) {
          const f = remainder / distance;
          points.push(bit(lerp(ax, bx, f), lerp(ay, by, f), points.length));
        }
        remainder -= distance;
      }
      return B.pack(points.map((q, i) => ({ ...q, o: i / points.length })), ctx.family.binary.N);
    },
    reveal: (lt, b, p) => prog(lt, 0, Math.max(0.1, p.morph * 1.28), "out") + 0.001,
    create(ctx, p) {
      const { u, cx, portrait } = ctx.stage, G = ctx.g.top, box = bubbleBox(ctx, p);
      const wordsPerLine = Math.max(5, Math.floor(box.w / (u * 2.2)));
      const lines = String(p.text || "").trim().split(/\n/).flatMap(paragraph => {
        const rows = [""];
        for (const word of paragraph.trim().split(/\s+/)) {
          const last = rows.at(-1);
          if (last && last.length + word.length + 1 > wordsPerLine) rows.push(word);
          else rows[rows.length - 1] = last ? last + " " + word : word;
        }
        return rows;
      });
      const cy = box.y + box.h * 0.43, spacing = Math.min(u * 6.2, box.h * 0.61 / Math.max(1, lines.length));
      const size = Math.min(portrait ? 3.4 : 3.85, spacing / (u * 1.48));
      return { render(lt, b) {
        if (lt < 0 || lt >= b.dur) return;
        if (p.text) {
          lines.forEach((row, i) => {
            const q = prog(lt, Math.min(0.75, p.morph * 0.7) + i * 0.1, 0.50);
            heading(ctx, row, cx, cy + (i - (lines.length - 1) / 2) * spacing + (1 - q) * u * 1.7,
              box.w * 0.77, q, size);
          });
          return;
        }
        const a = prog(lt, 0.24, 0.6);
        for (let k = 0; k < 3; k++) {
          const pulse = Math.pow(Math.max(0, Math.sin(lt * 3.6 - k * 1.27)), 1.7);
          const x = cx + (k - 1) * u * 6;
          const y = cy - pulse * u * 1.1;
          B.drawPts(G, [bit(x, y, k, 0.48 + pulse * 0.52, 1.90 + pulse * 0.55)], 0, 0, { alpha: a }, ctx);
        }
      } };
    },
  });

  K.register({
    name: "binary.floor", tags: ["espacio", "vacío", "cierre"], layer: "main",
    summary: "Un piso en perspectiva de 0 y 1 fluye desde el horizonte. Los dígitos aumentan de tamaño hacia el primer plano.",
    example: { text: "¿QUÉ QUEDÓ DESPUÉS?" },
    params: {
      text: { type: "string", default: "", doc: "Texto flotando sobre el horizonte." },
      speed: { type: "number", default: 0.35, doc: "Velocidad del piso hacia la cámara. Cero lo deja quieto y un valor negativo invierte el avance." },
      morph: { type: "number", default: 1.2, doc: "Segundos de armado." },
    },
    create(ctx, p) {
      const { W, H, u, cx, portrait, content: c } = ctx.stage, G = ctx.g.top;
      const hz = H * (portrait ? 0.47 : 0.53), lanes = portrait ? 15 : 25, rows = 25;
      const depth = H - hz;
      const focal = W * (portrait ? 0.89 : 0.93);
      const phases = Array.from({ length: rows }, (_, i) => i / rows);
      return { render(lt, b) {
        if (lt < 0 || lt >= b.dur) return;
        const a = prog(lt, 0, Math.max(0.13, p.morph));
        const advance = lt * p.speed * 0.52;
        const surface = [];
        phases.forEach((phase, i) => {
          const t = ((phase + advance) % 1 + 1) % 1;
          const z = t ** 2.55;
          const y = hz + depth * z;
          const spread = focal * (0.058 + z * 1.9);
          const brightness = Math.min(z * 3, 1) * Math.min(1, (1 - t) * 13);
          for (let k = 0; k < lanes; k++) {
            const lane = k / (lanes - 1) - 0.5, x = cx + spread * lane;
            if (x < -u || x > W + u) continue;
            const anchor = k === Math.floor(lanes / 2) || k % (portrait ? 5 : 6) === 0;
            surface.push(bit(x, y, i * 77 + k, brightness * (anchor ? 0.98 : 0.65),
              lerp(0.52, 1.76, z), z < 0.26 ? 0 : z < 0.57 ? 1 : 2));
          }
        });
        for (const sign of [-1, 1]) {
          line(G, cx, hz, cx + sign * W * 0.33, H, a * 0.20);
          line(G, cx, hz, cx + sign * W * 0.53, H, a * 0.10);
        }
        line(G, cx - W * 0.19, hz, cx + W * 0.19, hz, a * 0.27);
        B.drawPts(G, surface, 0, 0, { alpha: a }, ctx);
        heading(ctx, p.text, cx, hz - u * 8.3, c.w * 0.97, a, portrait ? 3.35 : 4.2);
      } };
    },
  });
})();

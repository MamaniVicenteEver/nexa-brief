(function () {
  const B = Kit.binary;
  const { register, dot, line, arc, rate, rows, num, list, text, number, image } = B.explain;
  const { clamp, lerp } = Kit;

  register("threshold", "Una lectura recorre una escala de 0 y 1. Al cruzar el umbral, cambia el estado y la marca permanece visible.", ["umbral", "medición", "estado"],
    { title: "MONITOREO DEL RÍO · EJEMPLO", start: 43, end: 88, threshold: 75, max: 100, unit: "CM", normal: "NIVEL ESTABLE", alert: "SUPERA EL UMBRAL" },
    { start: number("Lectura inicial.", 43, 0), end: number("Lectura final.", 88, 0), threshold: number("Lectura que activa el cambio.", 75, 0),
      max: number("Máximo de la escala.", 100, 1), unit: text("Unidad de medida."),
      normal: text("Estado por debajo del límite.", "DENTRO DEL LÍMITE"), alert: text("Estado al alcanzar el límite.", "UMBRAL ALCANZADO") },
    (d, p) => {
      const start = Math.max(0, num(p.start)), end = Math.max(0, num(p.end));
      const limit = Math.max(0, num(p.threshold));
      const max = Math.max(1, num(p.max, 100), start, end, limit);
      const cy = d.y(0.59), x = v => d.x(0.07 + 0.86 * v / max);
      const gauge = [-1, 0, 1].flatMap(i => line(x(0), cy + i * d.u * 2.15, x(max), cy + i * d.u * 2.15, d.u * 2.1, i * 100 + 110));
      return t => {
        const value = Math.round(lerp(start, end, rate(t, 0.12, 0.77)) * 10) / 10;
        const high = value >= limit;
        const w = d.u * 5.8;
        d.label(value + (p.unit ? " " + p.unit : ""), d.x(0.5), d.y(0.34), { size: 11.6, weight: 900, mono: false });
        d.digits(gauge, 0.18);
        d.digits(gauge.filter(q => q.x <= x(value)), 0.98);
        d.rule(x(limit), cy - w, x(limit), cy + w, 0.97, 0.3);
        d.label("UMBRAL " + limit, Math.min(d.x(0.84), Math.max(d.x(0.16), x(limit))), cy + d.u * 9, { alpha: 0.82, max: d.c.w * 0.30 });
        d.rect(d.box(0.12, 0.806, 0.88, 0.949), high ? 0.86 : 0.25, high ? "#262626" : "#0a0a0a");
        d.label(high ? p.alert : p.normal, d.x(0.5), d.y(0.878), { size: 3.3, max: d.c.w * 0.69, weight: 850 });
      };
    });

  register("resonance", "Expande ondas de dígitos desde un emisor y activa un receptor al llegar la primera. Explica propagación y recepción.", ["ondas", "propagación", "distancia"],
    { title: "CÓMO VIAJA UNA ONDA", source: "EMISOR", receiver: "RECEPTOR", distance: "MAYOR DISTANCIA · MAYOR DEMORA", pulses: 4 },
    { source: text("Nombre del emisor.", "EMISOR"), receiver: text("Nombre del receptor.", "RECEPTOR"),
      distance: text("Nota breve sobre lo que explica la onda."), pulses: number("Cantidad de ondas, de dos a cinco.", 4, 2, 5) },
    (d, p) => {
      const portrait = d.portrait, x = d.x(portrait ? 0.50 : 0.34), y = d.y(portrait ? 0.39 : 0.52);
      const rx = d.x(portrait ? 0.50 : 0.72), ry = d.y(portrait ? 0.74 : 0.52);
      const reach = Math.hypot(rx - x, ry - y);
      const pulses = Math.round(Math.max(2, Math.min(5, num(p.pulses, 4))));
      const limit = reach * 1.21;
      return t => {
        d.rule(x, y, rx, ry, 0.22);
        for (let i = 0; i < pulses; i++) {
          const phase = clamp((t - 0.11 - i * 0.12) / 0.57);
          if (!phase || phase >= 1) continue;
          const radius = limit * phase;
          const points = arc(x, y, radius, radius, Math.max(10, Math.ceil(radius * 6.28 / (d.u * 2.65))))
            .filter(q => q.x >= d.x(0.03) && q.x <= d.x(0.97) && q.y >= d.y(0.125) && q.y <= d.y(0.85));
          d.digits(points, clamp(phase * 12) * (1 - phase * 0.74));
        }
        const arrival = rate(t, 0.11 + 0.57 * reach / limit, 0.68);
        d.ring(x, y, d.u * 4.8, 0.88);
        d.digits([dot(x, y, 0, 1, 2.13)]);
        d.ring(rx, ry, d.u * 4.3, 0.28 + arrival * 0.72);
        d.digits([dot(rx, ry, 1, 1, 2.13)], 0.25 + arrival * 0.75);
        d.tag(p.source, x, y - d.u * 7.7, { max: d.c.w * 0.26 });
        d.tag(p.receiver, rx, ry + d.u * 7.7, { max: d.c.w * 0.26 });
        d.label(p.distance, d.x(0.5), d.y(0.958), { size: 2.45, alpha: arrival });
      };
    });

  register("shutter", "Alterna dos imágenes en glifos por bandas escalonadas. Hace visible un cambio de estado en un mismo cuadro.", ["archivo", "transición", "reemplazo"],
    { title: "BERLÍN · DOS MOMENTOS", before: "assets/media/mauerbau.jpg", after: "assets/media/mauerspecht.jpg",
      beforeLabel: "LEVANTAR EL MURO", afterLabel: "DESMONTAR EL MURO", stripes: 7 },
    { before: image("Imagen inicial."), after: image("Imagen que aparece al cambiar las bandas."),
      beforeLabel: text("Rótulo de la primera imagen."), afterLabel: text("Rótulo de la segunda imagen."),
      stripes: number("Número de bandas alternadas.", 7, 4, 10) },
    (d, p) => {
      const box = d.box(0.04, 0.14, 0.96, 0.83);
      // Match apertures for both images even when the archival originals have different ratios.
      const imgA = d.ctx.img(p.before), imgB = d.ctx.img(p.after);
      const a = imgA ? B.imageBounds(imgA, box) : box, b = imgB ? B.imageBounds(imgB, box) : box;
      const count = Math.round(Math.max(4, Math.min(10, num(p.stripes, 7))));
      const segment = (pts, pos) => Array.from({ length: count }, (_, i) =>
        pts.filter(q => Math.min(count - 1, Math.floor((q.y - pos.y) / pos.h * count)) === i));
      const before = segment(d.photo(p.before, box), a), after = segment(d.photo(p.after, box), b);
      return t => {
        d.rect(box, 0.46, "#080808");
        for (let i = 0; i < count; i++) {
          const start = 0.29 + i * 0.28 / count;
          const f = rate(t, start, start + 0.23);
          const left = i % 2 === 0;
          const remain = 1 - f;
          const posA = left ? a.x + a.w * remain : a.x + a.w * f;
          const posB = left ? b.x + b.w * remain : b.x + b.w * f;
          d.digits(before[i].filter(q => left ? q.x <= posA : q.x >= posA));
          d.digits(after[i].filter(q => left ? q.x > posB : q.x < posB));
          if (f > 0 && f < 1) {
            const y = b.y + b.h * i / count;
            d.rule(posB, y, posB, y + b.h / count, Math.sin(Math.PI * f), 0.27);
          }
        }
        const flip = rate(t, 0.51, 0.61);
        d.label(p.beforeLabel, d.x(0.5), d.y(0.92), { size: 2.8, alpha: 1 - flip });
        d.label(p.afterLabel, d.x(0.5), d.y(0.92), { size: 2.8, alpha: flip });
      };
    });

  register("splitPath", "Explora tres ramas de una decisión. Mantiene sus motivos a la vista y marca la opción elegida con un camino de 0 y 1.", ["decisión", "alternativas", "ramas"],
    { title: "CÓMO ENTREGAR EL SUMINISTRO", origin: "PUNTO DE PARTIDA",
      options: [{ label: "RUTA NORTE", reason: "PUENTE CERRADO" }, { label: "RUTA CENTRO", reason: "PASO DISPONIBLE" },
        { label: "RUTA SUR", reason: "EXCEDE EL PLAZO" }], selected: 1 },
    { origin: text("Punto de partida de las ramas.", "DECISIÓN"),
      options: list("De dos a tres objetos {label, reason}, con el motivo para cada alternativa."),
      selected: number("Índice de la opción elegida. Empieza en 0.", 0, 0, 2) },
    (d, p) => {
      const vertical = d.portrait, x = d.x(vertical ? 0.13 : 0.20), y = d.y(vertical ? 0.24 : 0.53);
      const options = rows(p.options, 3);
      const selected = Math.min(options.length - 1, Math.round(Math.max(0, num(p.selected))));
      const nodes = options.map(({ label, reason }, i) => {
        const ny = d.y(0.29 + (vertical ? 0.137 : 0.119) + i * (vertical ? 0.218 : 0.202) - (vertical ? 0 : 0.115));
        const bx = d.x(vertical ? 0.39 : 0.62);
        const segment = vertical
          ? line(x, ny, bx, ny, d.u * 2.5, 23 * i)
          : line(d.x(0.31), y, bx, ny, d.u * 2.5, 23 * i);
        return { label, reason, ny, bx, segment };
      });
      const endY = nodes.at(-1)?.ny ?? y;
      const backbone = vertical ? line(x, y, x, endY, d.u * 2.5) : line(x, y, d.x(0.31), y, d.u * 2.5);
      return t => {
        d.tag(p.origin, vertical ? d.x(0.48) : x, vertical ? d.y(0.163) : d.y(0.41), { max: d.c.w * (vertical ? 0.88 : 0.36) });
        d.digits(backbone, 0.45 + rate(t, 0.12, 0.43) * 0.55);
        nodes.forEach(({ label, reason, ny, bx, segment }, i) => {
          const f = rate(t, 0.13 + i * 0.11, 0.36 + i * 0.11);
          const resolve = rate(t, 0.53, 0.75);
          const active = i === selected;
          const a = f * (active ? 1 : 1 - resolve * 0.60);
          const b = { x: bx, y: ny - d.u * 5.7, w: d.x(0.97) - bx, h: d.u * 11.4 };
          d.digits(segment.slice(0, Math.ceil(f * segment.length)), a);
          d.rect(b, (active ? 0.48 + resolve * 0.50 : 0.29) * f, f ? "#101010" : "");
          d.label(label, bx + d.u * 2.15, ny - d.u * 1.8, { align: "left", alpha: f, weight: 800, max: b.w * 0.82 });
          d.label(reason, bx + d.u * 2.15, ny + d.u * 2.25, { align: "left", size: 2.10, alpha: f * (active ? 1 : 0.67), max: b.w * 0.82 });
          if (active) d.tag("✓", bx + b.w - d.u * 2.0, ny, { alpha: resolve, max: d.u * 3.2 });
        });
      };
    });

  register("clock", "Un contador en 0 y 1 vacía su anillo al marcar una fecha, un plazo o una cuenta regresiva.", ["tiempo", "cuenta regresiva", "hito"],
    { title: "INICIO DE LA TRANSMISIÓN", count: 5, ending: "AL AIRE" },
    { count: number("Número de inicio. Los pasos se reparten dentro de la duración del beat.", 5, 2, 10),
      ending: text("Texto que aparece al llegar a cero.", "TIEMPO CUMPLIDO") },
    (d, p) => {
      const n = Math.round(Math.max(2, Math.min(10, num(p.count, 5))));
      const x = d.x(0.5), y = d.y(0.49);
      const r = Math.min(d.c.w * (d.portrait ? 0.37 : 0.255), d.c.h * 0.365);
      const ring = arc(x, y, r, r, Math.max(48, Math.round(r * 6.28 / (d.u * 2.5))));
      const glyphs = Array.from({ length: n + 1 }, (_, i) => {
        const w = r * 1.45, h = r * 1.32;
        return B.clearText(B.sampleText(String(i).padStart(2, "0"), { x: x - w / 2, y: y - h / 2, w, h },
          { cell: d.u * 1.14, jitter: 0, alpha: 0.98, edge: false }));
      });
      return t => {
        const f = clamp((t - 0.08) / 0.64);
        const value = Math.ceil((1 - f) * n);
        const pulse = rate(t, 0.72, 0.83);
        d.digits(ring, 0.26);
        d.digits(ring.slice(Math.floor(f * ring.length)));
        d.digits(glyphs[value], 1 - pulse * 0.34);
        if (pulse) d.ring(x, y, r + d.u * pulse * 2, (1 - pulse) * 0.85);
        d.label(p.ending, x, d.y(0.94), { size: 4, weight: 900, alpha: pulse });
      };
    });
})();

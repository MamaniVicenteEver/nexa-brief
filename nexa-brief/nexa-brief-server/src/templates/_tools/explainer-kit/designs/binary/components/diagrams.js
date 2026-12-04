(function () {
  const K = Kit, B = Kit.binary;
  const { clamp, lerp, prog } = K;
  const digit = (x, y, index, order, alpha = 1) => ({
    x, y, g: K.hash(index) % 2, s: 1, c: 1, a: alpha, o: order,
  });

  function routeStops(ctx, stops) {
    const { content: c, portrait } = ctx.stage;
    return stops.slice(0, 5).map((stop, i) => {
      const x = clamp(stop?.x ?? i / Math.max(1, stops.length - 1));
      const y = clamp(stop?.y ?? 0.5);
      return {
        x: c.x + c.w * (0.14 + 0.72 * (portrait ? y : x)),
        y: c.y + c.h * (0.23 + 0.53 * (portrait ? x : y)),
        label: String(stop?.label ?? ""),
      };
    });
  }

  K.register({
    name: "binary.route", tags: ["ruta", "glifos", "viaje", "mapa"], layer: "main",
    summary: "Traza una ruta de 0 y 1 entre paradas. Es un esquema que adapta el recorrido a horizontal y vertical.",
    example: { title: "RUTA DEL CABLE · ESQUEMA", stops: [
      { label: "IRLANDA", x: 0, y: 0.22 }, { label: "ATLÁNTICO", x: 0.52, y: 0.68 }, { label: "TERRANOVA", x: 1, y: 0.4 },
    ] },
    params: {
      stops: { type: "array", required: true, doc: "De dos a cinco paradas ordenadas con label y coordenadas x, y de 0 a 1." },
      title: { type: "string", default: "", doc: "Identificación de la ruta." },
      drawSec: { type: "number", default: 2.5, min: 0.5, max: 8, doc: "Segundos que tarda en aparecer todo el recorrido." },
      morph: { type: "number", default: 0.65, doc: "Segundos para armar los glifos." },
    },
    points(ctx, p) {
      const stops = routeStops(ctx, p.stops), points = [], u = ctx.stage.u;
      for (let k = 1; k < stops.length; k++) {
        const a = stops[k - 1], b = stops[k], length = Math.hypot(b.x - a.x, b.y - a.y);
        if (!length) continue;
        const n = Math.ceil(length / (u * 0.97));
        const dx = (b.y - a.y) * u / length, dy = (a.x - b.x) * u / length;
        for (let j = 0; j < n; j++) {
          const f = j / n, t = (k - 1 + f) / (stops.length - 1);
          for (const lane of [-1, 0, 1]) {
            points.push(digit(lerp(a.x, b.x, f) + dx * lane, lerp(a.y, b.y, f) + dy * lane, points.length, t, lane === 0 ? 1 : 0.52));
          }
        }
      }
      return B.pack(points, ctx.family.binary.N);
    },
    reveal(lt, b, p) { return clamp((lt - 0.15) / p.drawSec) + 1e-6; },
    create(ctx, p) {
      const G = ctx.g.top;
      return { render(lt, b) {
        const { u, content: c, cx } = ctx.stage, stops = routeStops(ctx, p.stops), a = B.fadeIO(lt, b.dur);
        if (p.title) B.tag(G, p.title, cx, c.y + u * 3, { u, size: 1.3, alpha: a });
        stops.forEach((stop, k) => {
          const q = prog(lt, 0.15 + k / Math.max(1, stops.length - 1) * p.drawSec, 0.28);
          if (!q) return;
          B.ring(G, stop.x, stop.y, u * 1.55, { width: Math.max(1, u * 0.21), color: "#fff", alpha: a * q });
          const label = ctx.stage.portrait ? (stop.x > cx ? "right" : "left") : k === 0 ? "left" : k === stops.length - 1 ? "right" : "center";
          const x = label === "left" ? stop.x + u * 2.3 : label === "right" ? stop.x - u * 2.3 : stop.x;
          B.tag(G, stop.label, x, stop.y + (ctx.stage.portrait ? u * 2.8 : -u * 4), { u, size: 1.24, alpha: a * q, align: label });
        });
      } };
    },
  });

  function cutawayLayout(ctx) {
    const { content: c, portrait } = ctx.stage;
    const r = Math.min(c.w * (portrait ? 0.37 : 0.23), c.h * (portrait ? 0.25 : 0.31));
    return { r, x: c.x + c.w * (portrait ? 0.5 : 0.285), y: c.y + c.h * (portrait ? 0.38 : 0.54) };
  }

  K.register({
    name: "binary.cutaway", tags: ["mecanismo", "corte", "capas", "glifos"], layer: "main",
    summary: "Diagrama de capas concéntricas. Cada capa se ilumina en dígitos al aparecer su nombre.",
    example: { title: "CORTE DEL CABLE · ESQUEMA", layers: ["BLINDAJE", "AISLAMIENTO", "CONDUCTOR"] },
    params: {
      layers: { type: "array", required: true, doc: "De dos a cinco nombres de capa, del exterior al interior." },
      title: { type: "string", default: "", doc: "Nombre del objeto o del esquema." },
      stepSec: { type: "number", default: 1.05, min: 0.3, max: 4, doc: "Segundos entre capas destacadas." },
      morph: { type: "number", default: 0.8, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const { r, x, y } = cutawayLayout(ctx), points = [], u = ctx.stage.u, count = Math.min(5, p.layers.length);
      for (let layer = 0; layer < count; layer++) {
        const outer = r * (1 - layer / count);
        for (let track = 0; track < 3; track++) {
          const radius = outer - (track + 0.55) * Math.min(r * 0.051, outer * 0.16);
          const n = Math.max(6, Math.floor(radius * 5.45 / (u * 0.92)));
          for (let i = 0; i < n; i++) {
            const angle = 0.40 + i / n * 5.45;
            points.push({ ...digit(x + Math.cos(angle) * radius, y + Math.sin(angle) * radius, points.length, layer / count, 0.95), grp: layer });
          }
        }
      }
      return B.pack(points, ctx.family.binary.N);
    },
    reveal(lt, b, p) { return clamp(lt / (Math.max(1, p.layers.length - 1) * p.stepSec)) + 1e-6; },
    groupAlpha(lt, b, p) {
      if (!p) return null;
      const active = Math.min(4, p.layers.length - 1, Math.floor(lt / p.stepSec));
      return p.layers.slice(0, 5).map((_, i) => i === active ? 1 : 0.58);
    },
    create(ctx, p) {
      const G = ctx.g.top;
      return { render(lt, b) {
        const { u, cx, content: c, portrait } = ctx.stage, a = B.fadeIO(lt, b.dur);
        const labels = p.layers.slice(0, 5), active = Math.min(labels.length - 1, Math.floor(lt / p.stepSec));
        if (p.title) B.tag(G, p.title, cx, c.y + u * 3, { u, size: 1.3, alpha: a });
        const x = portrait ? c.x + c.w * 0.14 : c.x + c.w * 0.56;
        const top = c.y + c.h * (portrait ? 0.68 : 0.40);
        const gap = Math.min(u * 6, c.h * (portrait ? 0.054 : 0.095));
        labels.forEach((label, i) => {
          const text = String(i + 1).padStart(2, "0") + "  " + String(label);
          const opts = { u, size: 1.42, align: "left", alpha: a * (i <= active ? 1 : 0.45) };
          if (i === active) B.tag(G, text, x, top + i * gap, opts);
          else B.mono(G, text, x, top + i * gap, opts);
        });
      } };
    },
  });

  K.register({
    name: "binary.signal", tags: ["pulso", "glifos", "comunicación", "avería"], layer: "main",
    summary: "Una señal recorre el cuadro en dígitos. El pulso llega o se apaga en el punto de fallo.",
    example: { title: "UN PULSO A TRAVÉS DEL OCÉANO", mode: "drop", origin: "EMISOR", destination: "RECEPTOR" },
    params: {
      mode: { type: "enum", options: ["pass", "drop"], default: "pass", doc: "La señal llega o se apaga antes del receptor." },
      title: { type: "string", default: "", doc: "Rótulo del esquema." },
      origin: { type: "string", default: "ORIGEN", doc: "Nombre del punto de partida." },
      destination: { type: "string", default: "DESTINO", doc: "Nombre del receptor." },
      drawSec: { type: "number", default: 2.8, min: 0.5, max: 8, doc: "Segundos para recorrer la señal." },
      morph: { type: "number", default: 0.7, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const { content: c, cy, u } = ctx.stage, points = [], span = c.w * 0.86;
      const n = Math.max(24, Math.floor(span / (u * 0.72)));
      for (let i = 0; i <= n; i++) {
        const f = i / n, amplitude = p.mode === "drop" ? clamp((0.79 - f) / 0.18) : 1;
        const wave = Math.sin(f * Math.PI * 17) * (0.68 + 0.32 * Math.cos(f * Math.PI * 4));
        const x = c.x + c.w * 0.07 + f * span, y = cy + wave * c.h * 0.16 * amplitude;
        points.push({ ...digit(x, y, i, f, 0.28 + 0.72 * amplitude), s: amplitude > 0.6 ? 2 : 1 });
        if (amplitude > 0.15) {
          points.push(digit(x, y - u * 0.82, i + n, f, amplitude * 0.57));
          points.push(digit(x, y + u * 0.82, i + n * 2, f, amplitude * 0.57));
        }
        points.push({ ...digit(x, cy, i + n * 3, f, 0.23), s: 0 });
      }
      return B.pack(points, ctx.family.binary.N);
    },
    reveal(lt, b, p) { return clamp(lt / p.drawSec) + 1e-6; },
    create(ctx, p) {
      const G = ctx.g.top;
      return { render(lt, b) {
        const { content: c, cy, cx, u } = ctx.stage, a = B.fadeIO(lt, b.dur);
        if (p.title) B.tag(G, p.title, cx, cy - c.h * 0.29, { u, size: 1.3, alpha: a });
        B.mono(G, p.origin, c.x + c.w * 0.07, cy + c.h * 0.21, { u, size: 1.25, alpha: a, align: "left" });
        B.mono(G, p.destination, c.x + c.w * 0.93, cy + c.h * 0.21, { u, size: 1.25, alpha: a, align: "right" });
        const done = prog(lt, p.drawSec * 0.84, 0.4);
        if (done > 0) B.tag(G, p.mode === "drop" ? "SEÑAL INTERRUMPIDA" : "SEÑAL RECIBIDA",
          cx, cy + c.h * 0.32, { u, size: 1.5, alpha: a * done });
      } };
    },
  });
})();

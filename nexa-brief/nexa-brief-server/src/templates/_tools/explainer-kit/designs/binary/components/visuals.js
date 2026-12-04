(function () {
  const K = Kit, B = Kit.binary;
  const { clamp, lerp, prog } = K;
  const caption = (ctx, text, x, y, a, size = 1.4) => {
    if (text) B.tag(ctx.g.top, text, x, y, { u: ctx.stage.u, size, alpha: a });
  };
  const mono = (ctx, text, x, y, a, align = "center") => B.mono(ctx.g.top, text, x, y, {
    u: ctx.stage.u, size: 1.35, weight: 700, color: "#fff", alpha: a, align,
  });
  const icon = (ctx, name, box, density = 1.15) => B.clearText(B.sampleShape(
    (g, w, h) => B.drawIcon(g, name, w, h), box,
    { cell: B.cellOf(ctx, density), jitter: 0.06, edge: true },
  ), 2);
  const dots = (ctx, img, box) => B.sampleImage(img, box, {
    cell: B.cellOf(ctx, 1.12), contrast: 1.16, threshold: 0.12, keyBackground: false,
    vignette: false, treatment: "clear",
  });
  const boxAt = (x, y, w, h = w) => ({ x: x - w / 2, y: y - h / 2, w, h });

  function compareCards(ctx, p) {
    const { content: c, caption, portrait, u } = ctx.stage;
    const gap = u * 2.4, top = c.y + u * (portrait ? 8.2 : 10);
    const bottom = Math.min(c.y + c.h + u * 8, caption.y - u * 1.8);
    const h = portrait ? (bottom - top - gap) / 2 : c.h * 0.80;
    const w = portrait ? c.w : (c.w - gap) / 2;
    return [p.left, p.right].map((src, index) => {
      const x = c.x + (portrait ? 0 : index * (w + gap));
      const y = top + (portrait ? index * (h + gap) : 0);
      const photo = { x: x + u * 1.35, y: y + u * 1.35, w: w - u * 2.7, h: h - u * 9.2 };
      const img = ctx.img(src);
      const bounds = img ? B.imageBounds(img, photo) : photo;
      return { x, y, w, h, img, bounds };
    });
  }

  K.register({
    name: "binary.compare", tags: ["archivo", "comparación", "glifos"], layer: "main",
    summary: "Enfrenta dos archivos en mosaicos de 0 y 1. Un marco pasa de una ficha a la otra y ambas imágenes conservan su detalle.",
    example: { left: "assets/media/mauerbau.jpg", right: "assets/media/mauerspecht.jpg",
      first: "LEVANTAR EL MURO", second: "ABRIR EL MURO", title: "BERLÍN · EL MURO EN DOS MOMENTOS" },
    params: {
      left: { type: "image", required: true, doc: "Primera imagen acreditada." },
      right: { type: "image", required: true, doc: "Segunda imagen acreditada." },
      first: { type: "string", default: "ANTES", doc: "Identificación del primer archivo." },
      second: { type: "string", default: "DESPUÉS", doc: "Identificación del segundo archivo." },
      title: { type: "string", default: "", doc: "Contexto de la comparación." },
      switchAt: { type: "number", default: 2.8, min: 0.6, max: 10, doc: "Momento en que cambia el énfasis." },
      morph: { type: "number", default: 1.05, doc: "Segundos de armado del mosaico." },
    },
    points(ctx, p) {
      const { u, portrait } = ctx.stage;
      const points = compareCards(ctx, p).flatMap(({ img, bounds }, index) => {
        return B.sampleImage(img, bounds, {
          cell: u * (portrait ? 1.48 : 1.39), contrast: 1.12, brightness: 1.08, gamma: 0.76,
          detail: 0.34, threshold: 0.08, keyBackground: false, vignette: false, treatment: "clear", seed: 9 + index,
        }).map(point => ({
          ...point, grp: index, glyphScale: point.s === 2 ? 1.24 : 1.14,
          o: (point.y - bounds.y) / bounds.h * 0.82 + index * 0.15,
        }));
      });
      return B.pack(points, ctx.family.binary.N);
    },
    reveal: (lt, b, p) => prog(lt, 0.04, Math.max(0.12, p.morph * 1.17), "inOut") + 0.001,
    groupAlpha(lt, b, p) {
      const q = prog(lt, p.switchAt, 0.65, "inOut");
      return [1 - 0.15 * q, 0.85 + 0.15 * q];
    },
    create(ctx, p) {
      const { content: c, cx, u, portrait } = ctx.stage, G = ctx.g.top;
      const cards = compareCards(ctx, p), labels = [p.first, p.second];
      return { render(lt, beat) {
        if (lt < 0 || lt >= beat.dur) return;
        const a = prog(lt, 0, 0.44);
        const q = prog(lt, p.switchAt, 0.65, "inOut");
        B.mono(G, p.title, cx, c.y + u * 3.6, { u, size: portrait ? 2.35 : 2.8, weight: 800,
          color: "#fff", alpha: a, maxWidth: c.w });
        G.save();
        G.strokeStyle = "#fff";
        for (let i = 0; i < cards.length; i++) {
          const { x, y, w, h, img } = cards[i], focus = i === 0 ? 1 - q : q;
          const split = y + h - u * 6.9;
          G.globalAlpha = a * (0.30 + 0.67 * focus);
          G.lineWidth = Math.max(1, u * (0.12 + 0.16 * focus));
          G.strokeRect(x, y, w, h);
          G.globalAlpha = a * 0.38;
          G.beginPath();
          G.moveTo(x, split);
          G.lineTo(x + w, split);
          G.stroke();
          G.globalAlpha = a * focus;
          G.fillStyle = "#fff";
          G.fillRect(x, y + h - u * 0.36, w * focus, u * 0.36);

          const mark = x + u * 1.45, cy = split + u * 3.3;
          G.globalAlpha = a * (0.4 + focus * 0.6);
          G.fillRect(mark, cy - u * 1.95, u * 6.9, u * 3.9);
          B.mono(G, i === 0 ? "01" : "02", mark + u * 3.45, cy, { u, size: 1.85, color: "#000", weight: 800, alpha: a });
          B.mono(G, labels[i], mark + u * 9.1, cy, { u, size: 2.1, align: "left",
            weight: 750, color: "#fff", alpha: a, maxWidth: w - u * 12 });
          if (!img) B.mono(G, "IMAGEN PENDIENTE", x + w / 2, y + h * 0.43, { u, size: 1.7, alpha: a * 0.7, maxWidth: w - u * 4 });
        }
        G.restore();
      } };
    },
  });

  K.register({
    name: "binary.scan", tags: ["exploración", "glifos", "detalle", "archivo"], layer: "main",
    summary: "Un barrido de luz enciende los dígitos del archivo y marca un detalle con un recuadro.",
    example: { src: "assets/media/bletchley.jpg", title: "BLETCHLEY PARK", detail: "FACHADA PRINCIPAL", focusX: 0.56, focusY: 0.57 },
    params: {
      src: { type: "image", required: true, doc: "Imagen acreditada que se convierte en glifos." },
      title: { type: "string", default: "", doc: "Identificación del archivo." },
      detail: { type: "string", default: "", doc: "Nombre del detalle señalado." },
      focusX: { type: "number", default: 0.5, min: 0, max: 1, doc: "Centro horizontal del detalle." },
      focusY: { type: "number", default: 0.5, min: 0, max: 1, doc: "Centro vertical del detalle." },
      sweep: { type: "number", default: 2.3, min: 0.6, max: 7, doc: "Duración del barrido." },
      morph: { type: "number", default: 0.85, doc: "Segundos de armado." },
    },
    create(ctx, p) {
      const img = ctx.img(p.src), G = ctx.g.top;
      if (!img) return {};
      const bounds = B.boxIn(ctx, 0.88, img.width / img.height);
      const points = dots(ctx, img, bounds);
      return { render(lt, beat) {
        const { u, cx } = ctx.stage, a = B.fadeIO(lt, beat.dur);
        const q = prog(lt, 0.15, p.sweep, "inOut");
        const x = bounds.x + bounds.w * q;
        const edge = u * 5;
        B.drawPts(G, points.filter(point => point.x <= x), 0, 0, { alpha: a }, ctx);
        if (q > 0 && q < 1) {
          const light = points.filter(point => Math.abs(point.x - x) < edge);
          B.drawPts(G, light, 0, 0, { alpha: a * 0.84 }, ctx);
          G.save(); G.globalAlpha = a * 0.7; G.fillStyle = "#fff";
          G.fillRect(x, bounds.y, Math.max(1, u * 0.2), bounds.h); G.restore();
        }
        const detail = prog(lt, 0.15 + p.sweep, 0.4);
        if (detail > 0) {
          const w = bounds.w * 0.27, h = bounds.h * 0.31;
          const fx = clamp(bounds.x + bounds.w * p.focusX - w / 2, bounds.x, bounds.x + bounds.w - w);
          const fy = clamp(bounds.y + bounds.h * p.focusY - h / 2, bounds.y, bounds.y + bounds.h - h);
          G.save(); G.globalAlpha = a * detail; G.strokeStyle = "#fff"; G.lineWidth = Math.max(2, u * 0.3);
          G.strokeRect(fx, fy, w, h); G.restore();
        }
        caption(ctx, p.title, cx, bounds.y - u * 3.2, a);
        caption(ctx, p.detail, cx, bounds.y + bounds.h + u * 3.2, a * detail);
      } };
    },
  });

  function barLayout(ctx, items) {
    const c = ctx.stage.content, min = c.x + c.w * 0.10, max = Math.max(1, ...items.map(row => row.value));
    return items.map((row, i) => ({
      x: min, y: c.y + c.h * (0.30 + i * 0.53 / Math.max(1, items.length - 1)),
      width: c.w * 0.72 * row.value / max, value: row.value, label: row.label,
    }));
  }

  K.register({
    name: "binary.delta", tags: ["datos", "cantidad", "comparación", "barras"], layer: "main",
    summary: "Barras de 0 y 1 comparan cantidades y terminan con sus cifras visibles.",
    example: { title: "RESULTADOS · EJEMPLO", items: [{ label: "PRIMERA PRUEBA", value: 24 }, { label: "SEGUNDA PRUEBA", value: 48 }, { label: "TERCERA PRUEBA", value: 72 }] },
    params: {
      items: { type: "array", required: true, doc: "Dos o tres elementos con label y value numérico no negativo." },
      title: { type: "string", default: "", doc: "Contexto y unidad de las cifras." },
      drawSec: { type: "number", default: 2, min: 0.4, max: 7, doc: "Segundos de crecimiento de las barras." },
      morph: { type: "number", default: 0.7, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const items = p.items.slice(0, 3).filter(item => Number.isFinite(item?.value) && item.value >= 0);
      const u = ctx.stage.u, points = [];
      barLayout(ctx, items).forEach((row, k) => {
        const n = Math.floor(row.width / (u * 0.91));
        for (let col = 0; col < n; col++) for (let y = -2; y <= 2; y++) {
          points.push({ x: row.x + col * u * 0.91, y: row.y + y * u * 1.1, a: k === items.length - 1 ? 1 : 0.76,
            s: 1, c: 1, g: K.hash(col + y * 173 + k * 191) % 2, o: col / Math.max(1, n) });
        }
      });
      return B.pack(points, ctx.family.binary.N);
    },
    reveal: (lt, beat, p) => prog(lt, 0.1, p.drawSec, "out") + 0.001,
    create(ctx, p) {
      const items = p.items.slice(0, 3).filter(item => Number.isFinite(item?.value) && item.value >= 0);
      return { render(lt, beat) {
        const { cx, content: c, u } = ctx.stage, a = B.fadeIO(lt, beat.dur);
        caption(ctx, p.title, cx, c.y + u * 2.5, a);
        const q = prog(lt, 0.1, p.drawSec, "out");
        barLayout(ctx, items).forEach(row => {
          mono(ctx, String(row.label ?? ""), row.x, row.y - u * 4.7, a, "left");
          const value = q >= 1 ? row.value : Math.round(row.value * q);
          mono(ctx, String(value), row.x + row.width * q + u * 2.5, row.y, a, "left");
        });
      } };
    },
  });

  function sequenceBoxes(ctx, n) {
    const { content: c, cx, portrait } = ctx.stage;
    return Array.from({ length: n }, (_, i) => {
      const w = Math.min(c.w * (portrait ? 0.54 : 0.26), c.h * (portrait ? 0.21 : 0.40));
      return boxAt(portrait ? cx : c.x + (i + 0.5) * c.w / n,
        c.y + c.h * (portrait ? 0.22 + i * 0.63 / Math.max(1, n - 1) : 0.51), w);
    });
  }

  K.register({
    name: "binary.sequence", tags: ["proceso", "glifos", "etapas", "diagrama"], layer: "main",
    summary: "Una secuencia de hasta tres figuras de 0 y 1 muestra cómo avanza un proceso.",
    example: { title: "DE EXTREMO A EXTREMO", steps: [{ icon: "envelope", label: "MENSAJE" }, { icon: "waves", label: "PULSO" }, { icon: "check", label: "RECEPCIÓN" }] },
    params: {
      steps: { type: "array", required: true, doc: "Entre dos y tres etapas con icon y label." },
      title: { type: "string", default: "", doc: "Nombre del proceso." },
      stepSec: { type: "number", default: 1.25, min: 0.4, max: 4, doc: "Tiempo entre pasos." },
      morph: { type: "number", default: 0.8, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const steps = p.steps.slice(0, 3), boxes = sequenceBoxes(ctx, steps.length);
      const data = steps.flatMap((step, i) => icon(ctx, step?.icon || "question", boxes[i], 0.92)
        .map(point => ({ ...point, o: i, grp: i })));
      return B.pack(data, ctx.family.binary.N);
    },
    reveal(lt, beat, p) { return Math.min(p.steps.length - 1, Math.floor(lt / p.stepSec)); },
    groupAlpha(lt, beat, p) {
      const active = Math.min(2, p.steps.length - 1, Math.floor(lt / p.stepSec));
      return p.steps.slice(0, 3).map((_, i) => i === active ? 1 : 0.61);
    },
    create(ctx, p) {
      return { render(lt, beat) {
        const { cx, u, content: c } = ctx.stage, steps = p.steps.slice(0, 3), a = B.fadeIO(lt, beat.dur);
        caption(ctx, p.title, cx, c.y + u * 2.2, a);
        sequenceBoxes(ctx, steps.length).forEach((box, i) => {
          const q = prog(lt, i * p.stepSec, 0.25);
          caption(ctx, String(i + 1).padStart(2, "0") + "  " + (steps[i]?.label || ""), box.x + box.w / 2,
            box.y + box.h + u * 1.5, a * q, 1.25);
        });
      } };
    },
  });

  K.register({
    name: "binary.wipe", tags: ["transición", "glifos", "barrido", "silueta"], layer: "main",
    summary: "Un barrido de luz transforma una silueta de 0 y 1 en otra en el centro del cuadro.",
    example: { from: "envelope", to: "radio", first: "CARTA", second: "RADIO" },
    params: {
      from: { type: "icon", required: true, doc: "Silueta antes del barrido." },
      to: { type: "icon", required: true, doc: "Silueta después del barrido." },
      first: { type: "string", default: "", doc: "Etiqueta inicial." },
      second: { type: "string", default: "", doc: "Etiqueta final." },
      at: { type: "number", default: 1.6, min: 0.2, max: 10, doc: "Inicio del barrido en segundos." },
      duration: { type: "number", default: 1, min: 0.3, max: 4, doc: "Duración del cambio." },
    },
    create(ctx, p) {
      const box = B.boxIn(ctx, 0.78, 1), before = icon(ctx, p.from, box), after = icon(ctx, p.to, box);
      return { render(lt, beat) {
        const { cx, u } = ctx.stage, G = ctx.g.top, a = B.fadeIO(lt, beat.dur);
        const q = prog(lt, p.at, p.duration, "inOut"), edge = box.x + q * box.w;
        B.drawPts(G, q <= 0 ? before : before.filter(point => point.x >= edge), 0, 0, { alpha: a }, ctx);
        B.drawPts(G, q >= 1 ? after : after.filter(point => point.x < edge), 0, 0, { alpha: a }, ctx);
        if (q > 0 && q < 1) {
          G.save(); G.globalAlpha = a * Math.sin(Math.PI * q); G.fillStyle = "#fff";
          G.fillRect(edge, box.y, Math.max(1, u * 0.22), box.h); G.restore();
        }
        caption(ctx, q < 0.5 ? p.first : p.second, cx, box.y + box.h + u * 2, a);
      } };
    },
  });
})();

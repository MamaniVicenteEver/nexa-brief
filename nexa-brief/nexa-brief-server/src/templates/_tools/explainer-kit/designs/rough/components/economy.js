/* Economía visual para PROTOTIPO. Cada cuadro depende solo del tiempo del beat. */
(function () {
  const K = window.Kit, R = K.rough;
  const spanish = new Intl.NumberFormat("es-419", { maximumFractionDigits: 2 });
  const moneyNumber = new Intl.NumberFormat("es-419", { maximumFractionDigits: 2, minimumFractionDigits: 0 });
  const title = (value, doc = "Título corto de la escena.") => ({ type: "string", default: value, doc });
  const amount = (value, doc) => ({ type: "number", default: value, min: 0, max: 1e12, doc });
  const rows = (value, doc) => ({ type: "array", default: value, doc });
  const number = value => spanish.format(value);
  const cash = (value, prefix) => (value < 0 ? "−" : "") + prefix + moneyNumber.format(Math.abs(value));
  const clean = (value, fallback = "", max = 42) => {
    const source = typeof value === "string" && value.trim() ? value.trim() : fallback;
    const letters = Array.from(source);
    return letters.length <= max ? source : letters.slice(0, max - 1).join("") + "…";
  };
  const positive = value => typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1e12;
  const opacity = (el, value) => el.setAttribute("opacity", value.toFixed(3));
  const step = (q, start, end) => K.prog(q, start, end - start, "inOut");

  function board(ctx, heading, subtitle) {
    const wide = !ctx.stage.portrait, H = wide ? 600 : 1020;
    const c = ctx.stage.content, scale = Math.min(c.w / 1000, c.h / H);
    const root = R.root(ctx), P = ctx.C.palette;
    root.setAttribute("role", "img");
    root.setAttribute("aria-label", heading);
    const g = R.svg("g", {
      transform: `translate(${c.x + (c.w - 1000 * scale) / 2} ${c.y + (c.h - H * scale) / 2}) scale(${scale})`,
    }, root);
    const header = R.svg("g", {}, g);
    const accentLine = R.shape(ctx, header, (G, o) => G.line(54, 46, 120, 46, o), { color: P.accent, width: 2.8, seed: 531 });

    function text(parent, value, x, y, options = {}) {
      const { size = 34, color = P.ink, weight = 700, anchor = "start", mono = false, max = 900 } = options;
      const el = R.svg("text", {
        x, y, fill: color, "font-size": size, "font-family": mono ? "'JetBrains Mono', monospace" : "Inter, sans-serif",
        "font-weight": weight, "text-anchor": anchor, "dominant-baseline": "central",
      }, parent);
      el.textContent = value;
      if (el.getComputedTextLength() > max) {
        el.setAttribute("textLength", max);
        el.setAttribute("lengthAdjust", "spacingAndGlyphs");
      }
      return el;
    }
    text(header, heading, 54, 91, { size: wide ? 52 : 64, weight: 900 });
    if (subtitle) text(header, subtitle, 55, 150, { size: wide ? 26 : 35, color: P.muted, weight: 600 });

    return {
      wide, H, P, g, text,
      panel(parent, x, y, width, height, accent = false) {
        return R.svg("rect", { x, y, width, height, rx: 17, fill: P.bg2, stroke: accent ? P.accent : P.muted,
          "stroke-opacity": accent ? 0.85 : 0.44, "stroke-width": 2.5 }, parent);
      },
      line(parent, x1, y1, x2, y2, color = P.muted, alpha = 0.38) {
        return R.svg("line", { x1, y1, x2, y2, stroke: color, opacity: alpha, "stroke-width": 2.5 }, parent);
      },
      finish(draw) {
        return {
          render(lt, beat, t) {
            const duration = Math.max(0.01, Math.min(beat.dur, 7));
            const q = K.clamp(lt / duration);
            opacity(header, step(q, 0, 0.1));
            R.draw(accentLine, q, { dur: 0.17, stagger: 0.008, t });
            draw(q, t);
            R.exitFx(root, ctx, lt, beat);
          },
          dispose() { root.remove(); },
        };
      },
    };
  }

  const group = parent => R.svg("g", {}, parent);
  const iconName = (icon, fallback) => Object.hasOwn(R.SKETCHES, icon) ? icon : fallback;

  function reveal(element, progress, dx = 0, dy = 0) {
    opacity(element, progress);
    element.setAttribute("transform", `translate(${dx * (1 - progress)} ${dy * (1 - progress)})`);
  }

  function sketch(ctx, node, name, x, y, size, color, width = 2.5) {
    return R.sketch(ctx, node, name, { x: x - size / 2, y: y - size / 2, w: size, h: size }, { color, width });
  }

  function route(parent, d, P, width = 5) {
    const track = R.svg("path", { d, fill: "none", stroke: P.muted, "stroke-width": width - 1, opacity: .42,
      "stroke-linecap": "round", "stroke-dasharray": "5 10" }, parent);
    const trace = R.svg("path", { d, fill: "none", stroke: P.accent, "stroke-width": width, "stroke-linecap": "round",
      pathLength: 1, "stroke-dasharray": "1 1", "stroke-dashoffset": 1 }, parent);
    const length = track.getTotalLength();
    return {
      point(progress) { return track.getPointAtLength(K.clamp(progress) * length); },
      draw(progress, strength = 1) {
        trace.setAttribute("stroke-dashoffset", 1 - K.clamp(progress));
        opacity(trace, strength);
      },
    };
  }

  function marker(b, ctx, parent, icon, size) {
    const { P } = b;
    const node = group(parent);
    const circle = R.svg("circle", { r: size / 2, fill: icon ? P.bg : P.accent, stroke: P.accent, "stroke-width": 3 }, node);
    const drawing = icon ? sketch(ctx, node, icon, 0, 0, size * .72, P.accent, 2) : [];
    R.draw(drawing, 1, { dur: .1, stagger: 0, t: 0 });
    return {
      move(point, visibility, scale = 1, strong = true) {
        opacity(node, visibility);
        node.setAttribute("transform", `translate(${point.x} ${point.y}) scale(${scale})`);
        circle.setAttribute("stroke", strong ? P.accent : P.muted);
        circle.setAttribute("fill", icon ? P.bg : strong ? P.accent : P.ink);
      },
    };
  }

  function signal(parent, P, x, y, radius) {
    const ring = R.svg("circle", { cx: x, cy: y, fill: "none", stroke: P.accent, "stroke-width": 3 }, parent);
    return progress => {
      ring.setAttribute("r", radius * (.64 + progress * .72));
      opacity(ring, Math.sin(Math.PI * progress) * .8);
    };
  }

  R.editorial = { board, clean, opacity, rows, step, title, group, iconName, reveal, sketch, route, marker, signal };

  const trendPoints = [
    { label: "2019", value: 12 }, { label: "2020", value: 19 }, { label: "2021", value: 24 },
    { label: "2022", value: 41 }, { label: "2023", value: 54 },
  ];
  K.register({
    name: "rough.trendChart", layer: "main",
    summary: "Dibuja una tendencia entre fechas y destaca el último dato, con el inicio y el final a la vista.",
    tags: ["datos", "economía", "crecimiento", "cronología"],
    params: {
      title: title("Adopción en cinco años"),
      unit: title("Millones de usuarios", "Unidad de la serie, visible sobre el gráfico."),
      points: rows(trendPoints, "De 2 a 8 puntos {label, value}, en orden y con intervalos iguales. Admite valores negativos."),
    },
    example: { title: "Adopción en cinco años", unit: "Millones de usuarios", points: trendPoints },
    create(ctx, p) {
      let points = (Array.isArray(p.points) ? p.points : []).filter(row =>
        typeof row?.label === "string" && Number.isFinite(row.value) && Math.abs(row.value) <= 1e12).slice(0, 8);
      if (points.length < 2) points = trendPoints;
      const b = board(ctx, clean(p.title, "Adopción en cinco años"), clean(p.unit, "", 48));
      const { g, P, wide, text } = b;
      const box = { x: 157, y: wide ? 222 : 280, w: 763, h: wide ? 286 : 540 };
      const low = Math.min(0, ...points.map(r => r.value)), high = Math.max(0, ...points.map(r => r.value));
      const raw = (high - low || 1) / 4;
      const magnitude = 10 ** Math.floor(Math.log10(raw));
      const interval = ([1, 2, 2.5, 5, 10].find(n => n >= raw / magnitude) || 10) * magnitude;
      const min = Math.floor(low / interval) * interval, max = Math.max(min + interval, Math.ceil(high / interval) * interval);
      const y = value => box.y + box.h * (max - value) / (max - min);
      const x = i => box.x + box.w * i / (points.length - 1);
      const axes = R.svg("g", {}, g);
      const tickFormat = new Intl.NumberFormat("es-419", {
        notation: Math.max(Math.abs(min), Math.abs(max)) >= 100000 ? "compact" : "standard",
        maximumFractionDigits: Math.min(12, Math.max(2, 2 - Math.floor(Math.log10(interval)))),
      });
      for (let i = 0; i <= Math.round((max - min) / interval); i++) {
        const value = min + interval * i, rowY = y(value);
        b.line(axes, box.x, rowY, box.x + box.w, rowY, P.muted, Math.abs(value) < interval / 100 ? 0.7 : 0.28);
        text(axes, tickFormat.format(Math.abs(value) < interval / 100 ? 0 : value), box.x - 16, rowY,
          { size: wide ? 23 : 30, color: P.muted, anchor: "end", mono: true, max: 112 });
      }
      points.forEach((point, i) => {
        const endpoint = i === 0 || i === points.length - 1;
        if (endpoint || points.length <= 5 || i % 2 === 0) text(axes, clean(point.label, "—", 16), x(i),
          box.y + box.h + (wide ? 37 : 58), { size: wide ? 25 : 32, mono: true, anchor: "middle",
            color: endpoint ? P.ink : P.muted, max: Math.min(140, box.w / (points.length - 1) * 0.88) });
      });
      const path = R.svg("polyline", { points: points.map((point, i) => `${x(i)},${y(point.value)}`).join(" "),
        fill: "none", stroke: P.accent, "stroke-linecap": "round", "stroke-linejoin": "round", "stroke-width": wide ? 7 : 9,
        pathLength: 1, "stroke-dasharray": "1 1" }, g);
      const lengths = [0];
      for (let i = 1; i < points.length; i++) {
        lengths.push(lengths[i - 1] + Math.hypot(x(i) - x(i - 1), y(points[i].value) - y(points[i - 1].value)));
      }
      const dots = points.map((point, i) => R.svg("circle", { cx: x(i), cy: y(point.value), r: i === points.length - 1 ? 13 : 7,
        fill: i === points.length - 1 ? P.accent : P.ink, stroke: P.bg, "stroke-width": 3 }, g));
      function valueLabel(point, i, color) {
        const left = i === 0, label = number(point.value);
        const center = x(i) + (left ? 17 : -17);
        return text(g, label, center, y(point.value) - (wide ? 30 : 37),
          { size: wide ? 32 : 46, color, weight: 900, anchor: left ? "start" : "end", max: 250 });
      }
      const first = valueLabel(points[0], 0, P.ink);
      const last = valueLabel(points[points.length - 1], points.length - 1, P.accent);
      return b.finish(q => {
        const progress = step(q, 0.14, 0.69);
        opacity(axes, step(q, 0.035, 0.19));
        path.setAttribute("stroke-dashoffset", 1 - progress);
        dots.forEach((dot, i) => opacity(dot, i === 0 ? step(q, 0.11, 0.2) :
          K.clamp((progress - lengths[i] / lengths[lengths.length - 1] + 0.065) / 0.065)));
        opacity(first, step(q, 0.15, 0.27));
        opacity(last, step(q, 0.62, 0.74));
      });
    },
  });

  const market = [
    { label: "Empresa A", before: 25, after: 58 }, { label: "Empresa B", before: 46, after: 26 },
    { label: "Otros", before: 29, after: 16 },
  ];
  K.register({
    name: "rough.marketShare", layer: "main",
    summary: "Compara dos repartos del mismo mercado y resalta cuánto cambia la cuota de una empresa.",
    tags: ["datos", "economía", "mercado", "competencia"],
    params: {
      title: title("Así cambió el mercado"),
      before: title("2018", "Rótulo del primer período."),
      after: title("2025", "Rótulo del segundo período."),
      shares: rows(market, "De 2 a 4 filas {label, before, after}. Los porcentajes deben sumar 100 en cada período."),
      focus: { type: "number", default: 0, min: 0, max: 3, doc: "Índice de la empresa resaltada, desde 0." },
    },
    example: { title: "Así cambió el mercado", before: "2018", after: "2025", shares: market, focus: 0 },
    create(ctx, p) {
      const sum = (items, key) => items.reduce((total, item) => total + item[key], 0);
      const valid = Array.isArray(p.shares) && p.shares.length >= 2 && p.shares.length <= 4 &&
        p.shares.every(item => typeof item?.label === "string" && positive(item.before) && positive(item.after)) &&
        ["before", "after"].every(key => Math.abs(sum(p.shares, key) - 100) <= 0.051);
      const items = valid ? p.shares : (Array.isArray(p.shares) ? [] : market);
      const b = board(ctx, clean(p.title, "Así cambió el mercado"), "Cuota del mismo mercado");
      const { g, P, wide, text } = b;
      if (!items.length) {
        const notice = text(g, "Cada período debe sumar 100 %", 500, b.H / 2,
          { size: wide ? 41 : 54, anchor: "middle", color: P.muted });
        return b.finish(q => opacity(notice, step(q, 0.12, 0.25)));
      }
      const focus = Math.min(items.length - 1, Math.max(0, Math.round(p.focus || 0)));
      const fills = [P.ink, P.muted, P.bg2], colors = items.map((_, i) => i === focus ? P.accent : fills[i - Number(i > focus)]);
      const barX = 54, barW = 892, barH = wide ? 63 : 104;
      function bar(key, heading, y) {
        const group = R.svg("g", {}, g);
        text(group, heading, barX, y - (wide ? 35 : 47), { size: wide ? 31 : 46, mono: true, max: 800 });
        b.panel(group, barX, y, barW, barH);
        let cursor = barX;
        const total = sum(items, key);
        const rects = items.map((item, i) => {
          const width = item[key] / total * barW;
          const rect = R.svg("rect", { x: cursor, y: y + 2, height: barH - 4, rx: 4, fill: colors[i],
            stroke: P.bg, "stroke-width": 2 }, group);
          const start = cursor;
          const label = width >= (wide ? 77 : 108) ? text(group, number(item[key]) + "%", start + width / 2, y + barH / 2,
            { size: wide ? 28 : 41, anchor: "middle", color: colors[i] === P.bg2 ? P.ink : P.bg, weight: 900, max: width - 13 }) : null;
          cursor += width;
          return progress => {
            const shown = Math.min(width, Math.max(0, barX + progress * barW - start));
            rect.setAttribute("width", shown);
            if (label) opacity(label, K.clamp((shown / width - 0.76) / 0.24));
          };
        });
        return (visibility, progress) => {
          opacity(group, visibility);
          rects.forEach(draw => draw(progress));
        };
      }
      const before = bar("before", clean(p.before, "Antes", 24), wide ? 239 : 260);
      const after = bar("after", clean(p.after, "Después", 24), wide ? 374 : 490);
      const legend = R.svg("g", {}, g);
      items.forEach((item, i) => {
        const x = wide ? 54 + i * (900 / items.length) : 54 + i % 2 * 452;
        const y = wide ? 488 : 676 + Math.floor(i / 2) * 68;
        R.svg("rect", { x, y: y - 11, width: wide ? 16 : 24, height: wide ? 16 : 24, rx: 3, fill: colors[i],
          stroke: P.muted, "stroke-opacity": 0.7, "stroke-width": 2 }, legend);
        const pair = `${number(item.before)}% → ${number(item.after)}%`;
        text(legend, clean(item.label, "Empresa", 20), x + (wide ? 24 : 37), y, {
          size: wide ? 23 : 36, color: i === focus ? P.accent : P.ink, max: wide ? 180 : 392,
        });
        text(legend, pair, x + (wide ? 24 : 37), y + (wide ? 26 : 27), {
          size: wide ? 20 : 26, mono: true, color: P.muted, max: wide ? 165 : 155,
        });
      });
      const difference = Math.round((items[focus].after - items[focus].before) * 1e6) / 1e6;
      const delta = text(g, `${clean(items[focus].label, "Empresa", 20)}  ·  ${difference > 0 ? "+" : ""}${number(difference)} puntos porcentuales`,
        54, wide ? 562 : 880, { size: wide ? 33 : 44, color: P.accent, weight: 900, max: 892 });
      return b.finish(q => {
        before(step(q, 0.075, 0.17), step(q, 0.11, 0.32));
        after(step(q, 0.28, 0.4), step(q, 0.33, 0.63));
        opacity(legend, step(q, 0.24, 0.35));
        opacity(delta, step(q, 0.6, 0.76));
      });
    },
  });

  const costs = [{ label: "Producto", value: 45 }, { label: "Envío", value: 10 }, { label: "Comisión", value: 15 }];
  K.register({
    name: "rough.unitEconomics", layer: "main",
    summary: "Separa los costos de una venta y calcula cuánto queda o se pierde por unidad.",
    tags: ["economía", "ventas", "costos", "margen"],
    params: {
      title: title("¿Qué deja una venta?"),
      price: amount(100, "Importe cobrado por unidad."),
      currency: title("$", "Símbolo o prefijo monetario. Usa la misma moneda en todos los importes."),
      costs: rows(costs, "Hasta 4 costos {label, value} por unidad. Los importes deben ser positivos o cero."),
    },
    example: { title: "¿Qué deja una venta?", currency: "$", price: 100, costs },
    create(ctx, p) {
      const items = (Array.isArray(p.costs) ? p.costs : costs).filter(item => typeof item?.label === "string" && positive(item.value)).slice(0, 4);
      const price = positive(p.price) ? p.price : 100;
      const margin = Math.round((price - items.reduce((total, item) => total + item.value, 0)) * 100) / 100;
      const format = value => cash(value, clean(p.currency, "$", 7));
      const b = board(ctx, clean(p.title, "¿Qué deja una venta?"), "Lo que entra, lo que sale y lo que queda");
      const { g, P, wide, text } = b;
      const leftY = wide ? 213 : 222;
      const receipt = R.svg("g", {}, g);
      const receiptWidth = wide ? 380 : 892, receiptHeight = wide ? 126 : 153;
      b.panel(receipt, 54, leftY, receiptWidth, receiptHeight);
      text(receipt, "COBRO AL CLIENTE", 80, leftY + 35, { size: wide ? 22 : 30, mono: true, color: P.muted, max: receiptWidth - 50 });
      text(receipt, format(price), 79, leftY + (wide ? 83 : 101), { size: wide ? 59 : 75, weight: 900, max: receiptWidth - 50 });
      const x = wide ? 483 : 55, width = wide ? 463 : 890, firstY = wide ? 260 : 470, spacing = wide ? 67 : 84;
      text(receipt, "COSTOS POR VENTA", x, firstY - 56, { size: wide ? 23 : 32, mono: true, color: P.muted });
      if (!items.length) text(receipt, "Sin costos declarados", x, firstY, { size: wide ? 29 : 44, color: P.muted, max: width });
      const charges = items.map((item, i) => {
        const group = R.svg("g", {}, g), y = firstY + i * spacing;
        b.line(group, x, y + 31, x + width, y + 31);
        text(group, clean(item.label, "Costo", 28), x + 7, y, { size: wide ? 31 : 43, max: width * 0.54 });
        text(group, "−" + format(item.value), x + width - 7, y, { size: wide ? 33 : 47, anchor: "end", mono: true, max: width * 0.39 });
        return group;
      });
      const outcome = R.svg("g", {}, g);
      const bottom = wide ? 401 : 814;
      b.panel(outcome, 54, bottom, receiptWidth, wide ? 140 : 150, true);
      text(outcome, margin < 0 ? "PÉRDIDA POR VENTA" : "MARGEN POR VENTA", 79, bottom + 34, {
        size: wide ? 22 : 34, mono: true, color: P.accent, max: receiptWidth - 50,
      });
      text(outcome, format(margin), 79, bottom + (wide ? 91 : 99), {
        size: wide ? 67 : 82, color: P.accent, weight: 900, max: receiptWidth - 50,
      });
      const movement = Math.min(32, width * 0.06);
      return b.finish(q => {
        opacity(receipt, step(q, 0.06, 0.19));
        charges.forEach((group, i) => {
          const start = 0.19 + i * 0.093, progress = step(q, start, start + 0.13);
          opacity(group, progress);
          group.setAttribute("transform", `translate(${-(1 - progress) * movement} 0)`);
        });
        const reveal = step(q, 0.59, 0.74);
        opacity(outcome, reveal);
        outcome.setAttribute("transform", `translate(0 ${(1 - reveal) * 18})`);
      });
    },
  });

  K.register({
    name: "rough.fundingRunway", layer: "main",
    summary: "Descuenta el gasto mes a mes y muestra cuántos meses completos puede financiar una startup.",
    tags: ["economía", "startup", "efectivo", "tiempo"],
    params: {
      title: title("¿Para cuántos meses alcanza?"),
      reserve: amount(420000, "Efectivo disponible al comienzo."),
      monthlyBurn: amount(75000, "Consumo neto mensual de efectivo. Cero indica que la reserva no baja."),
      currency: title("$", "Símbolo o prefijo monetario."),
    },
    example: { title: "¿Para cuántos meses alcanza?", reserve: 420000, monthlyBurn: 75000, currency: "$" },
    create(ctx, p) {
      const reserve = positive(p.reserve) ? p.reserve : 420000;
      const burn = positive(p.monthlyBurn) ? p.monthlyBurn : 75000;
      // Redondear a centavos antes de dividir evita perder un mes por precisión binaria.
      const cents = Math.round(reserve * 100), monthlyCents = Math.round(burn * 100);
      const months = monthlyCents ? Math.floor(cents / monthlyCents) : null;
      const displayed = months !== null && months > 5 ? [1, 2, 3, months - 1, months, months + 1] : Array.from({
        length: months === null ? 4 : months + 1,
      }, (_, i) => i + 1);
      const b = board(ctx, clean(p.title, "¿Para cuántos meses alcanza?"), `Gasto neto mensual  ·  ${cash(monthlyCents / 100, clean(p.currency, "$", 7))}`);
      const { g, P, wide, text } = b;
      const currency = clean(p.currency, "$", 7);
      const account = R.svg("g", {}, g), y = wide ? 207 : 236;
      b.panel(account, 54, y, 892, wide ? 140 : 196);
      text(account, "EFECTIVO DISPONIBLE", 82, y + (wide ? 32 : 43), { mono: true, size: wide ? 24 : 34, color: P.muted });
      const balance = text(account, cash(cents / 100, currency), 82, y + (wide ? 75 : 102),
        { size: wide ? 52 : 72, weight: 900, max: 800 });
      const barY = y + (wide ? 114 : 156);
      R.svg("rect", { x: 83, y: barY, width: 833, height: wide ? 9 : 13, rx: 4, fill: P.muted, opacity: 0.32 }, account);
      const bar = R.svg("rect", { x: 83, y: barY, height: wide ? 9 : 13, rx: 4, fill: P.accent }, account);
      const gutter = 14, columns = wide ? displayed.length : 3, tileW = (892 - (columns - 1) * gutter) / columns;
      const cards = displayed.map((month, i) => {
        const group = R.svg("g", {}, g);
        const x = 54 + (i % columns) * (tileW + gutter), y = wide ? 376 : 477 + Math.floor(i / columns) * 126;
        const fails = months !== null && month > months;
        const last = month === months;
        b.panel(group, x, y, tileW, wide ? 69 : 107, last);
        text(group, `Mes ${number(month)}`, x + tileW / 2, y + (wide ? 23 : 35), {
          size: wide ? 25 : 40, anchor: "middle", color: last ? P.accent : P.ink, max: tileW - 12,
        });
        text(group, fails ? "No alcanza" : "Cubierto", x + tileW / 2, y + (wide ? 48 : 76), {
          size: wide ? 20 : 28, anchor: "middle", color: fails ? P.muted : (last ? P.accent : P.ink), max: tileW - 12,
        });
        return group;
      });
      const message = months === null ? "La reserva se mantiene" : months === 0 ? "No cubre un mes completo" :
        `${number(months)} ${months === 1 ? "mes completo" : "meses completos"}`;
      const result = text(g, message, 54, wide ? 519 : 840, { color: P.accent, size: wide ? 49 : 67, weight: 900 });
      return b.finish(q => {
        opacity(account, step(q, 0.04, 0.16));
        let spent = 0;
        displayed.forEach((month, i) => {
          const start = 0.17 + i * (0.43 / displayed.length), reveal = step(q, start, start + 0.09);
          const previous = i ? displayed[i - 1] : 0;
          spent += monthlyCents * (Math.min(month, months ?? month) - Math.min(previous, months ?? previous)) * reveal;
          opacity(cards[i], reveal);
        });
        const left = Math.max(0, cents - spent);
        const wholeDollars = cents % 100 === 0 && monthlyCents % 100 === 0;
        balance.textContent = cash(wholeDollars ? Math.round(left / 100) : Math.round(left) / 100, currency);
        bar.setAttribute("width", cents ? left / cents * 833 : 0);
        opacity(result, step(q, 0.62, 0.76));
      });
    },
  });

  const actors = [
    { label: "Compradores", icon: "person", link: "Atraen vendedores" },
    { label: "Vendedores", icon: "bag", link: "Amplían la oferta" },
    { label: "Más oferta", icon: "gift", link: "Atrae más compradores" },
  ];
  K.register({
    name: "rough.platformLoop", layer: "main",
    summary: "Dibuja un ciclo de tres pasos y vuelve al comienzo para mostrar qué alimenta su crecimiento.",
    tags: ["economía", "plataforma", "mercado", "proceso"],
    params: {
      title: title("El ciclo de una plataforma"),
      steps: rows(actors, "Tres pasos {label, icon, link}. icon es un boceto rough y link explica cómo este paso lleva al siguiente."),
    },
    example: { title: "El ciclo de una plataforma", steps: actors },
    create(ctx, p) {
      const items = Array.isArray(p.steps) && p.steps.length === 3 ? p.steps.map((item, i) => ({
        label: clean(item?.label, actors[i].label, 27),
        icon: Object.hasOwn(R.SKETCHES, item?.icon) ? item.icon : actors[i].icon,
        link: clean(item?.link, actors[i].link, 34),
      })) : actors;
      const b = board(ctx, clean(p.title, "El ciclo de una plataforma"), "Cómo crece un mercado en línea");
      const { g, P, wide, text } = b;
      const locations = wide ? [[232, 310], [768, 310], [500, 510]] : [[265, 325], [735, 548], [265, 780]];
      const paths = wide ? [
        ["M 389 313 L 610 313", 500, 280, 228],
        ["M 759 383 Q 751 447 653 488", 826, 446, 225],
        ["M 347 498 Q 233 452 226 382", 174, 454, 250],
      ] : [
        ["M 446 323 Q 737 320 737 443", 669, 286, 350],
        ["M 735 650 Q 735 774 445 778", 704, 692, 370],
        ["M 109 714 C 12 667 12 452 109 391", 252, 551, 344],
      ];
      const edges = paths.map(([d, x, y, max], i) => {
        const path = R.svg("path", { d, fill: "none", stroke: P.accent, "stroke-width": wide ? 5 : 7,
          "stroke-linecap": "round", pathLength: 1, "stroke-dasharray": "1 1" }, g);
        const length = path.getTotalLength(), end = path.getPointAtLength(length), near = path.getPointAtLength(length - 9);
        const angle = Math.atan2(end.y - near.y, end.x - near.x) * 180 / Math.PI;
        const arrow = R.svg("path", { d: "M -19 -11 L 0 0 L -19 11", fill: "none", stroke: P.accent, "stroke-width": wide ? 5 : 7,
          "stroke-linejoin": "round", "stroke-linecap": "round", transform: `translate(${end.x} ${end.y}) rotate(${angle})` }, g);
        const label = text(g, items[i].link, x, y, { size: wide ? 24 : 36, anchor: "middle", color: P.ink, max });
        return progress => {
          path.setAttribute("stroke-dashoffset", 1 - progress);
          opacity(arrow, K.clamp((progress - 0.84) / 0.16));
          opacity(label, K.clamp((progress - 0.1) / 0.46));
        };
      });
      const nodes = locations.map(([x, y], i) => {
        const group = R.svg("g", {}, g), w = wide ? 304 : 350, h = wide ? 135 : 194;
        const frame = b.panel(group, x - w / 2, y - h / 2, w, h, i === 0);
        const sketchW = wide ? 66 : 97;
        const sketch = R.sketch(ctx, group, items[i].icon, { x: x - sketchW / 2, y: y - h / 2 + 11, w: sketchW, h: sketchW },
          { color: P.ink, width: 2.45 });
        text(group, items[i].label, x, y + (wide ? 39 : 48), { size: wide ? 31 : 46, anchor: "middle", max: w - 25 });
        return { group, frame, sketch };
      });
      return b.finish((q, t) => {
        nodes.forEach(({ group, frame, sketch }, i) => {
          const start = [0.08, 0.26, 0.45][i];
          opacity(group, step(q, start, start + 0.11));
          R.draw(sketch, q, { start, dur: 0.145, total: 0.08, t });
          if (i === 0) frame.setAttribute("stroke-width", 2.5 + 5 * step(q, 0.64, 0.75) * (1 - step(q, 0.76, 0.88)));
        });
        edges.forEach((draw, i) => draw(step(q, 0.2 + i * 0.18, 0.35 + i * 0.19)));
      });
    },
  });
})();

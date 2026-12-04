/* Escenas de proceso de PROTOTIPO. Posición, rótulos y trazos se reconstruyen al buscar un instante. */
(function () {
  const K = window.Kit, R = K.rough;
  const { board, clean, opacity, rows, step, title, group, iconName, reveal, sketch, route, marker, signal } = R.editorial;
  const earlier = { label: "Antes", duration: "3 días", icon: "papers", action: "Orden en papel" };
  const later = { label: "Ahora", duration: "2 minutos", icon: "phone", action: "Desde el celular" };
  const comparison = (value, doc) => ({ type: "object", default: value, doc });
  K.register({
    name: "rough.beforeAfter", layer: "main",
    summary: "Repite la misma tarea en dos épocas. El recorrido y el tiempo muestran qué cambió para la persona.",
    tags: ["comparación", "innovación", "tiempo", "personas"],
    params: {
      title: title("Enviar dinero a otra ciudad"),
      subtitle: title("La misma tarea en dos épocas", "Contexto breve de la comparación."),
      before: comparison(earlier, "Escena anterior {label, duration, icon, action}. Usa un boceto de rough."),
      after: comparison(later, "Escena posterior {label, duration, icon, action}. Usa un boceto de rough."),
      movingIcon: title("coin", "Boceto del objeto que recorre ambos caminos."),
      result: title("Dinero recibido", "Qué obtiene la persona que recibe el envío."),
    },
    example: { title: "Enviar dinero a otra ciudad", subtitle: "Dos tiempos ilustrativos para un mismo envío",
      before: earlier, after: later, movingIcon: "coin", result: "Dinero recibido" },
    create(ctx, p) {
      const b = board(ctx, clean(p.title, "Enviar dinero a otra ciudad"), clean(p.subtitle, "La misma tarea en dos épocas", 54));
      const { g, P, wide, text } = b;
      const lanes = [p.before, p.after].map((value, i) => {
        const fallback = i ? later : earlier;
        const label = clean(value?.label, fallback.label, 22);
        const duration = clean(value?.duration, fallback.duration, 20);
        const action = clean(value?.action, fallback.action, 23);
        const y = wide ? 199 + i * 179 : 244 + i * 305;
        const h = wide ? 163 : 248;
        const railY = y + (wide ? 89 : 137);
        const lane = group(g);
        b.panel(lane, 54, y, 892, h, Boolean(i));
        text(lane, label.toUpperCase(), 80, y + (wide ? 28 : 44),
          { mono: true, size: wide ? 26 : 36, color: i ? P.accent : P.ink, max: 330 });
        const time = text(lane, duration, 914, y + (wide ? 31 : 49),
          { size: wide ? 42 : 64, color: i ? P.accent : P.ink, anchor: "end", weight: 900, max: 464 });
        const src = sketch(ctx, lane, iconName(value?.icon, fallback.icon), 132, railY, wide ? 51 : 78, P.ink);
        const end = sketch(ctx, lane, "person", 863, railY, wide ? 47 : 69, P.ink);
        text(lane, action, 132, y + h - (wide ? 24 : 36),
          { size: wide ? 23 : 33, anchor: "middle", max: 150 });
        const receipt = text(lane, clean(p.result, "Dinero recibido", 22), 853, y + h - (wide ? 24 : 36),
          { size: wide ? 23 : 33, anchor: "middle", max: 145 });
        const path = route(lane, i ? `M203 ${railY} H792` :
          `M203 ${railY} H334 Q365 ${railY} 396 ${railY - 24} H574 Q604 ${railY - 24} 635 ${railY} H792`, P);
        const waiting = i ? null : sketch(ctx, lane, "clock", 487, railY + (wide ? 27 : 39), wide ? 35 : 55, P.muted);
        const token = marker(b, ctx, lane, iconName(p.movingIcon, "coin"), wide ? 44 : 63);
        const ring = signal(lane, P, 862, railY, wide ? 33 : 48);
        return { lane, time, receipt, src, end, path, waiting, token, ring };
      });
      return b.finish((q, t) => {
        lanes.forEach(({ lane, time, receipt, src, end, path, waiting, token, ring }, i) => {
          const enter = i ? .34 : .065, departure = i ? .45 : .14, arrival = i ? .58 : .43;
          const progress = i ? step(q, departure, arrival) :
            .46 * step(q, departure, .278) + .54 * step(q, .314, arrival);
          const settled = step(q, arrival, arrival + .085);
          reveal(lane, step(q, enter, enter + .085), 0, i ? 26 : 16);
          R.draw(src, q, { start: enter, dur: .11, stagger: .004, t });
          R.draw(end, q, { start: enter + .035, dur: .11, stagger: .004, t });
          if (waiting) R.draw(waiting, q, { start: .17, dur: .12, stagger: .008, t });
          path.draw(progress, i ? 1 : .68);
          token.move(path.point(progress), step(q, departure - .045, departure) * (1 - settled),
            1 + (i ? .17 * Math.sin(Math.PI * progress) : 0));
          ring(settled);
          opacity(receipt, settled);
          opacity(time, settled);
        });
      });
    },
  });

  const chain = [
    { label: "Diseño", icon: "design" }, { label: "Fabricación", icon: "gear" },
    { label: "Distribución", icon: "car" }, { label: "Venta", icon: "bag" },
  ];
  const index = max => ({ type: "number", default: 1, min: 0, max, doc: "Índice del paso resaltado, desde 0." });
  K.register({
    name: "rough.valueChain", layer: "main",
    summary: "Un producto pasa de mano en mano por la cadena. Una parada resalta el eslabón que explica el relato.",
    tags: ["economía", "industria", "procesos", "empresas"],
    params: {
      title: title("Del diseño a la tienda"),
      product: title("Teléfono", "Nombre que acompaña al producto durante el recorrido."),
      productIcon: title("phone", "Boceto del producto que pasa de etapa en etapa."),
      stages: rows(chain, "De 2 a 4 etapas {label, icon}, en el orden de la cadena."),
      focus: index(3),
      note: title("Aquí se fabrican los chips", "Dato corto sobre la etapa resaltada."),
    },
    example: { title: "Del diseño a la tienda", product: "Teléfono", productIcon: "phone", stages: chain,
      focus: 1, note: "Aquí se fabrican los chips" },
    create(ctx, p) {
      const input = Array.isArray(p.stages) && p.stages.length >= 2 && p.stages.length <= 4 ? p.stages : chain;
      const focus = K.clamp(Math.round(p.focus || 0), 0, input.length - 1);
      const b = board(ctx, clean(p.title, "Del diseño a la tienda"), clean(p.product, "Teléfono", 30));
      const { g, P, wide, text } = b;
      const places = input.map((_, i) => wide ? [160 + i * 680 / (input.length - 1), 302] : [153, 264 + i * 540 / (input.length - 1)]);
      const d = places.map(([x, y], i) => (i ? "L" : "M") + x + " " + y).join(" ");
      const rail = route(g, d, P);
      const nodes = input.map((item, i) => {
        const [x, y] = places[i], element = group(g);
        const w = wide ? 204 : 630, h = wide ? 128 : 130;
        const left = wide ? x - w / 2 : 254, top = wide ? 361 : y - h / 2;
        if (wide) b.line(element, x, y + 17, x, top, P.muted, .63);
        else b.line(element, x + 17, y, left, y, P.muted, .63);
        const frame = b.panel(element, left, top, w, h);
        const art = sketch(ctx, element, iconName(item?.icon, chain[i].icon), wide ? x : left + 75,
          wide ? top + 44 : y, wide ? 66 : 94, P.ink);
        text(element, clean(item?.label, chain[i].label, 23), wide ? x : left + 147, wide ? top + 99 : y,
          { size: wide ? 27 : 51, anchor: wide ? "middle" : "start", max: wide ? w - 22 : w - 174 });
        R.svg("circle", { cx: x, cy: y, r: wide ? 11 : 14, fill: P.bg2, stroke: P.muted, "stroke-width": 3 }, element);
        return { element, art, frame, ring: signal(element, P, x, y, wide ? 30 : 42) };
      });
      const product = marker(b, ctx, g, iconName(p.productIcon, "phone"), wide ? 73 : 97);
      const note = text(g, clean(p.note, "El eslabón que explica el cambio", 49), 500, wide ? 549 : 953,
        { size: wide ? 39 : 51, weight: 900, color: P.accent, anchor: "middle" });
      const first = .13, moves = input.length - 1, stride = .61 / moves;
      return b.finish((q, t) => {
        let progress = 0;
        for (let i = 0; i < moves; i++) {
          const start = first + stride * i;
          progress += step(q, start, start + stride * .69) / moves;
        }
        rail.draw(progress, .75);
        product.move(rail.point(progress), step(q, .06, .14) * (1 - step(q, .78, .87)),
          1 + .13 * Math.sin(Math.PI * step(q, .69, .86)));
        nodes.forEach(({ element, art, frame, ring }, i) => {
          const at = i ? first + stride * (i - 1 + .69) : .065;
          const revealAt = i ? at - Math.min(.085, stride * .38) : .04;
          reveal(element, step(q, revealAt, at + .07), wide ? 0 : 22, wide ? 22 : 0);
          R.draw(art, q, { start: revealAt, dur: .125, stagger: .006, t });
          ring(step(q, at, at + .105));
          const focusVisible = i === focus ? step(q, at, at + .085) : 0;
          frame.setAttribute("stroke", focusVisible > 0 ? P.accent : P.muted);
          frame.setAttribute("stroke-opacity", .44 + focusVisible * .49);
          frame.setAttribute("stroke-width", 2.5 + focusVisible * 2);
        });
        const focusAt = focus ? first + stride * (focus - 1 + .69) : .065;
        reveal(note, step(q, focusAt, focusAt + .13), 0, 14);
      });
    },
  });

  const apps = [
    { label: "App A", icon: "browser", decision: "allowed", outcome: "Publicada" },
    { label: "App B", icon: "code", decision: "conditional", outcome: "Comisión del 15 %" },
    { label: "App C", icon: "camera", decision: "blocked", outcome: "Fuera de la tienda" },
  ];
  K.register({
    name: "rough.marketGate", layer: "main",
    summary: "Una tienda controla el acceso a sus usuarios. Cada app cruza, paga una condición o queda fuera.",
    tags: ["plataforma", "competencia", "mercado", "reglas"],
    params: {
      title: title("¿Quién decide qué apps llegan?"),
      gate: title("Tienda de apps", "Nombre de la plataforma o canal que decide el acceso."),
      entries: rows(apps, "De 2 a 3 entradas {label, icon, decision, outcome}. decision admite allowed, conditional o blocked."),
    },
    example: { title: "¿Quién decide qué apps llegan?", gate: "Tienda de apps", entries: apps },
    create(ctx, p) {
      const input = Array.isArray(p.entries) && p.entries.length >= 2 && p.entries.length <= 3 ? p.entries : apps;
      const b = board(ctx, clean(p.title, "¿Quién decide qué apps llegan?"), "Un acceso, distintas condiciones");
      const { g, P, wide, text } = b;
      const head = group(g), gateX = 501;
      const headY = wide ? 220 : 270;
      text(head, "APPS", 65, headY, { mono: true, size: wide ? 23 : 32, color: P.muted });
      text(head, clean(p.gate, "Tienda de apps", 24), gateX, headY, { size: wide ? 29 : 39, anchor: "middle", max: 346 });
      text(head, "USUARIOS", 928, headY, { mono: true, size: wide ? 23 : 32, anchor: "end", color: P.muted });
      const lanes = input.map((entry, i) => {
        const rowY = (wide ? 295 : 386) + i * (wide ? 111 : 224);
        const condition = ["allowed", "conditional", "blocked"].includes(entry?.decision) ? entry.decision : apps[i].decision;
        const permitted = condition !== "blocked", conditional = condition === "conditional";
        const node = group(g);
        b.panel(node, 54, rowY - (wide ? 39 : 53), 208, wide ? 78 : 106);
        const mid = wide ? 31 : 48, size = wide ? 44 : 64;
        const name = iconName(entry?.icon, i === 2 ? "camera" : "browser");
        const art = sketch(ctx, node, name, 92, rowY, size, P.ink, 2);
        text(node, clean(entry?.label, apps[i].label, 18), 125, rowY,
          { size: wide ? 31 : 39, max: 122 });
        const rail = route(node, `M285 ${rowY} H702`, P);
        const postY = rowY - mid;
        const bar = R.svg("line", { x1: gateX, y1: postY, x2: gateX, y2: rowY + mid,
          stroke: P.ink, "stroke-width": wide ? 9 : 12, "stroke-linecap": "round" }, node);
        R.svg("circle", { cx: gateX, cy: postY, r: wide ? 8 : 11, fill: P.muted }, node);
        const receipt = group(node);
        const isOpen = permitted && !conditional;
        b.panel(receipt, 741, rowY - (wide ? 34 : 42), 205, wide ? 68 : 84, isOpen);
        const meaning = { allowed: "Publicada", conditional: "Con condición", blocked: "Fuera de la tienda" };
        text(receipt, clean(entry?.outcome, meaning[condition], 24), 843, rowY,
          { size: wide ? 26 : 33, anchor: "middle", color: permitted ? P.ink : P.muted, max: 181 });
        const coin = conditional ? marker(b, ctx, node, "coin", wide ? 43 : 56) : null;
        const blocker = permitted ? undefined : R.svg("path", { d: `M530 ${rowY - 10} l20 20 m-20 0 l20 -20`,
          stroke: P.ink, "stroke-linecap": "round", "stroke-width": 4.5, fill: "none" }, node);
        const mover = marker(b, ctx, node, name, wide ? 52 : 71);
        return { node, art, bar, postY, rail, receipt, mover, coin, blocker, permitted, conditional, rowY };
      });
      return b.finish((q, t) => {
        reveal(head, step(q, .045, .15), 0, 12);
        lanes.forEach(({ node, art, bar, postY, rail, receipt, mover, coin, blocker, permitted, conditional, rowY }, i) => {
          const start = .08 + i * .20, ready = start + .128, end = start + .31;
          const atGate = step(q, start + .046, ready);
          const opening = permitted ? step(q, ready + (conditional ? .066 : .012), ready + (conditional ? .108 : .072)) : 0;
          const crossing = permitted ? step(q, ready + (conditional ? .09 : .053), end) : 0;
          const result = step(q, permitted ? end - .045 : ready, end + .025);
          const progress = .43 * atGate + .57 * crossing;
          reveal(node, step(q, start - .032, start + .065), -19, 0);
          R.draw(art, q, { start, dur: .11, stagger: .005, t });
          bar.setAttribute("transform", `rotate(${-82 * opening} ${gateX} ${postY})`);
          bar.setAttribute("stroke", opening > .3 ? P.accent : P.ink);
          rail.draw(progress, permitted ? .85 : .52);
          mover.move(rail.point(progress - (permitted ? 0 : .023 * Math.sin(Math.PI * step(q, ready, ready + .09)))),
            step(q, start, start + .06) * (permitted ? 1 - result * .23 : 1), 1, permitted || atGate < .96);
          reveal(receipt, result, 12, 0);
          if (blocker) opacity(blocker, result);
          if (coin) {
            const transfer = step(q, ready + .014, ready + .105);
            coin.move({ x: 466 + 70 * transfer, y: rowY - (wide ? 45 : 70) * Math.sin(Math.PI * transfer) },
              Math.sin(Math.PI * transfer));
          }
        });
      });
    },
  });

  const acquisitions = [
    { year: 2018, name: "Brújula", capability: "Mapas y rutas", icon: "pin" },
    { year: 2021, name: "Pulso", capability: "Mensajería", icon: "phone" },
    { year: 2024, name: "Núcleo", capability: "Diseño de chips", icon: "chip" },
  ];
  K.register({
    name: "rough.acquisitionTree", layer: "main",
    summary: "Las compras se incorporan por fecha y conectan al grupo con lo que ganó en cada operación.",
    tags: ["empresas", "adquisiciones", "cronología", "industria"],
    params: {
      title: title("Una empresa crece comprando"),
      subtitle: title("Ejemplo ficticio", "Contexto común para las operaciones."),
      buyer: title("Grupo Boreal", "Empresa compradora."),
      deals: rows(acquisitions, "De 1 a 4 compras {year, name, capability, icon}. Se ordenan por año."),
    },
    example: { title: "Una empresa crece comprando", subtitle: "Ejemplo ficticio", buyer: "Grupo Boreal", deals: acquisitions },
    create(ctx, p) {
      let deals = (Array.isArray(p.deals) ? p.deals : []).filter(d => Number.isInteger(d?.year) && d.year >= 0 &&
        d.year <= 9999 && typeof d.name === "string").slice(0, 4).sort((a, b) => a.year - b.year);
      if (deals.length === 0) deals = acquisitions;
      const b = board(ctx, clean(p.title, "Una empresa crece comprando"), clean(p.subtitle, "Ejemplo ficticio", 52));
      const { g, P, wide, text } = b;
      const spine = group(g), rootY = wide ? 236 : 266, rootX = wide ? 500 : 328;
      const interval = wide ? 880 / deals.length : Math.min(153, 520 / deals.length);
      const places = deals.map((_, i) => wide ? [60 + (i + .5) * interval, 460] : [606, 444 + interval * i]);
      const paths = places.map(([x, y]) => route(spine, wide ?
        `M${x} ${y - 81} V346 Q${x} 332 ${x + (rootX - x) * .11} 332 H${rootX} V${rootY + 51}` :
        `M331 ${y} H197 Q167 ${y} 167 ${y - 28} V${rootY + 53}`, P));
      const root = group(g);
      const rootW = wide ? 361 : 548;
      b.panel(root, rootX - rootW / 2, rootY - 51, rootW, wide ? 102 : 113, true);
      const icon = sketch(ctx, root, "work", rootX - rootW / 2 + (wide ? 50 : 65), rootY, wide ? 61 : 78, P.ink);
      text(root, clean(p.buyer, "Grupo Boreal", 25), rootX - rootW / 2 + (wide ? 95 : 128), rootY - 12,
        { size: wide ? 36 : 53, max: rootW - (wide ? 119 : 154) });
      text(root, "COMPRADORA", rootX - rootW / 2 + (wide ? 95 : 128), rootY + 27,
        { size: wide ? 20 : 27, mono: true, color: P.accent, max: rootW - 130 });
      const cards = deals.map((deal, i) => {
        const node = group(g), [x, y] = places[i], width = wide ? interval - 15 : 544, height = wide ? 162 : 112;
        const card = b.panel(node, x - width / 2, y - height / 2, width, height);
        const art = sketch(ctx, node, iconName(deal.icon, "work"), wide ? x : x - width / 2 + 65,
          wide ? y - 20 : y, wide ? 49 : 78, P.ink);
        text(node, String(deal.year), wide ? x : x + width / 2 - 22, wide ? y - 57 : y - 23,
          { size: wide ? 22 : 30, mono: true, anchor: wide ? "middle" : "end", color: P.accent });
        text(node, clean(deal.name, "Empresa", 21), wide ? x : x - width / 2 + 124, wide ? y + 27 : y - 19,
          { size: wide ? 30 : 42, anchor: wide ? "middle" : "start", max: wide ? width - 18 : width - 240 });
        text(node, clean(deal.capability, "Nueva capacidad", 25), wide ? x : x - width / 2 + 124, wide ? y + 58 : y + 25,
          { size: wide ? 21 : 33, anchor: wide ? "middle" : "start", color: P.muted, max: wide ? width - 14 : width - 145 });
        return { node, card, art };
      });
      const dots = deals.map(() => marker(b, ctx, g, null, wide ? 14 : 20));
      const total = text(g, deals.length === 1 ? "1 adquisición" : `${deals.length} adquisiciones`, 944, wide ? 241 : 315,
        { size: wide ? 31 : 39, color: P.accent, anchor: "end", weight: 900, max: 315 });
      const beatSize = .57 / deals.length;
      return b.finish((q, t) => {
        reveal(root, step(q, .055, .16), 0, -18);
        R.draw(icon, q, { start: .08, dur: .14, stagger: .006, t });
        cards.forEach(({ node, card, art }, i) => {
          const start = .125 + i * beatSize;
          const opened = step(q, start, start + beatSize * .54);
          const progress = step(q, start + beatSize * .40, start + beatSize * .98);
          reveal(node, opened, wide ? 0 : 36, wide ? 42 : 0);
          R.draw(art, q, { start: start + .015, dur: .12, stagger: .004, t });
          card.setAttribute("stroke", progress > 0 ? P.accent : P.muted);
          card.setAttribute("stroke-opacity", .45 + .5 * Math.sin(Math.PI * progress));
          paths[i].draw(progress, .7);
          dots[i].move(paths[i].point(progress), Math.sin(Math.PI * progress));
        });
        reveal(total, step(q, .7, .82), 15, 0);
      });
    },
  });

  K.register({
    name: "rough.dataArchitecture", layer: "main",
    summary: "La consulta sale de una app, llega al servicio y vuelve con el dato. Una segunda consulta puede usar la copia rápida.",
    tags: ["tecnología", "base de datos", "infraestructura", "caché"],
    params: {
      title: title("¿De dónde viene el precio?"),
      query: title("Pedir el precio del viaje", "Descripción corta de la consulta."),
      result: title("Precio: $18", "Dato que recibe la app."),
      client: title("App", "Quién envía la consulta."),
      service: title("Servicio", "Quién atiende la consulta."),
      storage: title("Base de datos", "Dónde se guarda el dato original."),
      useCache: { type: "bool", default: true, doc: "Muestra la copia en caché y luego una consulta repetida que la aprovecha." },
    },
    example: { title: "¿De dónde viene el precio?", query: "Pedir el precio del viaje", result: "Precio: $18",
      client: "App", service: "Servicio", storage: "Base de datos", useCache: true },
    create(ctx, p) {
      const cached = p.useCache === true;
      const b = board(ctx, clean(p.title, "¿De dónde viene el precio?"), clean(p.query, "Pedir el precio del viaje", 50));
      const { g, P, wide, text } = b;
      const specs = wide ? [[164, 322], [500, 322], [836, 322], [500, 515]] : [[262, 335], [262, 553], [735, 553], [262, 803]];
      const names = [clean(p.client, "App", 19), clean(p.service, "Servicio", 19), clean(p.storage, "Base de datos", 19), "Caché"];
      const icons = ["phone", "server", "database", "chip"];
      const paths = wide ? [
        "M274 304 H390", "M610 304 H726", "M726 342 H610", "M390 342 H274",
        "M488 390 V453", "M512 453 V390",
      ] : [
        "M244 403 V485", "M421 537 H576", "M576 570 H421", "M282 485 V403",
        "M243 621 V735", "M283 735 V621",
      ];
      const lines = group(g);
      const tracks = paths.slice(0, cached ? 6 : 4).map(d => route(lines, d, P, wide ? 5 : 7));
      const nodes = specs.slice(0, cached ? 4 : 3).map(([x, y], i) => {
        const node = group(g), w = wide ? 218 : 318, h = wide ? 122 : 134;
        const frame = b.panel(node, x - w / 2, y - h / 2, w, h);
        const art = sketch(ctx, node, icons[i], x, y - 16, wide ? 58 : 75, P.ink);
        text(node, names[i], x, y + (wide ? 38 : 43),
          { size: wide ? 26 : 36, anchor: "middle", max: w - 22 });
        const ring = signal(node, P, x + w / 2 - 18, y - h / 2 + 18, 16);
        return { node, frame, art, ring };
      });
      const states = group(g);
      const stateY = wide ? 205 : 219;
      const phases = ["Consulta inicial", "El dato vuelve a la app", "La copia queda guardada", "La app vuelve a pedir el precio", "La copia rápida evita volver a la base"];
      const headers = phases.map(label => text(states, label, 54, stateY,
        { size: wide ? 36 : 48, weight: 900, color: P.accent }));
      const result = text(g, clean(p.result, "Precio: $18", 31), wide ? 165 : 685, wide ? 439 : 347,
        { size: wide ? 36 : 55, color: P.accent, weight: 900, anchor: "middle", max: wide ? 250 : 441 });
      const packet = marker(b, ctx, g, null, wide ? 17 : 23);
      // Cada envío tiene una ruta de ida o vuelta independiente. La caché solo se lee después de rellenarla.
      const events = cached ? [
        [0, .13, .193, 0, 1], [1, .193, .275, 1, 2], [2, .285, .35, 2, 1], [3, .35, .427, 1, 0],
        [4, .463, .53, 1, 3], [0, .566, .623, 0, 1], [4, .623, .675, 1, 3], [5, .675, .728, 3, 1], [3, .728, .802, 1, 0],
      ] : [
        [0, .15, .27, 0, 1], [1, .27, .43, 1, 2], [2, .45, .57, 2, 1], [3, .57, .72, 1, 0],
      ];
      return b.finish((q, t) => {
        opacity(lines, step(q, .075, .18));
        const active = events.find(([, from, to]) => q >= from && q < to);
        const phase = cached ? (q >= .758 ? 4 : q >= .549 ? 3 : q >= .445 ? 2 : q >= .336 ? 1 : 0)
          : (q >= .544 ? 1 : 0);
        const labelAt = cached ? [.08, .336, .445, .549, .758] : [.08, .544];
        headers.forEach((label, i) => opacity(label, phase === i ? step(q, labelAt[i], labelAt[i] + .037) : 0));
        reveal(result, step(q, cached ? .415 : .703, cached ? .475 : .795), 0, 12);
        nodes.forEach(({ node, frame, art, ring }, i) => {
          const enters = i === 3 ? .352 : .04 + .029 * i;
          reveal(node, step(q, enters, enters + .1), 0, 16);
          R.draw(art, q, { start: enters, dur: .13, stagger: .004, t });
          const arrival = events.filter(([, , to, , target]) => i === target && q >= to).at(-1);
          const hit = arrival ? step(q, arrival[2], arrival[2] + .078) : 0;
          ring(hit);
          const current = active?.[3] === i || active?.[4] === i || (q >= .802 && i === 0);
          frame.setAttribute("stroke", current ? P.accent : P.muted);
          frame.setAttribute("stroke-opacity", current ? .92 : .44);
        });
        tracks.forEach((line, i) => {
          const last = events.filter(([edge, from]) => edge === i && q >= from).at(-1);
          const progress = last ? step(q, last[1], last[2]) : 0;
          line.draw(progress, active?.[0] === i ? 1 : cached && q > .55 && (i === 1 || i === 2) ? .18 : .53);
        });
        if (!active) packet.move({ x: 0, y: 0 }, 0);
        else {
          const [edge, from, to] = active, progress = step(q, from, to);
          packet.move(tracks[edge].point(progress), .53 + .47 * Math.sin(Math.PI * progress));
        }
      });
    },
  });
})();

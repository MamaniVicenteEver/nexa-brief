/* Escenas tecnológicas de PROTOTIPO. Las entradas son datos y la animación se puede buscar en cualquier instante. */
(function () {
  const K = window.Kit, R = K.rough;
  const { board, clean, opacity, step, title, group, iconName, reveal, sketch, route, marker, signal } = R.editorial;
  const number = new Intl.NumberFormat("es-419", { maximumFractionDigits: 8 });
  const numeric = value => number.format(value);
  const validNumber = (value, fallback) => Number.isFinite(value) ? value : fallback;
  const exampleObject = (value, doc) => ({ type: "object", default: value, doc });
  const inputNumber = (value, doc, min = -1000000) => ({ type: "number", default: value, min, max: 1000000, doc });

  function tag(b, parent, label, width, size, highlighted = true) {
    const node = group(parent), height = size * 1.68;
    b.panel(node, -width / 2, -height / 2, width, height, highlighted);
    b.text(node, label, 0, 0, { size, anchor: "middle", max: width - 18,
      color: highlighted ? b.P.accent : b.P.ink, weight: 800 });
    return node;
  }

  function placeOn(element, track, progress, visibility) {
    const point = track.point(progress);
    opacity(element, visibility);
    element.setAttribute("transform", `translate(${point.x} ${point.y})`);
  }

  const trainingSamples = [{ label: "Celular", icon: "phone" }, { label: "Computadora", icon: "laptop" }];
  const testPhoto = { label: "Celular", icon: "phone" };
  const livePhoto = { label: "Computadora", icon: "laptop" };
  K.register({
    name: "rough.aiLifecycle", layer: "main",
    summary: "Los ejemplos etiquetados entran al modelo. Se ve cómo se prueba con otro ejemplo y cómo responde al usarse.",
    tags: ["inteligencia artificial", "tecnología", "entrenamiento", "procesos"],
    params: {
      title: title("¿Cómo aprende una IA?"),
      subtitle: title("Ejemplo ilustrativo · Clasificar fotos"),
      training: { type: "array", default: trainingSamples, doc: "Dos clases de ejemplo {label, icon}, con un boceto rough por clase." },
      test: exampleObject(testPhoto, "Foto aparte para evaluar {label, icon}. label es la clasificación esperada en la demostración."),
      live: exampleObject(livePhoto, "Entrada de uso {label, icon}. label es la salida que muestra esta demostración."),
    },
    example: { title: "¿Cómo aprende una IA?", subtitle: "Ejemplo ilustrativo · Clasificar fotos",
      training: trainingSamples, test: testPhoto, live: livePhoto },
    create(ctx, p) {
      const b = board(ctx, clean(p.title, "¿Cómo aprende una IA?"), clean(p.subtitle, "Ejemplo ilustrativo · Clasificar fotos", 56));
      const { wide, P, g, text } = b;
      const classes = trainingSamples.map((fallback, i) => {
        const value = Array.isArray(p.training) ? p.training[i] : null;
        return { label: clean(value?.label, fallback.label, 20), icon: iconName(value?.icon, fallback.icon) };
      });
      const items = [p.test, p.live].map((value, i) => {
        const fallback = i ? livePhoto : testPhoto;
        return { label: clean(value?.label, fallback.label, 21), icon: iconName(value?.icon, fallback.icon) };
      });
      const positions = wide ? [[184, 394], [500, 394], [814, 394]] : [[500, 343], [500, 581], [500, 824]];
      const wires = group(g);
      const send = route(wires, wide ? "M312 394 H394" : "M500 438 V485", P);
      const receive = route(wires, wide ? "M606 394 H684" : "M500 677 V729", P);
      const phases = ["Entrenar", "Probar", "Usar"];
      const phaseCards = phases.map((label, i) => {
        const x = 54 + i * 302, y = wide ? 212 : 220;
        const node = group(g);
        const frame = b.panel(node, x, y - 26, 288, 52);
        const labelEl = text(node, label, x + 144, y, { size: wide ? 29 : 37, anchor: "middle", max: 250 });
        return { node, frame, labelEl };
      });
      const [inputX, inputY] = positions[0], [modelX, modelY] = positions[1], [outputX, outputY] = positions[2];
      const cardW = wide ? 256 : 560;
      const cardH = wide ? 169 : 188;
      const panels = positions.map(([x, y], i) => {
        const node = group(g), width = i === 1 ? (wide ? 212 : 423) : cardW;
        const frame = b.panel(node, x - width / 2, y - cardH / 2, width, cardH);
        return { node, frame };
      });
      const source = panels[0].node, model = panels[1].node, output = panels[2].node;
      const lessons = group(source);
      text(lessons, "FOTOS CON ETIQUETA", inputX, inputY - (wide ? 59 : 66),
        { size: wide ? 18 : 26, mono: true, anchor: "middle", color: P.muted, max: cardW - 27 });
      const examples = classes.map((item, i) => {
        const x = inputX + (i - .5) * (wide ? 113 : 226);
        const node = group(lessons);
        const art = sketch(ctx, node, item.icon, x, inputY - 1, wide ? 56 : 80, P.ink);
        text(node, item.label, x, inputY + (wide ? 54 : 62), {
          size: wide ? 21 : 33, anchor: "middle", max: wide ? 108 : 214,
        });
        return { node, art };
      });
      const incoming = items.map((item, i) => {
        const node = group(source);
        text(node, i === 0 ? "FOTO DE PRUEBA" : "FOTO EN LA APP", inputX, inputY - (wide ? 55 : 63),
          { size: wide ? 18 : 27, mono: true, anchor: "middle", color: P.muted, max: cardW - 20 });
        const art = sketch(ctx, node, item.icon, inputX, inputY + (wide ? 9 : 13), wide ? 81 : 99, P.ink);
        return { node, art };
      });
      const modelArt = sketch(ctx, model, "ai", modelX, modelY - 17, wide ? 82 : 104, P.ink, 3);
      text(model, "MODELO", modelX, modelY + (wide ? 52 : 61),
        { size: wide ? 24 : 33, mono: true, anchor: "middle", max: 196 });
      const modelPulse = signal(model, P, modelX, modelY - 18, wide ? 56 : 68);
      const outs = [group(output), group(output), group(output)];
      text(outs[0], "MODELO ENTRENADO", outputX, outputY, {
        size: wide ? 26 : 41, anchor: "middle", color: P.accent, max: cardW - 27,
      });
      items.forEach((item, i) => {
        const result = outs[i + 1];
        text(result, i === 0 ? "SE COMPARA CON LA ETIQUETA" : "RESULTADO EN LA APP", outputX,
          outputY - (wide ? 54 : 58), { size: wide ? 17 : 26, mono: true, anchor: "middle", color: P.muted, max: cardW - 22 });
        text(result, item.label, outputX, outputY + (i ? 8 : 1),
          { size: wide ? 38 : 61, anchor: "middle", color: P.accent, max: cardW - 22, weight: 900 });
        if (!i) text(result, "Coincide en esta prueba", outputX, outputY + (wide ? 53 : 61),
          { size: wide ? 20 : 32, anchor: "middle", max: cardW - 25 });
      });
      const messages = ["Las fotos ya tienen una etiqueta", "La IA recibe una foto que no vio al entrenar", "Ahora alguien usa el modelo desde la app"];
      const captions = messages.map(label => text(g, label, 500, wide ? 551 : 972, {
        size: wide ? 28 : 37, anchor: "middle", color: P.ink,
      }));
      const moving = [classes[0].icon, classes[1].icon, items[0].icon, items[1].icon].map(icon =>
        marker(b, ctx, g, icon, wide ? 47 : 61));
      const answer = marker(b, ctx, g, null, wide ? 17 : 23);
      const sends = [[.117, .196], [.202, .284], [.395, .479], [.667, .733]];
      const receives = [[.294, .343], [.493, .577], [.749, .821]];
      return b.finish((q, t) => {
        const active = q < .36 ? 0 : q < .628 ? 1 : 2, start = [0, .36, .628][active];
        phaseCards.forEach(({ node, frame, labelEl }, i) => {
          reveal(node, step(q, .04 + i * .021, .14 + i * .021), 0, 13);
          frame.setAttribute("stroke", i === active ? P.accent : P.muted);
          frame.setAttribute("stroke-opacity", i === active ? .90 : .44);
          labelEl.setAttribute("fill", i === active ? P.accent : P.muted);
        });
        panels.forEach(({ node }, i) => reveal(node, step(q, .07 + i * .026, .165 + i * .025), 0, 16));
        opacity(wires, step(q, .08, .17));
        opacity(lessons, active === 0 ? 1 : 0);
        examples.forEach(({ node, art }, i) => {
          reveal(node, step(q, .09 + i * .052, .17 + i * .05), 0, 12);
          R.draw(art, q, { start: .083 + i * .055, dur: .10, stagger: .005, t });
        });
        incoming.forEach(({ node, art }, i) => {
          const at = i ? .628 : .36;
          reveal(node, active === i + 1 ? step(q, at, at + .055) : 0, 0, 14);
          R.draw(art, q, { start: at, dur: .10, stagger: .004, t });
        });
        R.draw(modelArt, q, { start: .11, dur: .14, stagger: .006, t });
        const pulseAt = receives[active][0];
        modelPulse(step(q, pulseAt - .03, pulseAt + .10));
        captions.forEach((label, i) => opacity(label, i === active ? step(q, start + .02, start + .082) : 0));
        outs.forEach((node, i) => reveal(node, i === active ? step(q, receives[i][1] - .03, receives[i][1] + .017) : 0, 0, 14));
        const sendIndex = q < .20 ? 0 : q < .36 ? 1 : active + 1;
        const [sendAt, sendUntil] = sends[sendIndex];
        send.draw(step(q, sendAt, sendUntil), .86);
        moving.forEach((token, i) => {
          const [from, to] = sends[i], fraction = step(q, from, to);
          token.move(send.point(fraction), q >= from && q < to ? .4 + .6 * Math.sin(Math.PI * fraction) : 0);
        });
        const [from, to] = receives[active], progress = step(q, from, to);
        receive.draw(progress);
        answer.move(receive.point(progress), q >= from && q < to ? .6 + .4 * Math.sin(Math.PI * progress) : 0);
      });
    },
  });

  const gainSample = { label: "Tamaño del archivo", from: 120, to: 36, unit: "MB" };
  const costSample = { label: "Resolución", from: 1080, to: 480, unit: "p" };
  function videoFrame(parent, P) {
    R.svg("rect", { width: 400, height: 134, rx: 9, fill: P.bg, stroke: P.muted, "stroke-width": 2 }, parent);
    const sharp = group(parent);
    R.svg("circle", { cx: 288, cy: 40, r: 19, fill: P.ink, opacity: .75 }, sharp);
    R.svg("path", { d: "M8 105 L99 24 L172 86 L217 52 L275 100 L312 77 L393 105 V127 H8 Z",
      fill: P.muted, opacity: .76 }, sharp);
    R.svg("path", { d: "M91 31 L99 24 L123 46 L108 42 L99 47 Z M210 58 L217 52 L232 64 L220 62 L214 65 Z",
      fill: P.ink }, sharp);
    R.svg("path", { d: "M8 113 Q95 92 173 115 Q243 133 393 101 V127 H8 Z", fill: P.bg2 }, sharp);
    for (let i = 0; i < 7; i++) {
      R.svg("path", { d: `M${33 + 47 * i} ${116 + i % 2 * 4} h24`, stroke: P.ink, opacity: .55, "stroke-width": 1.6 }, sharp);
    }
    const compressed = group(parent);
    const bands = [5, 4, 2, 3, 4, 5, 4, 3, 4, 5, 4, 4, 5];
    for (let col = 0; col < bands.length; col++) {
      for (let row = 1; row < 6; row++) {
        const sun = (col === 9 || col === 10) && (row === 1 || row === 2);
        const mountain = row >= bands[col] && row < 5;
        if (!sun && !mountain && row !== 5) continue;
        R.svg("rect", { x: 5 + col * 30, y: 6 + row * 20, width: 31, height: 20,
          fill: sun ? P.ink : mountain ? P.muted : P.bg2,
          opacity: sun ? .75 : mountain ? .62 + .15 * ((col + row) % 2) : .94 }, compressed);
      }
    }
    const sweep = R.svg("rect", { x: 3, y: 3, width: 3, height: 128, fill: P.accent, rx: 1.5 }, parent);
    return (blend, active) => {
      opacity(sharp, 1 - blend);
      opacity(compressed, blend);
      sweep.setAttribute("x", 3 + 394 * blend);
      opacity(sweep, active ? Math.sin(Math.PI * blend) : 0);
    };
  }
  K.register({
    name: "rough.tradeoff", layer: "main",
    summary: "Una decisión cambia dos indicadores: muestra la ventaja, el costo y cómo se ven antes y después.",
    tags: ["decisiones", "tecnología", "comparación", "datos"],
    params: {
      title: title("¿Qué se gana y qué se cede?"),
      subtitle: title("Ejemplo ilustrativo · Comprimir un video"),
      visual: { type: "enum", options: ["compression", "metrics"], default: "compression",
        doc: "compression compara dos fotogramas; metrics usa solo los indicadores para otras decisiones." },
      gain: exampleObject(gainSample, "Ventaja {label, from, to, unit}. Usa valores positivos en la misma unidad."),
      cost: exampleObject(costSample, "Costo {label, from, to, unit}. Usa valores positivos en la misma unidad."),
    },
    example: { title: "¿Qué se gana y qué se cede?", subtitle: "Ejemplo ilustrativo · Comprimir un video",
      visual: "compression", gain: gainSample, cost: costSample },
    create(ctx, p) {
      const compression = p.visual !== "metrics";
      const b = board(ctx, clean(p.title, "¿Qué se gana y qué se cede?"), clean(p.subtitle, "", 56));
      const { g, P, wide, text } = b;
      const visual = group(g);
      const previews = compression ? [0, 1].map(i => {
        const x = 54 + i * 465, y = wide ? 217 : 266;
        const node = group(visual);
        b.panel(node, x, y, 427, 186, Boolean(i));
        text(node, i ? "COMPRIMIDO" : "ORIGINAL", x + 16, y + 22,
          { size: wide ? 22 : 27, mono: true, color: i ? P.accent : P.muted, max: 380 });
        const art = R.svg("g", { transform: `translate(${x + 13} ${y + 41})` }, node);
        return { node, draw: videoFrame(art, P) };
      }) : [];
      const measures = [p.gain, p.cost].map((item, i) => {
        const fallback = i ? costSample : gainSample;
        const from = validNumber(item?.from, fallback.from), to = validNumber(item?.to, fallback.to);
        const unit = clean(item?.unit, fallback.unit, 8);
        const x = wide ? 54 + i * 465 : 54;
        const y = wide ? (compression ? 427 : 258) : (compression ? 521 + i * 217 : 306 + i * 251);
        const w = wide ? 427 : 892, h = wide ? (compression ? 144 : 249) : 188;
        const node = group(g);
        b.panel(node, x, y, w, h, !i);
        text(node, i ? "LO QUE SE CEDE" : "LO QUE SE GANA", x + 20, y + (wide ? 21 : 30),
          { size: wide ? 19 : 25, mono: true, color: i ? P.ink : P.accent, max: w - 45 });
        text(node, clean(item?.label, fallback.label, 27), x + 20, y + (wide ? (compression ? 50 : 75) : 74),
          { size: wide ? 26 : 43, anchor: "start", max: w - 44 });
        const yVal = y + (wide ? (compression ? 92 : 153) : 120);
        const suffix = unit === "p" || unit === "%" ? unit : " " + unit;
        const format = n => (unit === "p" ? String(Math.round(n)) : numeric(n)) + suffix;
        text(node, format(from), x + 20, yVal, { size: wide ? 34 : 58, color: P.muted, max: w * .29 });
        text(node, "→", x + w * .43, yVal, { size: wide ? 33 : 53, anchor: "middle", color: P.muted });
        const amount = text(node, format(to), x + w - 23, yVal,
          { size: wide ? 41 : 67, color: i ? P.ink : P.accent, anchor: "end", weight: 900, max: w * .46 });
        const barY = y + h - (wide ? 19 : 24), full = w - 40;
        R.svg("rect", { x: x + 20, y: barY, width: full, height: wide ? 6 : 9, rx: 3, fill: P.muted, opacity: .32 }, node);
        const bar = R.svg("rect", { x: x + 20, y: barY, height: wide ? 6 : 9, rx: 3, fill: i ? P.ink : P.accent }, node);
        return {
          node,
          draw(progress) {
            const value = K.lerp(from, to, progress);
            amount.textContent = format(progress === 1 ? to : Number.isInteger(from) && Number.isInteger(to) ? Math.round(value) : Math.round(value * 100) / 100);
            const length = Math.abs(value) / Math.max(1e-12, Math.abs(from), Math.abs(to));
            bar.setAttribute("width", full * length);
          },
        };
      });
      return b.finish(q => {
        const changing = step(q, .25, .69);
        previews.forEach(({ node, draw }, i) => {
          reveal(node, step(q, .06 + i * .04, .18 + i * .04), i ? 17 : -17, 0);
          draw(i ? changing : 0, Boolean(i));
        });
        measures.forEach(({ node, draw }, i) => {
          reveal(node, step(q, .17 + i * .06, .27 + i * .06), 0, 20);
          draw(step(q, .27 + i * .04, .68 + i * .03));
        });
      });
    },
  });

  function codeWindow(b, x, y, w, h, label) {
    const { text, P, g, wide } = b, node = group(g);
    b.panel(node, x, y, w, h);
    b.line(node, x, y + 56, x + w, y + 56, P.muted, .32);
    text(node, label, x + 24, y + 28, { size: wide ? 23 : 32, color: P.muted, mono: true, max: w - 48 });
    return node;
  }

  const operators = {
    sum: { symbol: "+", code: "+", phrase: "Suma los dos valores", calculate: (a, b) => a + b },
    subtract: { symbol: "−", code: "-", phrase: "Resta el segundo valor al primero", calculate: (a, b) => a - b },
    multiply: { symbol: "×", code: "*", phrase: "Multiplica los dos valores", calculate: (a, b) => a * b },
    divide: { symbol: "÷", code: "/", phrase: "Divide el primer valor por el segundo", calculate: (a, b) => a / b },
  };
  K.register({
    name: "rough.codeExecution", layer: "main",
    summary: "El código avanza línea por línea. Los valores salen de las instrucciones, se combinan y aparece el resultado.",
    tags: ["software", "programación", "código", "tecnología"],
    params: {
      title: title("El código, línea por línea"),
      a: inputNumber(10, "Primer valor."),
      b: inputNumber(2, "Segundo valor."),
      operation: { type: "enum", default: "sum", options: Object.keys(operators), doc: "Operación que se muestra y se calcula." },
    },
    example: { title: "El código, línea por línea", a: 10, b: 2, operation: "sum" },
    create(ctx, p) {
      const operation = Object.hasOwn(operators, p.operation) ? operators[p.operation] : operators.sum;
      const values = [validNumber(p.a, 10), validNumber(p.b, 2)];
      const result = operation.calculate(...values);
      const resultText = Number.isFinite(result) ? numeric(result) : "División entre cero";
      const b = board(ctx, clean(p.title, "El código, línea por línea"), operation.phrase);
      const { wide, g, P, text } = b;
      const ex = 54, ey = 218, ew = wide ? 496 : 892, eh = wide ? 321 : 325;
      const ox = wide ? 625 : 54, oy = wide ? ey : 627, ow = wide ? 321 : 892, oh = wide ? eh : 282;
      const editor = codeWindow(b, ex, ey, ew, eh, "CÓDIGO");
      const consolePanel = codeWindow(b, ox, oy, ow, oh, "SALIDA");
      const cells = [`a = ${values[0]}`, `b = ${values[1]}`, `resultado = a ${operation.code} b`];
      const rows = cells.map((line, i) => {
        const node = group(editor), y = ey + 108 + i * (wide ? 70 : 73);
        const color = R.svg("rect", { x: ex + 17, y: y - 26, width: ew - 34, height: 52, rx: 7,
          fill: P.accent, "fill-opacity": .13, stroke: P.accent, "stroke-width": 2 }, node);
        text(node, String(i + 1), ex + 43, y, { size: wide ? 24 : 31, mono: true, color: P.muted, anchor: "middle" });
        text(node, line, ex + 81, y, { size: wide ? 28 : 43, mono: true, max: ew - 102 });
        return { node, color };
      });
      const positions = [ox + ow * .25, ox + ow * .75];
      const inY = oy + (wide ? 105 : 109);
      const inputs = values.map((value, i) => {
        const label = numeric(value), size = wide ? 29 : 46;
        const inTag = tag(b, consolePanel, label, wide ? 122 : 245, size);
        const wireGroup = group(g);
        const wire = route(wireGroup, wide ? `M${ex + ew - 37} ${ey + 108 + i * 70} Q585 ${inY + (i ? -29 : 35)} ${positions[i]} ${inY}` :
          `M${i ? 759 : 385} ${ey + 108 + i * 73} Q${positions[i] + (i ? 110 : -110)} 566 ${positions[i]} ${inY}`, P);
        const flying = tag(b, g, label, wide ? 89 : 147, wide ? 24 : 36);
        return { flying, inTag, wire, wireGroup };
      });
      const op = text(consolePanel, operation.symbol, ox + ow / 2, inY,
        { size: wide ? 38 : 57, color: P.ink, anchor: "middle", weight: 900 });
      const output = group(consolePanel);
      const mid = ox + ow / 2, resultY = oy + (wide ? 231 : 205);
      text(output, resultText, mid, resultY, { size: Number.isFinite(result) ? (wide ? 94 : 93) : (wide ? 39 : 50),
        color: P.accent, weight: 900, anchor: "middle", max: ow - 43 });
      const finalLine = text(output, "RESULTADO", mid, resultY + (wide ? 62 : 45),
        { size: wide ? 19 : 24, mono: true, color: P.muted, anchor: "middle" });
      if (!Number.isFinite(result)) finalLine.textContent = "NO HAY RESULTADO";
      const schedule = [.105, .27, .435];
      return b.finish(q => {
        reveal(editor, step(q, .055, .16), -26, 0);
        reveal(consolePanel, step(q, .09, .19), wide ? 25 : 0, wide ? 0 : 23);
        const active = q < schedule[1] ? 0 : q < schedule[2] ? 1 : 2;
        rows.forEach(({ node, color }, i) => {
          const visible = step(q, schedule[i], schedule[i] + .09);
          reveal(node, visible, 13, 0);
          opacity(color, i === active ? visible : 0);
        });
        inputs.forEach(({ flying, inTag, wire, wireGroup }, i) => {
          const from = schedule[i] + .06, to = from + .123;
          const travel = step(q, from, to);
          wire.draw(travel);
          opacity(wireGroup, step(q, from, from + .045) * (1 - step(q, to, to + .072)));
          placeOn(flying, wire, travel, q >= from && q < to ? Math.sin(Math.PI * travel) : 0);
          opacity(inTag, step(q, to - .014, to + .06));
          inTag.setAttribute("transform", `translate(${positions[i] + (i ? -1 : 1) * 24 * step(q, .49, .62)} ${inY})`);
        });
        opacity(op, step(q, .448, .515));
        reveal(output, step(q, .584, .737), 0, 23);
      });
    },
  });

  function currency(value, symbol) {
    return (value < 0 ? "−" : "") + symbol + numeric(Math.abs(value));
  }
  K.register({
    name: "rough.debugTrace", layer: "main",
    summary: "Una prueba falla. El componente señala la operación equivocada y repite la prueba con los mismos datos.",
    tags: ["software", "programación", "pruebas", "depuración"],
    params: {
      title: title("El total de la compra está mal"),
      price: inputNumber(8, "Precio usado en las dos pruebas.", 0),
      shipping: inputNumber(4, "Costo de envío positivo usado en las dos pruebas.", .01),
      currency: title("$", "Símbolo monetario de los importes."),
    },
    example: { title: "El total de la compra está mal", price: 8, shipping: 4, currency: "$" },
    create(ctx, p) {
      const price = validNumber(p.price, 8), shipping = validNumber(p.shipping, 4), symbol = clean(p.currency, "$", 6);
      const money = amount => currency(amount, symbol);
      const wrong = price - shipping, expected = price + shipping;
      const b = board(ctx, clean(p.title, "El total de la compra está mal"), "La misma prueba, antes y después");
      const { g, P, wide, text } = b;
      const sample = group(g);
      const cellY = wide ? 213 : 245;
      text(sample, `Precio ${money(price)}   +   Envío ${money(shipping)}`, 54, cellY, {
        size: wide ? 35 : 55, max: 900, weight: 900,
      });
      const ex = 54, ey = wide ? 252 : 328, ew = 892, eh = wide ? 148 : 196;
      const editor = codeWindow(b, ex, ey, ew, eh, "LÍNEA DEL TOTAL");
      const codeY = ey + (wide ? 100 : 111), operatorX = wide ? 448 : 522;
      const left = operatorX - 42, right = operatorX + 42;
      text(editor, "total = precio", left, codeY, { size: wide ? 31 : 42, mono: true, anchor: "end", max: left - 75 });
      text(editor, "envio", right, codeY, { size: wide ? 31 : 42, mono: true });
      const opPlate = R.svg("rect", { x: operatorX - 28, y: codeY - 28, width: 56, height: 56, rx: 8,
        fill: P.accent, "fill-opacity": .15, stroke: P.accent, "stroke-width": 2.5 }, editor);
      const minus = text(editor, "−", operatorX, codeY, { size: wide ? 45 : 61, anchor: "middle", weight: 900 });
      const plus = text(editor, "+", operatorX, codeY, { size: wide ? 45 : 61, anchor: "middle", color: P.accent, weight: 900 });
      const operatorSignal = signal(editor, P, operatorX, codeY, 37);
      const statements = ["La prueba esperaba " + money(expected), "El código está restando el envío", "Repite la prueba con los mismos datos"];
      const hints = statements.map(label => text(editor, label, wide ? 921 : 500, wide ? codeY : ey + 166,
        { size: wide ? 26 : 35, anchor: wide ? "end" : "middle", color: P.accent, max: wide ? 319 : 790 }));
      const tests = [wrong, expected].map((value, i) => {
        const node = group(g), x = 54 + 466 * i, y = wide ? 438 : 697, w = 426, h = wide ? 136 : 204;
        b.panel(node, x, y, w, h, Boolean(i));
        text(node, i ? "SEGUNDA PRUEBA" : "PRIMERA PRUEBA", x + 20, y + (wide ? 22 : 36),
          { size: wide ? 20 : 27, mono: true, color: P.muted, max: 380 });
        text(node, money(value), x + 22, y + (wide ? 77 : 111), {
          size: wide ? 59 : 83, weight: 900, color: i ? P.accent : P.ink, max: 259,
        });
        text(node, i ? "PASA" : "FALLA", x + w - 23, y + (wide ? 80 : 117), {
          size: wide ? 26 : 41, weight: 900, color: i ? P.accent : P.ink, anchor: "end", max: 125,
        });
        return node;
      });
      const replay = group(g);
      const travelY = wide ? 422 : 603;
      const replayWire = route(replay, `M165 ${travelY} Q475 ${travelY - 23} 799 ${travelY}`, P);
      const token = tag(b, replay, `${money(price)} + ${money(shipping)}`, wide ? 145 : 236, wide ? 23 : 36);
      return b.finish(q => {
        reveal(sample, step(q, .035, .13), 0, 16);
        reveal(editor, step(q, .17, .30), 0, 24);
        reveal(tests[0], step(q, .106, .235), -20, 0);
        reveal(tests[1], step(q, .704, .825), 24, 0);
        const change = step(q, .488, .594);
        opacity(minus, 1 - change);
        opacity(plus, change);
        plus.setAttribute("transform", `rotate(${(1 - change) * -65} ${operatorX} ${codeY})`);
        opacity(opPlate, step(q, .318, .425));
        operatorSignal(step(q, .335, .505));
        const phase = q >= .615 ? 2 : q >= .314 ? 1 : 0;
        const phaseAt = [.227, .314, .615][phase];
        hints.forEach((label, i) => opacity(label, i === phase ? step(q, phaseAt, phaseAt + .068) : 0));
        const replayProgress = step(q, .625, .744);
        replayWire.draw(replayProgress);
        opacity(replay, step(q, .615, .66) * (1 - step(q, .76, .84)));
        placeOn(token, replayWire, replayProgress, 1);
      });
    },
  });

  K.register({
    name: "rough.apiRequest", layer: "main",
    summary: "Una app manda una solicitud a otro servicio, recibe la respuesta y la muestra en su pantalla.",
    tags: ["tecnología", "api", "software", "solicitud", "respuesta"],
    params: {
      title: title("¿Qué hace una API?"),
      app: title("App del clima", "Aplicación que envía la solicitud."),
      service: title("Servicio del clima", "Servicio que sabe responder la pregunta."),
      request: title("Clima en La Paz", "Pregunta corta que viaja al servicio."),
      response: title("18 °C", "Dato que devuelve el servicio y termina en la pantalla."),
      icon: title("cloud", "Boceto rough que identifica al servicio."),
    },
    example: { title: "¿Qué hace una API?", app: "App del clima", service: "Servicio del clima",
      request: "Clima en La Paz", response: "18 °C", icon: "cloud" },
    create(ctx, p) {
      const requested = clean(p.request, "Clima en La Paz", 26), answer = clean(p.response, "18 °C", 23);
      const b = board(ctx, clean(p.title, "¿Qué hace una API?"), "Una app pide un dato y otro servicio responde");
      const { g, P, wide, text } = b;
      const appX = wide ? 185 : 500, appY = wide ? 392 : 359;
      const serviceX = wide ? 817 : 500, serviceY = wide ? 392 : 799;
      const appWidth = wide ? 248 : 470, boxHeight = 180;
      const appEl = group(g), serviceEl = group(g);
      const appFrame = b.panel(appEl, appX - appWidth / 2, appY - boxHeight / 2, appWidth, boxHeight);
      const serviceFrame = b.panel(serviceEl, serviceX - appWidth / 2, serviceY - boxHeight / 2, appWidth, boxHeight);
      text(appEl, clean(p.app, "App del clima", 25), appX, appY - 58,
        { size: wide ? 25 : 37, anchor: "middle", max: appWidth - 22 });
      const appSketch = sketch(ctx, appEl, "phone", appX, appY + 20, wide ? 75 : 95, P.ink);
      const screen = group(appEl);
      b.panel(screen, appX - (wide ? 104 : 197), appY - 26, wide ? 208 : 394, wide ? 88 : 87, true);
      text(screen, answer, appX, appY + 18, {
        size: wide ? 42 : 60, anchor: "middle", max: wide ? 185 : 367, color: P.accent, weight: 900,
      });
      text(serviceEl, clean(p.service, "Servicio del clima", 26), serviceX, serviceY - 58,
        { size: wide ? 24 : 37, anchor: "middle", max: appWidth - 20 });
      const serviceSketch = sketch(ctx, serviceEl, iconName(p.icon, "cloud"), serviceX, serviceY + 16,
        wide ? 87 : 102, P.ink);
      const wires = group(g);
      const outgoing = route(wires, wide ? "M313 366 Q505 217 687 366" : "M381 452 Q204 585 381 705", P);
      const incoming = route(wires, wide ? "M687 420 Q490 578 313 420" : "M619 705 Q796 585 619 452", P);
      const tagWidth = wide ? 210 : 310;
      const req = tag(b, g, requested, tagWidth, wide ? 25 : 37, false);
      const res = tag(b, g, answer, wide ? 149 : 229, wide ? 31 : 46);
      const requestPulse = marker(b, ctx, g, null, wide ? 13 : 19);
      const answerPulse = marker(b, ctx, g, null, wide ? 15 : 20);
      const checkService = signal(serviceEl, P, serviceX, serviceY + 13, wide ? 58 : 68);
      const checkApp = signal(appEl, P, appX, appY + 20, wide ? 63 : 73);
      const stateY = wide ? 214 : 223;
      const states = [
        text(g, "1. La app hace una solicitud", 500, stateY, { color: P.ink, size: wide ? 34 : 45, anchor: "middle" }),
        text(g, "2. El servicio envía la respuesta", 500, stateY, { color: P.ink, size: wide ? 34 : 45, anchor: "middle" }),
        text(g, "3. La app muestra el dato", 500, stateY, { color: P.accent, size: wide ? 36 : 47, anchor: "middle" }),
      ];
      return b.finish((q, t) => {
        reveal(appEl, step(q, .05, .17), wide ? -25 : 0, wide ? 0 : -28);
        reveal(serviceEl, step(q, .12, .23), wide ? 25 : 0, wide ? 0 : 28);
        R.draw(appSketch, q, { start: .062, dur: .13, stagger: .005, t });
        R.draw(serviceSketch, q, { start: .138, dur: .145, stagger: .006, t });
        opacity(wires, step(q, .11, .24));
        const send = .5 * step(q, .17, .26) + .5 * step(q, .32, .414);
        const receive = .5 * step(q, .469, .565) + .5 * step(q, .616, .73);
        outgoing.draw(send, q < .436 ? 1 : .55);
        incoming.draw(receive);
        checkService(step(q, .397, .543));
        checkApp(step(q, .714, .837));
        serviceFrame.setAttribute("stroke", q >= .39 && q < .73 ? P.accent : P.muted);
        appFrame.setAttribute("stroke", q >= .71 ? P.accent : P.muted);
        const onRoute = progress => step(progress, .16, .29) * (1 - step(progress, .67, .79));
        const reqVisible = onRoute(send), resVisible = onRoute(receive);
        placeOn(req, outgoing, send, reqVisible);
        placeOn(res, incoming, receive, resVisible);
        requestPulse.move(outgoing.point(send), q >= .17 && q < .414 ? 1 - reqVisible : 0, 1, false);
        answerPulse.move(incoming.point(receive), q >= .469 && q < .73 ? 1 - resVisible : 0);
        reveal(screen, step(q, .719, .832), 0, 11);
        const active = q < .45 ? 0 : q < .721 ? 1 : 2;
        const starts = [.12, .45, .721];
        states.forEach((element, i) => opacity(element, i === active ? step(q, starts[i], starts[i] + .065) : 0));
      });
    },
  });
})();

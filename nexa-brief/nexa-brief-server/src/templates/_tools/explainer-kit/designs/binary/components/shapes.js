/* =============================================================================
   binary · componentes de FORMA (declaran points() → el campo 0/1 los dibuja)
   -----------------------------------------------------------------------------
   Convenciones para todos:
   · las cajas se calculan desde ctx.stage.content (sirve en 9:16 y 16:9);
   · `points()` es puro (mismos params → mismos puntos) y se cachea;
   · `render(lt)` dibuja SOLO lo que no son glifos (rótulos, anillos, líneas)
     en ctx.g.top, con su propia entrada/salida según lt y beat.dur.
   ========================================================================== */
(function () {
  const K = Kit, B = Kit.binary, { clamp, lerp, prog, ease } = K;
  const cellOf = (ctx, k = 1) => ctx.stage.u * (ctx.C.binary?.cell ?? 1.15) * k;
  /** entrada/salida de los rótulos; `delay` = esperar a que el campo arme la forma (≈ morph·0.5) */
  const fadeIO = (lt, dur, a = 0.5, b = 0.45, delay = 0) => clamp((lt - delay) / a) * clamp((dur - lt) / b + 0.15);
  /** caja centrada dentro del contenido con fracción `f` del lado */
  const boxIn = (ctx, f = 0.8, ar = 1) => {
    const c = ctx.stage.content; let w = c.w * f, h = w / ar;
    if (h > c.h * f) { h = c.h * f; w = h * ar; }
    return { x: c.x + (c.w - w) / 2, y: c.y + (c.h - h) / 2, w, h };
  };

  Object.assign(B, { cellOf, fadeIO, boxIn });   /* compartidos con ui.js y componentes nuevos */

  /* ------------------------------------------------------------------ título */
  /** caja del título: casi todo el cuadro (el gancho visual de los primeros segundos) */
  const titleBox = (ctx, p) => {
    const { W, H, portrait } = ctx.stage, w = W * p.fill, h = portrait ? H * 0.6 : H * 0.66;
    return { x: (W - w) / 2, y: (portrait ? H * 0.47 : H * 0.5) - h / 2, w, h };
  };
  const titleText = (ctx, p) => (ctx.stage.portrait && p.textPortrait ? p.textPortrait : p.text);
  K.register({
    name: "binary.title", tags: ["intro", "texto", "gancho"], layer: "main",
    summary: "Título de apertura GIGANTE hecho de 0 y 1 (~80% del cuadro, estilo cartel: cada renglón ocupa todo el ancho) con antetítulo y línea; las partículas convergen desde el polvo.",
    example: { text: "LA NOCHE\nQUE CAMBIÓ\nBERLÍN", textPortrait: "LA NOCHE\nQUE CAMBIÓ\nBERLÍN", kicker: "BERLÍN · 1989", fill: 0.93, treatment: "clear" },
    params: {
      text: { type: "string", required: true, doc: "Título; '\\n' parte renglones (2-4 renglones cortos)." },
      textPortrait: { type: "string", default: "", doc: "Cortes alternativos para 9:16 (más renglones = letras más grandes)." },
      kicker: { type: "string", default: "", doc: "Antetítulo chico en mono (época, protagonista)." },
      treatment: { type: "enum", options: ["classic", "clear"], default: "classic", doc: "Claro amplía los glifos, eleva el blanco y cambia la entrada." },
      fit: { type: "enum", options: ["lines", "block"], default: "lines", doc: "lines = cada renglón al ancho total (cartel); block = mismo tamaño." },
      font: { type: "string", default: "900 100px 'Inter', sans-serif", doc: "Fuente canvas del título." },
      fill: { type: "number", default: 0.9, min: 0.4, max: 1, doc: "Fracción del ancho del cuadro que ocupa." },
      morph: { type: "number", default: 1.6, doc: "Segundos que tardan las partículas en armar el título." },
    },
    points(ctx, p) {
      const box = titleBox(ctx, p), clear = p.treatment === "clear";
      const points = B.sampleText(titleText(ctx, p), box, {
        font: p.font, fit: p.fit, lead: 1.1, cell: cellOf(ctx, clear ? 1.12 : 0.85), jitter: clear ? 0.045 : 0.2, alpha: 0.95, edge: true,
      });
      if (clear) {
        B.clearText(points, 2);
        for (const point of points) point.o = (point.x - box.x) / box.w * 0.75 + (point.y - box.y) / box.h * 0.25;
      }
      return B.pack(points, ctx.family.binary.N);
    },
    reveal: (lt, beat, p) => p.treatment === "clear" ? prog(lt, 0, p.morph, "inOut") + 0.001 : 2,
    motion: (lt, beat) => ({ s: beat.params?.treatment === "clear" ? lerp(0.94, 1, prog(lt, 0, 1.4, "out")) : 1 + lt * 0.006, x: 0, y: 0, r: 0 }),
    create(ctx, p) {
      ctx.beat.hideCaptions = ctx.beat.hideCaptions ?? true;
      const C = ctx.C.palette;
      return { render(lt, b) {
        const { W, u } = ctx.stage, G = ctx.g.top, a = fadeIO(lt, b.dur, 0.8, 0.5), bx = titleBox(ctx, p);
        if (p.kicker) B.tag(G, p.kicker, W / 2, bx.y - u * 4, { u, size: 1.6, alpha: a, bg: C.ink, color: C.bg });
        G.save(); G.globalAlpha = a * 0.6; G.fillStyle = C.ink;
        const lw = W * 0.5 * prog(lt, 0.4, 1.2); G.fillRect(W / 2 - lw / 2, bx.y + bx.h + u * 3, lw, Math.max(1, u * 0.12)); G.restore();
      } };
    },
  });

  /* ------------------------------------------------------------------ palabra / número */
  const wordText = (ctx, p) => (ctx.stage.portrait && p.textPortrait ? p.textPortrait : p.text);
  K.register({
    name: "binary.word", tags: ["texto", "número", "impacto"], layer: "main",
    summary: "Palabra o número grande hecho de glifos. El tratamiento claro da más cuerpo al texto y permite usar cortes específicos para móvil.",
    example: { text: "LA SEÑAL\nSE APAGÓ", kicker: "ATLÁNTICO · 1858", note: "EL CABLE DEJÓ DE RESPONDER", treatment: "clear" },
    params: {
      text: { type: "string", required: true, doc: "Texto; '\\n' parte renglones." },
      kicker: { type: "string", default: "", doc: "Etiqueta blanca arriba (mono)." },
      note: { type: "string", default: "", doc: "Línea chica mono debajo." },
      textPortrait: { type: "string", default: "", doc: "Cortes alternativos para 9:16." },
      treatment: { type: "enum", options: ["classic", "clear"], default: "classic", doc: "Claro usa glifos blancos, más grandes y con más contraste." },
      size: { type: "number", default: 0.86, min: 0.3, max: 1, doc: "Fracción del ancho de contenido." },
      font: { type: "string", default: "900 100px 'Inter', sans-serif", doc: "Fuente canvas." },
      morph: { type: "number", default: 1.0, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const text = wordText(ctx, p), c = ctx.stage.content, w = c.w * p.size;
      const h = Math.min(c.h * 0.7, w * 0.42 * String(text).split("\n").length);
      const clear = p.treatment === "clear";
      const points = B.sampleText(text, { x: c.x + (c.w - w) / 2, y: ctx.stage.cy - h / 2, w, h }, {
        font: p.font, cell: cellOf(ctx, clear ? 1.08 : 0.85), jitter: clear ? 0.04 : 0.2, alpha: 0.95, edge: true,
      });
      return B.pack(clear ? B.clearText(points, 2) : points, ctx.family.binary.N);
    },
    motion: lt => ({ s: 1 + lt * 0.008 }),
    create(ctx, p) {
      return { render(lt, b) {
        const { u, cx, cy, content } = ctx.stage, G = ctx.g.top, a = fadeIO(lt, b.dur, 0.7);
        const lines = String(wordText(ctx, p)).split("\n").length, h = Math.min(content.h * 0.7, content.w * p.size * 0.42 * lines);
        if (p.kicker) B.tag(G, p.kicker, cx, cy - h / 2 - u * 4, { u, size: 1.6, alpha: a });
        if (p.note) B.mono(G, p.note, cx, cy + h / 2 + u * 4, { u, size: 1.5, alpha: a * 0.8, spacing: u * 0.25 });
      } };
    },
  });

  /* ------------------------------------------------------------------ retrato */
  K.register({
    name: "binary.portrait", tags: ["persona", "imagen", "histórico"], layer: "main",
    summary: "Retrato en glifos 0 y 1. Los mosaicos redondo y cuadrado permiten encuadrar el rostro y conservar el detalle al ampliar.",
    example: { src: "assets/media/turing.jpg", caption: "Alan Turing", sub: "RETRATO DE JUVENTUD",
      portraitShape: "circle", zoom: 1.45, focusX: 0.51, focusY: 0.30, cell: 1.35, contrast: 1.18 },
    params: {
      src: { type: "image", required: true, doc: "Imagen (mejor fondo oscuro/limpio y rostro centrado)." },
      caption: { type: "string", default: "", doc: "Nombre en serif itálica debajo." },
      portraitShape: { type: "enum", options: ["classic", "circle", "square"], default: "classic", doc: "Contorno del mosaico. Círculo y cuadrado usan glifos de alto contraste." },
      zoom: { type: "number", min: 1, max: 3, default: 1, doc: "Acercamiento al rostro en los mosaicos." },
      focusX: { type: "number", min: 0, max: 1, default: 0.5, doc: "Centro horizontal del recorte." },
      focusY: { type: "number", min: 0, max: 1, default: 0.5, doc: "Centro vertical del recorte." },
      sub: { type: "string", default: "", doc: "Línea mono debajo del nombre (rol, años)." },
      size: { type: "number", default: 0.86, min: 0.3, max: 1, doc: "Fracción del contenido." },
      contrast: { type: "number", default: 1.3, doc: "Contraste aplicado antes de muestrear." },
      brightness: { type: "number", default: 1.05, doc: "Brillo aplicado antes de muestrear." },
      threshold: { type: "number", default: 0.08, doc: "Brillo mínimo para poner un glifo (más alto = menos fondo)." },
      counter: { type: "object", default: null, doc: "{from,to,label,dur} — año que rueda debajo (p.ej. 2026 → 1940)." },
      cell: { type: "number", default: 0.72, min: 0.5, max: 1.4, doc: "Tamaño de celda (más chico = más detalle, más partículas)." },
      morph: { type: "number", default: 1.4, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const im = ctx.img(p.src), mosaic = p.portraitShape !== "classic";
      const bx = boxIn(ctx, p.size, mosaic ? 1 : 0.8);
      const options = { cell: cellOf(ctx, p.cell), contrast: p.contrast, brightness: p.brightness, threshold: p.threshold };
      const points = mosaic ? B.samplePortrait(im, bx, {
        ...options, shape: p.portraitShape, treatment: "clear", zoom: p.zoom, focusX: p.focusX, focusY: p.focusY,
        max: ctx.family.binary.N,
      }) : B.sampleImage(im, bx, options);
      return B.pack(points, ctx.family.binary.N);
    },
    motion: lt => ({ s: 1.02 + lt * 0.01 }),
    create(ctx, p) {
      return { render(lt, b) {
        const { u, cx } = ctx.stage, G = ctx.g.top, bx = boxIn(ctx, p.size, p.portraitShape === "classic" ? 0.8 : 1), a = fadeIO(lt, b.dur, 1.2);
        let y = bx.y + bx.h + u * 3.2;
        if (p.counter) {
          const c = p.counter, q = prog(lt, 0.2, c.dur ?? 2.2, "inOut"), v = Math.round(lerp(c.from, c.to, q));
          const txt = (v < 0 ? `${-v} a.C.` : String(v)) + (c.label ? " " + c.label : "");
          G.save(); G.globalAlpha = a; G.fillStyle = "#eaeaea"; G.font = `400 ${u * 3.4}px 'Playfair Display', serif`; G.textAlign = "center"; G.fillText(txt, cx, y + u * 2); G.restore();
          /* regla de marcas bajo el retrato */
          G.save(); G.globalAlpha = a * 0.45; G.fillStyle = "#cfcfcf";
          for (let k = -20; k <= 20; k++) G.fillRect(cx + k * u * 2.2, y - u * 2.4, Math.max(1, u * 0.1), k % 5 ? u * 0.6 : u * 1.2);
          G.restore(); y += u * 6;
        }
        if (p.caption) { G.save(); G.globalAlpha = a; G.fillStyle = "#f0f0f0"; G.font = `italic 400 ${u * 3}px 'Playfair Display', serif`; G.textAlign = "center"; G.fillText(p.caption, cx, y); G.restore(); y += u * 3.2; }
        if (p.sub) B.mono(G, p.sub, cx, y, { u, size: 1.3, alpha: a * 0.75, spacing: u * 0.2 });
      } };
    },
  });

  /* ------------------------------------------------------------------ icono */
  function iconBox(ctx, p) {
    return boxIn(ctx, p.size, B.iconAspect(p.icon));
  }

  K.register({
    name: "binary.icon", tags: ["objeto", "símbolo"], layer: "main",
    summary: "Construye un objeto con 0 y 1. En el tratamiento claro, el contorno se arma antes que el relleno y permite señalar hasta dos detalles.",
    example: { icon: "cableShip", tag: "BUQUE CABLERO", caption: "ESQUEMA DE UN BARCO PARA TENDER CABLE", size: 0.97, treatment: "clear",
      callouts: [{ label: "RODILLO", x: 0.14, y: 0.69 }, { label: "BRAZO DE CARGA", x: 0.76, y: 0.52 }] },
    params: {
      icon: { type: "icon", required: true, doc: "Nombre en binary/icons.js, 'text:X' (un carácter) o 'svg:<path 100×100>'." },
      size: { type: "number", default: 0.62, min: 0.15, max: 1, doc: "Fracción del contenido." },
      tag: { type: "string", default: "", doc: "Rótulo sobre la forma." },
      caption: { type: "string", default: "", doc: "Pie debajo del objeto." },
      treatment: { type: "enum", options: ["classic", "clear"], default: "classic", doc: "Claro arma el contorno y el relleno por etapas con dígitos blancos." },
      outline: { type: "bool", default: false, doc: "Solo el contorno (más liviano y técnico)." },
      spin: { type: "number", default: 0, doc: "Giro lento en vueltas por segundo (0 = quieto)." },
      morph: { type: "number", default: 1.1, doc: "Segundos de armado." },
      callouts: { type: "array", default: [], doc: "Hasta dos detalles {label, x, y} entre 0 y 1 en la caja del icono. Se muestran en tratamiento claro y con el objeto quieto." },
    },
    points(ctx, p) {
      const bx = iconBox(ctx, p), clear = p.treatment === "clear";
      const pts = B.sampleShape((g, w, h) => B.drawIcon(g, p.icon, w, h), bx, {
        cell: cellOf(ctx, p.outline ? 0.7 : clear ? 1.18 : 1), edge: true, jitter: clear ? 0.04 : 0.6,
      });
      const shape = p.outline ? pts.filter(point => point.s === 1) : pts;
      if (clear) {
        for (const point of shape) {
          const edge = point.s === 1;
          point.c = 1;
          point.a = edge ? 1 : 0.82;
          point.s = edge ? 2 : 1;
          point.glyphScale = edge ? 1.38 : 1.31;
          point.o = (edge ? 0 : 0.38) + (point.x - bx.x) / bx.w * 0.60;
        }
      }
      return B.pack(shape, ctx.family.binary.N);
    },
    reveal: (lt, b, p) => p.treatment === "clear" ? prog(lt, 0.08, Math.max(0.12, p.morph * 1.33), "inOut") + 0.001 : 2,
    motion: (lt, b) => ({
      s: b.params?.treatment === "clear" ? lerp(0.92, 1, prog(lt, 0, 1.36, "out")) : 1 + lt * 0.012,
      r: (b.params?.spin || 0) * lt * Math.PI * 2,
    }),
    create(ctx, p) {
      const { u, cx, content: c, portrait } = ctx.stage, G = ctx.g.top, bx = iconBox(ctx, p);
      const anchor = !p.spin && Array.isArray(p.callouts) ? p.callouts.slice(0, 2).filter(q => q?.label) : [];
      return { render(lt, b) {
        if (p.treatment !== "clear") {
          const a = fadeIO(lt, b.dur, 0.9);
          if (p.tag) B.tag(G, p.tag, cx, bx.y - u * 2.5, { u, size: 1.5, alpha: a });
          if (p.caption) B.mono(G, p.caption.toUpperCase(), cx, bx.y + bx.h + u * 3.5, { u, size: 1.4, alpha: a * 0.85, spacing: u * 0.25 });
          return;
        }
        if (lt < 0 || lt >= b.dur || (!p.tag && !p.caption && !anchor.length)) return;
        const a = prog(lt, 0.1, 0.45);
        const top = Math.min(c.y + u * 4, bx.y - u * 3.3);
        const bottom = Math.max(c.y + c.h - u * 0.4, bx.y + bx.h + u * 5.8);
        if (p.tag) B.mono(G, p.tag.toUpperCase(), cx, top, { u, size: portrait ? 3.1 : 3.4, weight: 800, alpha: a, color: "#fff", maxWidth: c.w });
        if (p.caption) B.mono(G, p.caption.toUpperCase(), cx, bottom, { u, size: 2.15, alpha: a * 0.88, maxWidth: c.w });
        const ruleY = top + u * 4.5;
        G.save();
        G.strokeStyle = "#fff";
        G.globalAlpha = a * 0.25;
        G.lineWidth = Math.max(1, 0.12 * u);
        G.beginPath();
        G.moveTo(c.x, ruleY);
        G.lineTo(c.x + c.w, ruleY);
        G.stroke();
        G.restore();
        anchor.forEach((detail, index) => {
          const q = prog(lt, Math.max(1.35, p.morph * 1.3) + index * 0.26, 0.53, "inOut");
          if (!q) return;
          const x = bx.x + clamp(Number(detail.x) || 0) * bx.w;
          const y = bx.y + clamp(Number(detail.y) || 0) * bx.h;
          const tx = c.x + c.w * (index === 0 ? 0.22 : 0.78);
          const ty = bottom - u * 6.2;
          G.save();
          G.globalAlpha = q * 0.72;
          G.beginPath();
          G.strokeStyle = "#fff";
          G.lineWidth = Math.max(1, 0.16 * u);
          G.moveTo(x, y + u * 1.1);
          G.lineTo(x, lerp(y, ty - u * 2.6, q));
          G.lineTo(lerp(x, tx, q), lerp(y, ty - u * 2.6, q));
          G.stroke();
          G.restore();
          B.ring(G, x, y, u * 1.25, { color: "#fff", alpha: q, width: Math.max(1, 0.19 * u) });
          B.mono(G, detail.label, tx, ty, { u, size: 2.0, weight: 700, color: "#fff", alpha: q, maxWidth: c.w * 0.40 });
        });
      } };
    },
  });

  /* ------------------------------------------------------------------ órbita */
  K.register({
    name: "binary.orbit", tags: ["proceso", "ciclo", "diagrama"], layer: "main",
    summary: "Ciclo: forma central de glifos dentro de un anillo punteado con 2-6 etapas alrededor; un punto recorre el anillo y la etapa activa se ilumina.",
    example: { icon: "gear", labels: ["PROBAR", "MEDIR", "AJUSTAR", "REPETIR"], tags: ["CICLO DE PRUEBAS"], period: 4, treatment: "clear" },
    params: {
      icon: { type: "icon", default: "bulb", doc: "Forma central." },
      labels: { type: "array", default: ["HACER", "OBSERVAR", "CAMBIAR", "INTENTAR"], doc: "Etapas alrededor (sentido horario desde arriba)." },
      tags: { type: "array", default: [], doc: "Etiquetas que se alternan sobre la forma central." },
      treatment: { type: "enum", options: ["classic", "clear"], default: "classic", doc: "Claro amplía los glifos, eleva el blanco y cambia la entrada." },
      period: { type: "number", default: 3.2, doc: "Segundos por vuelta del punto." },
      morph: { type: "number", default: 1.1, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const c = ctx.stage.content, R = Math.min(c.w, c.h) * 0.42, clear = p.treatment === "clear";
      const half = R * (clear ? 0.72 : 0.60), bx = { x: ctx.stage.cx - half, y: ctx.stage.cy - half - R * 0.02, w: half * 2, h: half * 2 };
      const points = B.sampleShape((g, w, h) => B.drawIcon(g, p.icon, w, h), bx, { cell: cellOf(ctx, clear ? 1.1 : 0.85), edge: true, jitter: clear ? 0.07 : 0.5 });
      return B.pack(clear ? B.clearText(points, 2) : points, ctx.family.binary.N);
    },
    motion: lt => ({ s: 1 + Math.sin(lt * 1.4) * 0.01 }),
    create(ctx, p) {
      return { render(lt, b) {
        const { u, cx, cy, content } = ctx.stage, G = ctx.g.top, R = Math.min(content.w, content.h) * 0.42, a = fadeIO(lt, b.dur, 0.8);
        const draw = prog(lt, 0.2, 1.0, "inOut");
        B.ring(G, cx, cy, R, { color: "rgba(230,230,230,.45)", dash: [u * 0.25, u * 0.6], alpha: a, a0: -Math.PI / 2, a1: -Math.PI / 2 + draw * Math.PI * 2 });
        const n = p.labels.length, ang = -Math.PI / 2 + ((lt - 0.6) / p.period) * Math.PI * 2;
        if (p.treatment === "clear" && lt > 0.6) {
          B.ring(G, cx, cy, R, { color: "#fff", width: Math.max(2, u * 0.4), alpha: a * 0.86, a0: ang - 0.62, a1: ang });
        }
        const active = ((Math.floor(((ang + Math.PI / 2) / (Math.PI * 2)) * n + 0.5) % n) + n) % n;
        p.labels.forEach((lab, k) => {
          const th = -Math.PI / 2 + k * Math.PI * 2 / n, x = cx + Math.cos(th) * R, y = cy + Math.sin(th) * R;
          G.save(); G.globalAlpha = a; G.fillStyle = "#ddd"; G.beginPath(); G.arc(x, y, u * 0.55, 0, 7); G.fill(); G.restore();
          const ox = Math.cos(th) * u * 5, oy = Math.sin(th) * u * 3.2;
          B.mono(G, lab, x + ox, y + oy, { u, size: k === active && lt > 0.6 ? 1.6 : 1.25, weight: k === active ? 800 : 500, color: k === active ? "#fff" : "#9a9a9a", alpha: a * draw, spacing: u * 0.2 });
        });
        if (lt > 0.6) { const x = cx + Math.cos(ang) * R, y = cy + Math.sin(ang) * R; G.save(); G.globalAlpha = a; G.fillStyle = "#fff"; G.shadowColor = "#fff"; G.shadowBlur = u * 2; G.beginPath(); G.arc(x, y, u * 0.9, 0, 7); G.fill(); G.restore(); }
        if (p.tags.length && lt > 0.8) { const k = Math.floor((lt - 0.8) / (p.period / 2)) % p.tags.length; B.tag(G, p.tags[k], cx, cy - R * 0.72, { u, size: 1.35, alpha: a }); }
      } };
    },
  });

  /* ------------------------------------------------------------------ curva / gráfico */
  K.register({
    name: "binary.chart", tags: ["datos", "tendencia"], layer: "main",
    summary: "Curva de datos hecha de glifos que se dibuja de izquierda a derecha sobre ejes finos; etiqueta en el punto final ('DÍAS → HORAS').",
    example: { curve: "decay", startLabel: "SEÑAL FUERTE", endLabel: "SEÑAL DÉBIL", axisX: "DISTANCIA · ESQUEMA", treatment: "clear" },
    params: {
      curve: { type: "enum", options: ["decay", "growth", "linear", "s"], default: "decay", doc: "Forma de la curva." },
      startLabel: { type: "string", default: "", doc: "Etiqueta del punto inicial." },
      endLabel: { type: "string", default: "", doc: "Etiqueta del punto final." },
      axisX: { type: "string", default: "", doc: "Nombre del eje X." },
      axisY: { type: "string", default: "", doc: "Nombre del eje Y." },
      treatment: { type: "enum", options: ["classic", "clear"], default: "classic", doc: "Claro amplía los glifos, eleva el blanco y cambia la entrada." },
      drawSec: { type: "number", default: 2.2, doc: "Segundos que tarda en dibujarse la curva." },
      morph: { type: "number", default: 0.6, doc: "Segundos de armado." },
    },
    points(ctx, p) {
      const bx = boxIn(ctx, p.treatment === "clear" ? 0.88 : 0.8, p.treatment === "clear" && !ctx.stage.portrait ? 1.65 : 1.15), out = [], f = { decay: x => Math.exp(-4 * x) * 0.92 + 0.04, growth: x => (Math.exp(3.4 * x) - 1) / (Math.exp(3.4) - 1) * 0.92 + 0.04, linear: x => 0.08 + x * 0.84, s: x => 0.06 + 0.88 / (1 + Math.exp(-10 * (x - 0.5))) }[p.curve];
      const r = K.rng(5);
      const clear = p.treatment === "clear";
      const n = clear ? Math.ceil(bx.w / (ctx.stage.u * 0.8)) : 2600;
      for (let k = 0; k < n; k++) {
        if (clear) {
          const x = k / Math.max(1, n - 1), y = f(x);
          for (const lane of [-2, -1, 0, 1, 2]) {
            out.push({ x: bx.x + x * bx.w, y: bx.y + (1 - y) * bx.h + lane * ctx.stage.u * 0.72,
              a: 1 - Math.abs(lane) * 0.22, s: Math.abs(lane) === 2 ? 1 : 2, g: K.hash(k + lane * n) % 2, c: 1, o: x });
          }
          continue;
        }
        const x = r(), y = f(x), spread = (r() - 0.5) * (0.03 + 0.05 * r()) * bx.h;
        out.push({ x: bx.x + x * bx.w, y: bx.y + (1 - y) * bx.h + spread, a: 0.5 + r() * 0.5, s: Math.abs(spread) < bx.h * 0.008 ? 1 : 0, g: r() < .5 ? 0 : 1, o: x });
      }
      out.sort((a, b) => a.o - b.o);
      return B.pack(out, ctx.family.binary.N);
    },
    reveal: (lt, b, p) => clamp((lt - 0.3) / (p.drawSec || 2.2)) + 1e-6,
    create(ctx, p) {
      return { render(lt, b) {
        const { u } = ctx.stage, G = ctx.g.top, bx = boxIn(ctx, p.treatment === "clear" ? 0.88 : 0.8, p.treatment === "clear" && !ctx.stage.portrait ? 1.65 : 1.15), a = fadeIO(lt, b.dur, 0.6);
        G.save(); G.globalAlpha = a * 0.5; G.strokeStyle = "#ddd"; G.lineWidth = Math.max(1, u * 0.12);
        G.beginPath(); G.moveTo(bx.x, bx.y); G.lineTo(bx.x, bx.y + bx.h); G.lineTo(bx.x + bx.w * prog(lt, 0, 0.8), bx.y + bx.h); G.stroke(); G.restore();
        if (p.axisX) B.mono(G, p.axisX, bx.x + bx.w, bx.y + bx.h + u * 2.6, { u, size: 1.1, align: "right", alpha: a * 0.6 });
        if (p.axisY) B.mono(G, p.axisY, bx.x, bx.y - u * 2, { u, size: 1.1, align: "left", alpha: a * 0.6 });
        const f = { decay: x => Math.exp(-4 * x) * 0.92 + 0.04, growth: x => (Math.exp(3.4 * x) - 1) / (Math.exp(3.4) - 1) * 0.92 + 0.04, linear: x => 0.08 + x * 0.84, s: x => 0.06 + 0.88 / (1 + Math.exp(-10 * (x - 0.5))) }[p.curve];
        if (p.startLabel) B.tag(G, p.startLabel, bx.x + u * 2, bx.y + (1 - f(0)) * bx.h - u * 3, { u, size: 1.3, align: "left", alpha: a * prog(lt, 0.5, 0.4) });
        if (p.treatment === "clear" && lt > 0.3) {
          const head = prog(lt, 0.3, p.drawSec);
          B.ring(G, bx.x + head * bx.w, bx.y + (1 - f(head)) * bx.h, u * 1.9, { width: Math.max(2, u * 0.24), color: "#fff", alpha: a });
        }
        const done = prog(lt, 0.3 + p.drawSec, 0.4);
        if (p.endLabel && done > 0) B.tag(G, p.endLabel, bx.x + bx.w, bx.y + (1 - f(1)) * bx.h - u * 3, { u, size: 1.3, align: "right", alpha: a * done });
      } };
    },
  });

  /* ------------------------------------------------------------------ marco con foto */
  K.register({
    name: "binary.frame", tags: ["foto", "documento", "evidencia"], layer: "main",
    summary: "Foto documental en blanco y negro rodeada por dígitos. Permite ver la toma completa o elegir un recorte dentro del marco.",
    example: { src: "assets/media/bletchley.jpg", title: "Bletchley Park", sub: "INGLATERRA · ARCHIVO",
      treatment: "archive", fit: "contain", size: 0.88 },
    params: {
      src: { type: "image", required: true, doc: "Foto (se muestra en escala de grises)." },
      title: { type: "string", default: "", doc: "Título en serif itálica bajo la foto." },
      sub: { type: "string", default: "", doc: "Ficha mono bajo el título." },
      ar: { type: "number", default: 0, doc: "Proporción del marco (0 = la de la foto)." },
      treatment: { type: "enum", options: ["classic", "archive"], default: "classic", doc: "Archivo refuerza el borde en dígitos y conserva más luz en la foto." },
      fit: { type: "enum", options: ["cover", "contain"], default: "cover", doc: "Ajuste de la imagen: encuadrada o completa." },
      focusX: { type: "number", min: 0, max: 1, default: 0.5, doc: "Centro horizontal del recorte cuando el ajuste es cover." },
      focusY: { type: "number", min: 0, max: 1, default: 0.5, doc: "Centro vertical del recorte cuando el ajuste es cover." },
      size: { type: "number", default: 0.82, min: 0.3, max: 1, doc: "Fracción del contenido." },
      tilt: { type: "number", default: 0, doc: "Inclinación del marco en grados." },
      morph: { type: "number", default: 1.0, doc: "Segundos de armado del marco." },
      ...K.brandLogo.params,
    },
    points(ctx, p) {
      const im = ctx.img(p.src), ar = p.ar || (im ? im.width / im.height : 1.4), bx = boxIn(ctx, p.size, ar), out = [], archive = p.treatment === "archive", step = ctx.stage.u * (archive ? 0.91 : 0.75), r = K.rng(31);
      const pad = ctx.stage.u * 1.6, X0 = bx.x - pad, Y0 = bx.y - pad, X1 = bx.x + bx.w + pad, Y1 = bx.y + bx.h + pad;
      for (let k = 0; k < 2; k++) {                  /* doble borde de glifos */
        const o = k * ctx.stage.u * 0.9;
        for (let x = X0 - o; x <= X1 + o; x += step) { out.push({ x, y: Y0 - o, a: 0.8 - k * 0.35, g: r() < .5 ? 0 : 1, s: 0 }); out.push({ x, y: Y1 + o, a: 0.8 - k * 0.35, g: r() < .5 ? 0 : 1, s: 0 }); }
        for (let y = Y0 - o; y <= Y1 + o; y += step) { out.push({ x: X0 - o, y, a: 0.8 - k * 0.35, g: r() < .5 ? 0 : 1, s: 0 }); out.push({ x: X1 + o, y, a: 0.8 - k * 0.35, g: r() < .5 ? 0 : 1, s: 0 }); }
      }
      return B.pack(archive ? B.clearText(out) : out, ctx.family.binary.N);
    },
    motion: (lt, b) => ({ s: 1 + lt * 0.006, r: (b.params?.tilt || 0) * Math.PI / 180 }),
    create(ctx, p) {
      const im = ctx.img(p.src);
      const ar = p.ar || (im ? im.width / im.height : 1.4);
      const logo = K.brandLogo.attach(ctx, p, boxIn(ctx, p.size, ar));
      let gray = null;
      if (im) { gray = document.createElement("canvas"); gray.width = im.width; gray.height = im.height; const g = gray.getContext("2d"); g.filter = p.treatment === "archive" ? "grayscale(1) contrast(1.05)" : "grayscale(1) contrast(1.12) brightness(0.92)"; g.drawImage(im, 0, 0); }
      return { render(lt, b) {
        const { u, cx } = ctx.stage, G = ctx.g.top, ar = p.ar || (im ? im.width / im.height : 1.4), bx = boxIn(ctx, p.size, ar);
        const a = clamp((lt - (p.morph * 0.6)) / 0.6) * clamp((b.dur - lt) / 0.4 + 0.1), s = 1 + lt * 0.006;
        if (gray) {
          G.save(); G.globalAlpha = a; G.translate(cx, ctx.stage.cy); G.rotate((p.tilt || 0) * Math.PI / 180); G.scale(s, s); G.translate(-cx, -ctx.stage.cy);
          /* encuadre "cover" dentro del marco + zoom lento interno */
          const iar = gray.width / gray.height, z = 1.04 + lt * 0.01; let sw = gray.width, sh = gray.height;
          if (iar > ar) sw = gray.height * ar; else sh = gray.width / ar;
          sw /= z; sh /= z;
          if (p.fit === "contain") {
            const image = B.imageBounds(gray, bx);
            G.drawImage(gray, image.x, image.y, image.w, image.h);
          } else {
            const sx = clamp(gray.width * p.focusX - sw / 2, 0, gray.width - sw);
            const sy = clamp(gray.height * p.focusY - sh / 2, 0, gray.height - sh);
            G.drawImage(gray, sx, sy, sw, sh, bx.x, bx.y, bx.w, bx.h);
          }
          G.restore();
        }
        const ta = fadeIO(lt, b.dur, 1.2);
        let y = bx.y + bx.h + u * 5.5;
        if (p.title) { G.save(); G.globalAlpha = ta; G.fillStyle = "#f0f0f0"; G.font = `italic 400 ${u * 3}px 'Playfair Display', serif`; G.textAlign = "center"; G.fillText(p.title, cx, y); G.restore(); y += u * 3.4; }
        if (p.sub) B.mono(G, p.sub, cx, y, { u, size: 1.2, alpha: ta * 0.7, spacing: u * 0.25 });
        if (logo) logo.render(lt);
      }, dispose() { if (logo) logo.dispose(); } };
    },
  });
})();

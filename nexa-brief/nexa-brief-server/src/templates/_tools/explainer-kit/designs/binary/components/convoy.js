(function () {
  const K = Kit, B = K.binary;
  const { clamp, lerp, prog } = K;

  K.register({
    name: "binary.convoy", tags: ["mar", "transporte", "rutas", "formación"], layer: "main",
    summary: "Sigue un grupo de vehículos por una ruta de 0 y 1 con origen, destino y contactos opcionales. Sirve para explicar cruces, desvíos y encuentros.",
    example: { mode: "reroute", ships: 4, subs: 1, label: "CONVOY DE SUMINISTROS", from: "PUERTO", to: "CANAL",
      contactName: "PASO CERRADO", contactIcon: "barrier", convoyName: "CARGUEROS", tag: "DESVÍO COMPLETADO" },
    params: {
      mode: { type: "enum", options: ["attack", "reroute", "hunt", "passage"], default: "attack",
        doc: "passage = cruce simple, reroute = desvío, attack = una unidad se pierde, hunt = los contactos se marcan y desaparecen." },
      ships: { type: "number", default: 5, min: 1, max: 9, doc: "Unidades del convoy." },
      subs: { type: "number", default: 3, min: 0, max: 6, doc: "Contactos u obstáculos que aparecen cerca de la ruta. Usa 0 para omitirlos." },
      label: { type: "string", default: "", doc: "Título o lugar." },
      tag: { type: "string", default: "", doc: "Rótulo final que aparece durante el último tercio del beat." },
      morph: { type: "number", default: 1.0, doc: "Segundos de entrada del mapa." },
      from: { type: "string", default: "", doc: "Nombre del punto de partida." },
      to: { type: "string", default: "", doc: "Nombre del destino." },
      convoyName: { type: "string", default: "", doc: "Nombre de las unidades del convoy en la leyenda." },
      contactName: { type: "string", default: "", doc: "Nombre de los contactos en la leyenda." },
      shipIcon: { type: "icon", default: "ship", doc: "Icono de las unidades. Admite nombres de Binary, text: y svg:." },
      contactIcon: { type: "icon", default: "submarine", doc: "Icono de los contactos. Admite nombres de Binary, text: y svg:." },
    },
    create(ctx, p) {
      const { content: c, u, portrait, cx } = ctx.stage, G = ctx.g.top;
      const palette = ctx.C.palette;
      const count = Math.round(p.ships), contactCount = Math.round(p.subs);
      const columns = count < 5 ? 1 : 2;
      const rows = Math.ceil(count / columns);
      const spacing = portrait ? (columns === 2 ? 0.134 : 0.099) : 0.076;
      const map = (f, side = 0) => portrait
        ? [cx + side * c.w * 0.46, c.y + c.h * (0.81 - 0.58 * f)]
        : [c.x + c.w * (0.056 + 0.888 * f), c.y + c.h * (0.51 - side * 0.28)];
      const reroute = p.mode === "reroute";
      const bend = f => reroute ? 0.60 * prog(f, 0.32, 0.35, "inOut") : 0;
      const dial = (x, y, i) => ({
        x, y, g: K.hash(i) % 2, s: 2, c: 1, a: 1, glyphScale: 1.3,
      });
      const segments = portrait ? 29 : 49;
      const route = (start, side) => Array.from({ length: segments + 1 }, (_, i) => {
        const f = lerp(start, 1, i / segments);
        return dial(...map(f, side(f)), i);
      });
      const original = route(0, () => 0);
      const diversion = reroute ? route(0.32, bend) : [];
      const from = map(0), to = map(1, bend(1)), originalEnd = map(1);
      const subPositions = Array.from({ length: contactCount }, (_, i) => ({
        f: lerp(0.59, 0.85, i / Math.max(1, contactCount - 1)),
        side: reroute ? -(i % 2) * 0.27 : (i % 2 ? 1 : -1) * (0.58 + 0.08 * (i % 3)),
      }));
      const S = Math.min(c.w, c.h) * (portrait && columns === 2 ? 0.116 : 0.13);

      function icon(name, size) {
        const raw = B.sampleShape((g, w, h) => B.drawIcon(g, name, w, h),
          { x: -size / 2, y: -size / 2, w: size, h: size },
          { cell: u * 0.70, edge: true, jitter: 0.07, res: 118 });
        if (!raw.length) return raw;
        const mx = (Math.min(...raw.map(q => q.x)) + Math.max(...raw.map(q => q.x))) / 2;
        const my = (Math.min(...raw.map(q => q.y)) + Math.max(...raw.map(q => q.y))) / 2;
        return raw.map(q => ({ ...q, x: q.x - mx, y: q.y - my, c: 1, a: q.s === 1 ? 1 : 0.82,
          s: q.s === 1 ? 1 : 0, glyphScale: 1.21 }));
      }

      const group = icon(p.shipIcon, S);
      const contacts = icon(p.contactIcon, S * 0.79);
      function stamp(points, x, y, angle, alpha, scale = 1) {
        const co = Math.cos(angle), si = Math.sin(angle);
        const rotated = points.map(q => ({ ...q, x: (q.x * co - q.y * si) * scale, y: (q.x * si + q.y * co) * scale }));
        B.drawPts(G, rotated, x, y, { alpha }, ctx);
      }
      function label(value, x, y, a, size, maxWidth, align = "center") {
        if (!value) return;
        B.mono(G, value, x, y, { u, size, weight: 750, color: palette.ink, alpha: a, maxWidth, align });
      }
      function routeLine(points, opacity) {
        if (!points.length) return;
        G.save();
        G.globalAlpha = opacity;
        G.strokeStyle = palette.ink;
        G.lineWidth = Math.max(1, u * 0.16);
        G.beginPath();
        G.moveTo(points[0].x, points[0].y);
        for (const q of points.slice(1)) G.lineTo(q.x, q.y);
        G.stroke();
        G.restore();
      }

      return { render(lt, beat) {
        if (lt < 0 || lt >= beat.dur) return;
        const a = prog(lt, 0, Math.max(0.16, p.morph * 0.62));
        const clock = clamp(lt / Math.max(0.1, beat.dur));
        const discover = prog(clock, 0.19, 0.23) * (reroute ? 1 : 0);
        const active = diversion.slice(0, Math.ceil(diversion.length * discover));
        const head = lerp(0.11 + (rows - 1) * spacing, 0.93, prog(clock, 0.05, 0.88, "inOut"));
        const phase = prog(clock, 0.65, 0.14);
        label(p.label, cx, c.y + c.h * 0.055, a, portrait ? 2.8 : 3.35, c.w);
        routeLine(original, a * (0.20 - 0.11 * discover));
        B.drawPts(G, original, 0, 0, { alpha: a * (0.57 - discover * 0.28) }, ctx);
        routeLine(active, a * 0.7);
        B.drawPts(G, active, 0, 0, { alpha: a * 0.82 }, ctx);
        if (reroute) {
          B.ring(G, ...originalEnd, u * 2.0, { color: palette.ink, alpha: a * (1 - discover) * 0.74 });
        }
        B.ring(G, ...from, u * 2.0, { color: palette.ink, alpha: a * 0.74 });
        B.ring(G, ...to, u * 2.15, { color: palette.ink, width: Math.max(1, u * 0.24), alpha: a * (reroute ? discover : 1) });
        label(p.from, from[0], from[1] + u * 6.1, a, 2.15, c.w * 0.34);
        const end = reroute && discover < 0.56 ? originalEnd : to;
        label(p.to, end[0], end[1] - u * 5.8, a * (reroute ? 1 - 0.50 * Math.sin(Math.PI * discover) : 1), 2.15, c.w * 0.32);

        subPositions.forEach((position, i) => {
          const spotted = p.mode === "hunt" ? prog(clock, 0.29 + i * 0.042, 0.19) : 0;
          const toward = p.mode === "attack" ? prog(clock, 0.25, 0.24) : 0;
          const marked = Math.max(spotted, discover);
          const [x, y] = map(position.f, position.side * (1 - toward * 0.38));
          const alpha = a * prog(clock, 0.02 + i * 0.014, 0.11) * (1 - spotted * 0.84);
          B.ring(G, x, y, S * (0.54 + marked * 0.12), { color: palette.ink, width: Math.max(1, u * 0.18),
            dash: [u * 0.65, u * 0.6], alpha: a * (0.30 + marked * 0.39) * (1 - spotted * 0.63) });
          stamp(contacts, x, y, 0, alpha);
        });

        for (let i = count - 1; i >= 0; i--) {
          const row = Math.floor(i / columns), col = i % columns;
          const f = head - row * spacing;
          const side = bend(f) + (columns === 2 ? (col - 0.5) * 0.26 : (row % 2 ? -0.105 : 0.105));
          const [x, y] = map(f, side);
          const ahead = map(f + 0.015, side + bend(f + 0.015) - bend(f));
          const angle = Math.atan2(ahead[1] - y, ahead[0] - x);
          const lost = p.mode === "attack" && i === Math.min(1, count - 1) ? prog(clock, 0.45, 0.17) : 0;
          stamp(group, x, y, angle, a * (1 - lost), 1 - lost * 0.34);
          if (lost > 0 && lost < 1) B.ring(G, x, y, S * (0.38 + lost * 0.42), { color: palette.ink, alpha: a * (1 - lost) });
        }

        const namedContacts = contactCount && p.contactName;
        const keyY = c.y + c.h * 0.92;
        if (p.convoyName) label(count + "  " + p.convoyName, c.x, keyY, a, 2.19, c.w * (namedContacts ? 0.46 : 0.95), "left");
        if (namedContacts) label(contactCount + "  " + p.contactName, c.x + c.w, keyY, a * 0.86, 2.19, c.w * (p.convoyName ? 0.46 : 0.95), "right");
        if (p.tag) label(p.tag, cx, c.y + c.h + u * 2.4, a * phase, 2.45, c.w * 0.93);
      } };
    },
  });
})();

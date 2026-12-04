(function () {
  const { register, dot, line, matrix, arc, rate, rows, num, list, text, number } = Kit.binary.explain;
  const { clamp, lerp } = Kit;

  register("network", "Una señal en 0 y 1 parte de un nodo y viaja a sus conexiones. Sirve para explicar redes y centros de distribución.", ["red", "conexiones", "sistema"],
    { title: "RED DE RELEVO · ESQUEMA", hub: "CENTRAL", nodes: ["COSTA", "NORTE", "MONTAÑA", "PUERTO", "ISLA"] },
    { hub: text("Nombre del nodo central.", "CENTRAL"), nodes: list("De dos a cinco destinos. Cada elemento es un nombre.") },
    (d, p) => {
      const keys = rows(p.nodes, 5), cx = d.x(0.5), cy = d.y(0.52);
      const radius = d.u * (d.portrait ? 6.5 : 7.3);
      const positions = arc(cx, cy, d.c.w * (d.portrait ? 0.31 : 0.36), d.c.h * 0.31, keys.length);
      const links = positions.map(q => {
        const len = Math.hypot(q.x - cx, q.y - cy);
        const ux = (q.x - cx) / len, uy = (q.y - cy) / len;
        return line(cx + ux * radius, cy + uy * radius, q.x - ux * radius * 0.65, q.y - uy * radius * 0.65, d.u * 1.8);
      });
      const hub = arc(cx, cy, radius, radius, 28);
      return t => {
        d.digits(hub, 0.9);
        d.label(p.hub, cx, cy, { size: 3.1, max: radius * 1.6 });
        positions.forEach((node, i) => {
          const points = links[i], fill = rate(t, 0.1 + i * 0.04, 0.46 + i * 0.055);
          const wave = Math.floor(fill * (points.length + 4));
          d.digits(points, 0.18);
          d.digits(points.slice(Math.max(0, wave - 7), wave), 1);
          d.ring(node.x, node.y, radius * 0.6, 0.3 + fill * 0.65);
          d.digits([dot(node.x, node.y, i, 1, 1.9)], 0.24 + fill * 0.76);
          d.tag(keys[i], node.x, node.y + radius * 1.04, { max: d.c.w * 0.26, alpha: 0.57 + fill * 0.43 });
        });
      };
    });

  register("bottleneck", "Muestra cómo se forma una cola cuando llegan más unidades de las que un paso puede procesar.", ["flujo", "capacidad", "cuello de botella"],
    { title: "CONTROL DE EQUIPAJE · ESQUEMA", input: "LLEGADAS", gate: "ESCÁNER", output: "SALIDAS", lanes: 4 },
    { input: text("Qué entra al sistema.", "ENTRADA"), gate: text("Nombre del paso que limita la capacidad.", "CONTROL"),
      output: text("Qué sale del sistema.", "SALIDA"), lanes: number("Filas de la cola.", 4, 2, 5) },
    (d, p) => {
      const b = d.box(0.04, 0.35, 0.96, 0.66), cy = d.y(0.5), gx = d.x(0.60);
      const lanes = Math.round(Math.max(2, Math.min(5, num(p.lanes, 4))));
      const queue = matrix({ x: b.x, y: cy - d.u * 7, w: b.w * 0.54, h: d.u * 14 }, 8, lanes * 8);
      const out = line(gx + d.u * 3.6, cy, b.x + b.w, cy, d.u * 2.4);
      return t => {
        d.label(p.input, d.x(0.25), d.y(0.28), { max: d.c.w * 0.36 });
        d.label(p.output, d.x(0.81), d.y(0.28), { max: d.c.w * 0.29 });
        d.rect(b);
        d.rule(gx, b.y, gx, cy - d.u * 2.2, 0.96, 0.35);
        d.rule(gx, cy + d.u * 2.2, gx, b.y + b.h, 0.96, 0.35);
        const fill = rate(t, 0.12, 0.64);
        const n = Math.ceil(queue.length * fill);
        const drift = d.u * 2.6 * (1 - fill);
        d.digits(queue.filter((_, i) => i % 8 >= 8 - Math.ceil(n / lanes)), 0.98, -drift, 0);
        d.digits(out, 0.27);
        const flow = Math.max(0, (t - 0.28) / 0.72);
        const released = Array.from({ length: Math.ceil(flow * 4) }, (_, i) => {
          const position = clamp((flow - i * 0.24) * 1.35);
          return dot(lerp(gx + d.u * 2.2, b.x + b.w, position), cy, i, 1, 1.85);
        });
        d.digits(released);
        d.tag(p.gate, gx, d.y(0.72), { max: d.c.w * 0.35 });
        d.label("ENTRA MÁS DE LO QUE SALE", d.x(0.5), d.y(0.87), { size: 2.7, alpha: fill });
      };
    });

  register("stack", "Construye la jerarquía de un sistema desde la base y numera cada nivel.", ["capas", "arquitectura", "dependencias"],
    { title: "CÓMO SE ENTREGA UN MENSAJE", layers: ["INFRAESTRUCTURA", "TRANSPORTE", "SERVICIO", "MENSAJE"] },
    { layers: list("De dos a cinco niveles. Ordénalos desde la base hasta arriba.") },
    (d, p) => {
      const labels = rows(p.layers, 5);
      const h = 0.69 / Math.max(1, labels.length);
      const layers = labels.map((label, i) => {
        const inset = 0.045 + (d.portrait ? 0.018 : 0.045) * i;
        const y = 0.92 - h * (i + 1);
        const b = d.box(inset, y, 1 - inset, y + h * 0.81);
        const pts = line(b.x + b.w * 0.05, b.y + b.h * 0.77, b.x + b.w * 0.95, b.y + b.h * 0.77, d.u * 2.55, i * 91);
        return { b, pts, label };
      });
      return t => layers.forEach(({ b, pts, label }, i) => {
        const start = 0.11 + i * 0.58 / Math.max(1, labels.length);
        const enter = rate(t, start, start + 0.18), shift = (1 - enter) * d.u * 4.4;
        if (!enter) return;
        d.rect({ ...b, y: b.y + shift }, 0.65 * enter, "#101010");
        d.digits(pts, enter, 0, shift);
        d.label("0" + (i + 1), b.x + b.w * 0.07, b.y + shift + b.h * 0.39, { align: "left", alpha: enter * 0.72 });
        d.label(label, b.x + b.w * 0.53, b.y + shift + b.h * 0.38, { size: 3.1, alpha: enter, weight: 800, max: b.w * 0.65 });
      });
    });

  register("gears", "Dos ruedas dentadas de 0 y 1 giran en sentidos opuestos. Muestra cómo una relación de dientes cambia la velocidad.", ["engranajes", "transmisión", "mecanismo"],
    { title: "TRANSMISIÓN POR ENGRANAJES", driver: "MOTOR", driven: "SALIDA", teeth: 16 },
    { driver: text("Nombre del engranaje de entrada.", "MOTOR"), driven: text("Nombre del engranaje de salida.", "SALIDA"),
      teeth: number("Dientes del engranaje mayor. El menor tiene la mitad.", 16, 8, 24) },
    (d, p) => {
      const teeth = Math.round(Math.max(8, Math.min(24, num(p.teeth, 16))) / 2) * 2;
      const r = Math.min(d.c.w * (d.portrait ? 0.25 : 0.22), d.c.h * 0.30);
      const ax = d.x(d.portrait ? 0.43 : 0.36), ay = d.y(d.portrait ? 0.4 : 0.49);
      const bx = d.portrait ? ax + r * 0.61 : ax + r * 1.46;
      const by = d.portrait ? ay + r * 1.33 : ay;
      const mesh = Math.atan2(by - ay, bx - ax);
      function wheel(radius, n) {
        const outline = [0, 0.22, 0.29, 0.71, 0.78].map((offset, index) => ({
          offset, r: radius * (index === 2 || index === 3 ? 1.04 : 0.89),
        }));
        const points = [];
        for (let tooth = 0; tooth < n; tooth++) {
          outline.forEach(({ offset, r }, index) => {
            const next = outline[index + 1] ?? { offset: 1, r: outline[0].r };
            const a = (tooth + offset) * Math.PI * 2 / n;
            const b = (tooth + next.offset) * Math.PI * 2 / n;
            const start = [Math.cos(a) * r, Math.sin(a) * r];
            const end = [Math.cos(b) * next.r, Math.sin(b) * next.r];
            points.push(...line(...start, ...end, d.u * 1.6, tooth * 23 + index).slice(0, -1));
          });
        }
        for (let i = 0; i < 3; i++) {
          const a = Math.PI * (i * 2 / 3);
          points.push(...line(Math.cos(a) * radius * 0.47, Math.sin(a) * radius * 0.47,
            Math.cos(a) * radius * 0.83, Math.sin(a) * radius * 0.83, d.u * 2.15, i * 18).map(q => ({ ...q, a: 0.58 })));
        }
        return points;
      }
      const large = wheel(r, teeth), small = wheel(r / 2, teeth / 2);
      function rotate(points, cx, cy, angle) {
        const cos = Math.cos(angle), sin = Math.sin(angle);
        return points.map(q => ({ ...q, x: cx + q.x * cos - q.y * sin, y: cy + q.x * sin + q.y * cos }));
      }
      return t => {
        const q = rate(t, 0.12, 0.98), angle = q * Math.PI * 1.65;
        d.ring(ax, ay, r * 0.55, 0.3);
        d.ring(bx, by, r * 0.275, 0.3);
        d.digits(rotate(large, ax, ay, mesh + angle));
        d.digits(rotate(small, bx, by, mesh + Math.PI - 2 * angle + Math.PI / (teeth / 2)));
        d.label(teeth, ax, ay, { size: 5, weight: 850 });
        d.label(teeth / 2, bx, by, { size: 3.7, weight: 850 });
        d.tag(p.driver, ax, d.portrait ? ay - r * 1.1 : d.y(0.82), { max: d.c.w * 0.35 });
        d.tag(p.driven, bx, d.portrait ? by + r * 0.68 : d.y(0.82), { max: d.c.w * 0.35 });
        d.label("1 VUELTA → 2 VUELTAS", d.x(0.5), d.y(0.96), { size: 2.6, alpha: q });
      };
    });

  register("cascade", "Propaga una alerta desde su origen a las dependencias. Cada eslabón cambia de estado cuando recibe el pulso.", ["causalidad", "dependencias", "alerta"],
    { title: "¿CÓMO SE PROPAGA UNA AVERÍA?", nodes: ["ENERGÍA", "SERVIDOR", "RED", "USUARIOS"], event: "SE INTERRUMPE EL SERVICIO" },
    { nodes: list("De dos a cinco elementos, ordenados por dependencia."), event: text("Consecuencia final de la cadena.") },
    (d, p) => {
      const names = rows(p.nodes, 5);
      const step = 1 / Math.max(2, names.length);
      const nodes = names.map((name, i) => {
        const k = 0.09 + (i + 0.5) * step * 0.82;
        const x = d.x(d.portrait ? 0.22 : k), y = d.y(d.portrait ? 0.15 + k * 0.75 : 0.48);
        const r = Math.min(d.u * 7.4, d.c.w * step * 0.3);
        return { name, x, y, r, pts: arc(x, y, r, r, 24, 0, Math.PI * 2) };
      });
      const lines = nodes.slice(1).map((b, i) => {
        const a = nodes[i];
        return d.portrait ? line(a.x, a.y + a.r, b.x, b.y - b.r, d.u * 1.8) : line(a.x + a.r, a.y, b.x - b.r, b.y, d.u * 1.8);
      });
      return t => {
        for (let i = 0; i < lines.length; i++) {
          const beam = rate(t, 0.10 + i * step * 0.64, 0.20 + (i + 1) * step * 0.68);
          d.digits(lines[i], 0.21);
          d.digits(lines[i].slice(0, Math.floor(beam * lines[i].length)), 0.85);
        }
        nodes.forEach(({ name, x, y, r, pts }, i) => {
          const wake = rate(t, 0.13 + i * step * 0.68, 0.23 + i * step * 0.68);
          d.digits(pts, 0.28 + wake * 0.72);
          if (wake) d.ring(x, y, r + d.u * (1 - wake) * 3.5, 0.3 * wake);
          d.label(wake >= 0.75 ? "!" : "·", x, y, { size: 4, alpha: 0.5 + wake * 0.5 });
          d.label(name, d.portrait ? x + r + d.u * 3 : x, d.portrait ? y : y + r + d.u * 4.5,
            { align: d.portrait ? "left" : "center", max: d.c.w * (d.portrait ? 0.56 : step * 0.87), alpha: 0.5 + wake * 0.5 });
        });
        d.label(p.event, d.x(0.5), d.y(0.93), { size: 3.1, alpha: rate(t, 0.69, 0.86), weight: 850 });
      };
    });
})();

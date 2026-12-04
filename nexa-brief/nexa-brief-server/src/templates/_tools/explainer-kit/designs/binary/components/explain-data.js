(function () {
  const { register, dot, line, matrix, rate, rows, num, list, text, number } = Kit.binary.explain;
  const { clamp, lerp } = Kit;

  register("share", "Ilumina la parte de un total en una matriz de 100 dígitos. Sirve para explicar porcentajes o cobertura.", ["proporción", "datos", "glifos"],
    { title: "BIBLIOTECA DIGITAL", value: 64, label: "DEL ARCHIVO DIGITALIZADO", note: "EJEMPLO ILUSTRATIVO" },
    { value: number("Porcentaje de 0 a 100.", 64, 0, 100), label: text("Qué mide la proporción."), note: text("Contexto o fuente breve.") },
    (d, p) => {
      const portrait = d.portrait;
      const b = portrait ? d.box(0.09, 0.16, 0.91, 0.74) : d.box(0.05, 0.16, 0.62, 0.91);
      const points = matrix(b, portrait ? 10 : 20, 100);
      const total = Math.round(clamp(num(p.value, 64) / 100) * 100);
      return t => {
        const n = Math.round(rate(t, 0.09, 0.64) * total);
        const center = d.x(portrait ? 0.5 : 0.79);
        d.rect(b);
        d.digits(points, 0.24);
        d.digits(points.slice(0, n));
        d.label(n + "%", center, d.y(portrait ? 0.82 : 0.45), { size: 12, mono: false, weight: 900, max: d.c.w * (portrait ? 0.9 : 0.31) });
        d.label(p.label, center, d.y(portrait ? 0.91 : 0.58), { max: d.c.w * (portrait ? 0.9 : 0.32) });
        d.label(p.note, center, d.y(portrait ? 0.975 : 0.69), { size: 1.9, alpha: 0.62, max: d.c.w * (portrait ? 0.9 : 0.32) });
      };
    });

  register("rank", "Reordena hasta cuatro filas según su valor. Explica un cambio de posición y muestra la cifra de cada entrada.", ["ranking", "comparación", "datos"],
    { title: "PRÉSTAMOS POR SECCIÓN · EJEMPLO", items: [{ label: "ARTE", value: 29 }, { label: "HISTORIA", value: 76 }, { label: "CIENCIA", value: 51 }, { label: "LITERATURA", value: 93 }], unit: "" },
    { items: list("Hasta cuatro objetos {label, value}, con valores positivos y la misma unidad."), unit: text("Unidad para los valores, si se necesita.") },
    (d, p) => {
      const items = rows(p.items, 4).map((item, i) => ({ label: item.label, value: Math.max(0, num(item.value)), i }));
      const sorted = [...items].sort((a, b) => b.value - a.value);
      const max = Math.max(1, ...items.map(i => i.value));
      const spacing = 0.74 / Math.max(1, items.length);
      const lane = i => d.y(0.22 + spacing * i + spacing * 0.25);
      const bars = items.map(item => line(0, 0, d.c.w * 0.88 * item.value / max, 0, d.u * 2.6, item.i * 50));
      return t => {
        const grow = rate(t, 0.08, 0.36), order = rate(t, 0.39, 0.69);
        items.forEach((item, i) => {
          const rowY = lerp(lane(i), lane(sorted.indexOf(item)), order);
          d.rect({ x: d.x(0.025), y: rowY - d.u * 4, w: d.c.w * 0.95, h: d.u * 8.9 }, 0.26, "#0c0c0c");
          d.label(item.label, d.x(0.06), rowY - d.u * 1.65, { align: "left", max: d.c.w * 0.6 });
          d.label(item.value + (p.unit ? " " + p.unit : ""), d.x(0.94), rowY - d.u * 1.65, { align: "right", max: d.c.w * 0.27 });
          if (item.value > 0) d.digits(bars[i].slice(0, Math.ceil(bars[i].length * grow)), 0.95, d.x(0.065), rowY + d.u * 2.25);
        });
      };
    });

  register("range", "Abre un intervalo alrededor de una estimación. Mantiene visibles mínimo, estimación y máximo con una escala común.", ["intervalo", "incertidumbre", "datos"],
    { title: "ESTIMACIÓN DE ASISTENCIA · EJEMPLO", low: 70, estimate: 92, high: 120, scaleMax: 150, unit: "PERSONAS" },
    { low: number("Límite inferior.", 70, 0), estimate: number("Estimación central.", 92, 0), high: number("Límite superior.", 120, 0),
      scaleMax: number("Máximo de la escala. El mínimo es cero.", 150, 1), unit: text("Unidad de los tres valores.") },
    (d, p) => {
      const low = Math.max(0, Math.min(num(p.low), num(p.high)));
      const high = Math.max(low, num(p.low), num(p.high));
      const est = Math.max(low, Math.min(high, num(p.estimate)));
      const max = Math.max(1, num(p.scaleMax), high);
      const position = value => d.x(0.07 + 0.86 * value / max);
      const cy = d.y(0.53);
      const axis = line(position(0), cy, position(max), cy, d.u * 2.45);
      const values = [[low, "MÍNIMO"], [est, "ESTIMACIÓN"], [high, "MÁXIMO"]];
      return t => {
        const spread = rate(t, 0.18, 0.66);
        const left = position(lerp(est, low, spread)), right = position(lerp(est, high, spread));
        d.digits(axis, 0.30);
        d.rect({ x: left, y: cy - d.u * 4.7, w: right - left, h: d.u * 9.4 }, 0.52, "#1a1a1a");
        d.digits(axis.filter(q => q.x >= left && q.x <= right));
        d.ring(position(est), cy, d.u * 3.3, 0.95);
        for (const x of [left, right]) d.rule(x, cy - d.u * 5.6, x, cy + d.u * 5.6, 0.88);
        d.label(0, position(0), cy + d.u * 8, { alpha: 0.6 });
        d.label(max, position(max), cy + d.u * 8, { alpha: 0.6 });
        values.forEach(([v, label], i) => {
          const x = d.x(0.18 + i * 0.32);
          d.label(v, x, d.y(0.25), { size: 6.8, weight: 850, max: d.c.w * 0.27 });
          d.label(label, x, d.y(0.33), { size: 2.25, alpha: 0.76, max: d.c.w * 0.27 });
        });
        d.label(p.unit, d.x(0.5), d.y(0.88), { size: 2.6, alpha: 0.75 });
      };
    });

  register("scatter", "Coloca observaciones como 0 y 1 en ejes X/Y. Revela patrones y permite destacar un punto de interés.", ["dispersión", "ejes", "datos"],
    { title: "ENSAYOS DE RADIO · EJEMPLO", axisX: "DISTANCIA · KM", axisY: "INTENSIDAD · %", maxX: 10, maxY: 100,
      points: [[0.8, 96], [1.7, 82], [2.2, 78], [2.8, 72], [3.5, 72], [4.1, 62], [4.5, 68], [5, 50], [5.3, 54], [6, 31], [6.5, 40], [7, 28], [7.8, 35], [8.8, 24], [9.4, 19]], focus: 9 },
    { points: list("Hasta 48 pares [x,y] en unidades de los ejes."), axisX: text("Nombre y unidad del eje X."), axisY: text("Nombre y unidad del eje Y."),
      maxX: number("Máximo del eje X.", 10, 0.01), maxY: number("Máximo del eje Y.", 100, 0.01),
      focus: number("Índice del punto destacado. Empieza en 0. Usa −1 para omitir.", -1, -1, 47) },
    (d, p) => {
      const maxX = Math.max(0.01, num(p.maxX, 10)), maxY = Math.max(0.01, num(p.maxY, 100));
      const b = d.box(0.14, 0.22, 0.94, 0.82);
      const pts = rows(p.points, 48).filter(Array.isArray).map(([x, y], i) => dot(
        b.x + b.w * clamp(num(x) / maxX), b.y + b.h * (1 - clamp(num(y) / maxY)), i, 1, 2.05,
      ));
      return t => {
        const count = Math.ceil(pts.length * rate(t, 0.08, 0.67));
        const selected = pts[p.focus];
        d.label(p.axisY, b.x, d.y(0.155), { size: 2.2, align: "left" });
        d.label(p.axisX, b.x + b.w, d.y(0.94), { size: 2.2, align: "right" });
        for (let i = 0; i <= 4; i++) {
          const x = b.x + b.w * i / 4, y = b.y + b.h * (1 - i / 4);
          d.rule(b.x, y, b.x + b.w, y, i === 0 ? 0.65 : 0.17);
          d.rule(x, b.y, x, b.y + b.h, i === 0 ? 0.65 : 0.17);
          d.label(Math.round(maxY * i / 4 * 100) / 100, b.x - d.u * 1.8, y, { align: "right", max: d.c.w * 0.10, size: 1.95, alpha: 0.72 });
          d.label(Math.round(maxX * i / 4 * 100) / 100, x, b.y + d.u * 3.1, { size: 1.95, alpha: 0.72 });
        }
        d.digits(pts.slice(0, count));
        if (selected && count > p.focus) {
          d.ring(selected.x, selected.y, d.u * 2.5, 0.94);
          d.rule(selected.x, selected.y + d.u * 2.5, selected.x, b.y + b.h, 0.34);
        }
      };
    });

  register("magnitude", "Expande una unidad a 10 y 100 dígitos en tres paneles. Ilustra un aumento por factores de diez.", ["escala", "matemática", "datos"],
    { title: "CUÁNTO CRECE UN ARCHIVO", unit: "CAJAS" },
    { unit: text("Unidad contada, en plural.", "UNIDADES") },
    (d, p) => {
      const vertical = d.portrait;
      const groups = [1, 10, 100].map((n, i) => {
        const b = vertical ? d.box(0.035, 0.146 + i * 0.268, 0.965, 0.388 + i * 0.268)
          : d.box(0.015 + i * 0.329, 0.19, 0.317 + i * 0.329, 0.87);
        const inset = vertical
          ? { x: b.x + b.w * 0.43, y: b.y + b.h * 0.11, w: b.w * 0.53, h: b.h * 0.78 }
          : { x: b.x + b.w * 0.07, y: b.y + b.h * 0.08, w: b.w * 0.86, h: b.h * 0.54 };
        return { b, n, pts: matrix(inset, n === 1 ? 1 : n === 10 ? 5 : vertical ? 20 : 10, n) };
      });
      return t => groups.forEach(({ b, n, pts }, i) => {
        const q = rate(t, 0.1 + i * 0.17, 0.35 + i * 0.19);
        const x = b.x + b.w * (vertical ? 0.22 : 0.5);
        const y = b.y + b.h * (vertical ? 0.39 : 0.71);
        d.rect(b, 0.18 + q * 0.6, "#090909");
        d.digits(pts.slice(0, Math.ceil(pts.length * q)));
        d.label(n, x, y, { size: 7, mono: false, weight: 900, alpha: 0.42 + 0.58 * q });
        d.label(p.unit, x, b.y + b.h * (vertical ? 0.71 : 0.88), { size: 2.2, max: b.w * (vertical ? 0.34 : 0.90), alpha: 0.72 });
        if (i > 0) d.tag("×10", vertical ? d.x(0.5) : b.x - d.c.w * 0.012, vertical ? b.y - d.u * 1.1 : d.y(0.54), { alpha: q });
      });
    });
})();

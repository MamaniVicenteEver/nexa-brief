(function () {
  const B = Kit.binary;
  const { register, dot, line, matrix, rate, rows, num, list, text, number, image } = B.explain;
  const { clamp, lerp } = Kit;

  register("archiveStack", "Pasa por tres fichas de archivo en glifos. Presenta fuentes distintas o tres perspectivas de un mismo hecho.", ["archivo", "fuentes", "fotografía"],
    { title: "ARCHIVO · EL MURO DE BERLÍN", first: "assets/media/mauerbau.jpg", second: "assets/media/nota.jpg",
      third: "assets/media/brandenburgo.jpg", labels: ["LA CONSTRUCCIÓN", "EL ANUNCIO", "LA PUERTA DE BRANDEBURGO"] },
    { first: image("Foto de la primera ficha."), second: image("Foto de la segunda ficha."), third: image("Foto de la tercera ficha."),
      labels: list("Tres rótulos breves, en el mismo orden que las fotos.") },
    (d, p) => {
      const b = d.box(d.portrait ? 0.06 : 0.19, 0.19, d.portrait ? 0.88 : 0.76, 0.83);
      const photos = [p.first, p.second, p.third].map(src => d.photo(src, {
        x: b.x + b.w * 0.04, y: b.y + b.h * 0.07, w: b.w * 0.92, h: b.h * 0.72,
      }));
      const labels = rows(p.labels, 3);
      function card(i, offset, alpha = 1) {
        d.rect({ ...b, x: b.x + offset, y: b.y + offset * 0.35 }, 0.58 * alpha, "#0b0b0b");
        d.digits(photos[i], alpha, offset, offset * 0.35);
        d.label(labels[i], b.x + offset + b.w * 0.5, b.y + offset * 0.35 + b.h * 0.89,
          { size: 2.4, weight: 800, alpha, max: b.w * 0.89 });
      }
      return t => {
        for (let i = 2; i >= 0; i--) {
          const delay = i * 0.28;
          const q = i === 0 ? 1 : rate(t, delay - 0.07, delay);
          const exit = i === 2 ? 0 : rate(t, delay + 0.24, delay + 0.31);
          if (exit >= 1) continue;
          const shift = (1 - q) * d.u * (i + 1) * 1.65 - exit * d.u * 9;
          card(i, shift, (0.44 + q * 0.56) * (1 - exit));
        }
        const i = t < 0.28 ? 0 : t < 0.56 ? 1 : 2;
        d.tag("0" + (i + 1) + " / 03", d.x(0.5), d.y(0.92));
      };
    });

  register("annotation", "Vincula hasta tres detalles de una fotografía o documento en glifos con sus respectivas notas.", ["archivo", "anotación", "evidencia"],
    { title: "ANATOMÍA DE UNA PUERTA", src: "assets/media/brandenburgo.jpg",
      notes: [{ x: 0.54, y: 0.16, label: "CUADRIGA" }, { x: 0.66, y: 0.54, label: "COLUMNAS" }, { x: 0.33, y: 0.74, label: "PASO CENTRAL" }] },
    { src: image("Fotografía u objeto con detalles distinguibles."),
      notes: list("Hasta tres objetos {x, y, label}. Las coordenadas de 0 a 1 se miden sobre la foto.") },
    (d, p) => {
      const mobile = d.portrait, frame = mobile ? d.box(0.035, 0.15, 0.965, 0.67) : d.box(0.035, 0.13, 0.67, 0.93);
      const asset = d.ctx.img(p.src);
      const bounds = asset ? B.imageBounds(asset, frame) : frame;
      const pts = d.photo(p.src, frame);
      const notes = rows(p.notes, 3).map((note, i) => ({
        label: note.label, x: bounds.x + bounds.w * clamp(num(note.x, 0.5)),
        y: bounds.y + bounds.h * clamp(num(note.y, 0.5)), i,
      }));
      return t => {
        d.rect(frame, 0.26, "#080808");
        d.digits(pts, rate(t, 0.018, 0.27) * 0.94);
        notes.forEach(({ x, y, label, i }) => {
          const q = rate(t, 0.18 + i * 0.15, 0.31 + i * 0.15);
          if (!q) return;
          const lx = d.x(mobile ? 0.12 : 0.757), ly = d.y(mobile ? 0.735 + i * 0.086 : 0.37 + i * 0.16);
          d.ring(x, y, d.u * (3.5 - q), q);
          d.tag(i + 1, x, y, { size: 2.0, alpha: q, max: d.u * 3.4 });
          if (!mobile) {
            d.rule(x + d.u * 2.8, y, d.x(0.69), ly, q * 0.58);
            d.rule(d.x(0.69), ly, lx - d.u * 1.5, ly, q * 0.78);
          }
          d.label(i + 1, lx, ly, { size: 2.85, alpha: q, weight: 800 });
          d.label(label, lx + d.u * 4.2, ly, { align: "left", max: d.c.w * (mobile ? 0.74 : 0.20), alpha: q });
        });
      };
    });

  register("locations", "Sitúa varios lugares en una cuadrícula de orientación. Los marca uno a uno y conserva una leyenda numerada.", ["lugares", "coordenadas", "esquema"],
    { title: "PUNTOS DE OBSERVACIÓN · ESQUEMA",
      places: [{ label: "OBSERVATORIO", x: 0.22, y: 0.23 }, { label: "ESTACIÓN", x: 0.72, y: 0.34 },
        { label: "PUENTE", x: 0.37, y: 0.66 }, { label: "PUERTO", x: 0.78, y: 0.78 }] },
    { places: list("Hasta cuatro objetos {label, x, y}. Usa coordenadas de 0 a 1, donde arriba es norte.") },
    (d, p) => {
      const mobile = d.portrait, b = mobile ? d.box(0.06, 0.18, 0.94, 0.68) : d.box(0.045, 0.17, 0.66, 0.91);
      const places = rows(p.places, 4).map((item, i) => ({
        x: b.x + b.w * (0.1 + 0.8 * clamp(num(item.x, 0.5))),
        y: b.y + b.h * (0.1 + 0.8 * clamp(num(item.y, 0.5))), label: item.label, i,
      }));
      const field = matrix(b, mobile ? 12 : 22, mobile ? 144 : 220);
      return t => {
        d.rect(b);
        d.digits(field, 0.20);
        for (const n of [0.25, 0.5, 0.75]) {
          d.rule(b.x, b.y + b.h * n, b.x + b.w, b.y + b.h * n, 0.17);
          d.rule(b.x + b.w * n, b.y, b.x + b.w * n, b.y + b.h, 0.17);
        }
        d.tag("N ↑", b.x + b.w - d.u * 3.9, b.y + d.u * 2.7, { size: 2.05 });
        places.forEach(({ x, y, label, i }) => {
          const q = rate(t, 0.1 + i * 0.14, 0.26 + i * 0.14);
          if (!q) return;
          const lx = d.x(mobile ? 0.07 + (i % 2) * 0.47 : 0.72);
          const ly = d.y(mobile ? 0.785 + Math.floor(i / 2) * 0.103 : 0.30 + i * 0.16);
          d.ring(x, y, d.u * (4.0 - q), q);
          d.tag(i + 1, x, y, { max: d.u * 2.6, alpha: q });
          d.label((i + 1) + "  " + label, lx, ly, { align: "left", max: d.c.w * (mobile ? 0.43 : 0.26), alpha: q });
        });
      };
    });

  register("fragments", "Ensamble de fragmentos de una imagen convertida a 0 y 1. Útil para reconstrucciones y evidencias que aparecen por partes.", ["archivo", "mosaico", "reconstrucción"],
    { title: "EL MURO EN CONSTRUCCIÓN", src: "assets/media/mauerbau.jpg", caption: "BERLÍN · 1961", tiles: 6 },
    { src: image("Foto que se reconstruye con sus propios fragmentos."), caption: text("Identificación bajo la imagen."),
      tiles: number("Fragmentos de la imagen, entre cuatro y nueve.", 6, 4, 9) },
    (d, p) => {
      const box = d.box(0.05, 0.14, 0.95, 0.81), img = d.ctx.img(p.src);
      const b = img ? B.imageBounds(img, box) : box;
      const points = d.photo(p.src, box);
      const total = Math.round(Math.max(4, Math.min(9, num(p.tiles, 6))));
      const columns = Math.ceil(total / 3), n = Math.ceil(total / columns);
      const tiles = Array.from({ length: total }, (_, i) => {
        const col = i % columns, row = Math.floor(i / columns);
        const rowCols = Math.min(columns, total - row * columns);
        const w = b.w / rowCols, h = b.h / n;
        const x = b.x + col * w, y = b.y + row * h;
        return { x, y, w, h, pts: points.filter(q => q.x >= x && q.x < x + w && q.y >= y && q.y < y + h) };
      });
      const order = [...tiles.keys()].sort((a, b) => Kit.hash(a + 79) - Kit.hash(b + 79));
      return t => {
        tiles.forEach(({ x, y, w, h, pts }, i) => {
          const start = 0.05 + order[i] * 0.52 / total;
          const q = rate(t, start, start + 0.25);
          if (!q) return;
          const dx = (i % 2 ? 1 : -1) * (1 - q) * d.u * 4.4;
          const dy = (i % 3 - 1) * (1 - q) * d.u * 4.8;
          d.rect({ x: x + dx, y: y + dy, w, h }, 0.14 + q * 0.3, "#0a0a0a");
          d.digits(pts, q, dx, dy);
        });
        d.tag(p.caption, d.x(0.5), d.y(0.91), { alpha: rate(t, 0.53, 0.74), max: d.c.w * 0.88 });
      };
    });

  register("panorama", "Desplaza una ventana sobre una foto en glifos. Una tira inferior indica qué zona del archivo se está viendo.", ["archivo", "panorámica", "detalle"],
    { title: "PANORÁMICA · BERLÍN", src: "assets/media/brandenburgo.jpg", caption: "PUERTA DE BRANDEBURGO", from: 0, to: 1 },
    { src: image("Foto, preferentemente con elementos en ambos lados."), caption: text("Identificación del plano."),
      from: number("Posición inicial horizontal entre 0 y 1.", 0, 0, 1), to: number("Posición final horizontal entre 0 y 1.", 1, 0, 1) },
    (d, p) => {
      const b = d.box(0.05, 0.17, 0.95, 0.76), source = d.ctx.img(p.src);
      const sourceW = b.w * 1.51, sourceH = source ? sourceW * source.height / source.width : b.h;
      const sourceBox = { x: b.x, y: b.y + (b.h - sourceH) / 2, w: sourceW, h: sourceH };
      const points = d.photo(p.src, sourceBox).filter(q => q.y >= b.y && q.y <= b.y + b.h);
      const rail = line(b.x, d.y(0.835), b.x + b.w, d.y(0.835), d.u * 2.4);
      return t => {
        const f = lerp(clamp(num(p.from)), clamp(num(p.to, 1)), rate(t, 0.11, 0.87));
        const dx = (sourceW - b.w) * f, a = b.x + dx;
        d.rect(b, 0.57, "#080808");
        d.G.save(); d.G.beginPath(); d.G.rect(b.x, b.y, b.w, b.h); d.G.clip();
        d.digits(points.filter(q => q.x >= a && q.x <= a + b.w), 1, -dx, 0);
        d.G.restore();
        const w = b.w * b.w / sourceW, x = b.x + f * (b.w - w);
        d.digits(rail, 0.23);
        d.digits(rail.filter(q => q.x >= x && q.x <= x + w));
        d.rect({ x, y: d.y(0.835) - d.u * 2.2, w, h: d.u * 4.4 }, 0.77);
        d.label(p.caption, d.x(0.5), d.y(0.942), { size: 2.5 });
      };
    });
})();

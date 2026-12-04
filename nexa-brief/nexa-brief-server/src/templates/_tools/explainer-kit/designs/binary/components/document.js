(function () {
  const K = Kit, B = Kit.binary;
  const { clamp, lerp, prog } = K;
  const frame = (ctx, img) => B.boxIn(ctx, ctx.stage.portrait ? 0.78 : 0.80, img ? img.width / img.height : 0.72);

  K.register({
    name: "binary.document", tags: ["archivo", "documento", "glifos", "detalle"], layer: "main",
    summary: "El documento se arma con dígitos, revela el archivo original y se acerca a la línea indicada.",
    example: { src: "assets/media/nota.jpg", title: "LA NOTA DE SCHABOWSKI", focus: { x: 0.49, y: 0.55, w: 0.54, h: 0.12 } },
    params: {
      src: { type: "image", required: true, doc: "Imagen acreditada de la página." },
      title: { type: "string", default: "", doc: "Identificación breve del documento." },
      focus: { type: "object", default: { x: 0.5, y: 0.5, w: 0.74, h: 0.12 }, doc: "Centro y dimensiones de la línea destacada, normalizados de 0 a 1." },
      morph: { type: "number", default: 1.1, min: 0.3, max: 2.5, doc: "Segundos de armado en 0 y 1." },
    },
    points(ctx, p) {
      const img = ctx.img(p.src);
      return B.pack(B.sampleImage(img, frame(ctx, img), {
        cell: B.cellOf(ctx, 1.14), contrast: 1.3, threshold: 0.05, vignette: false, keyBackground: false, treatment: "clear",
      }), ctx.family.binary.N);
    },
    create(ctx, p) {
      const img = ctx.img(p.src), G = ctx.g.top, f = p.focus ?? {};
      const fx = clamp(f.x ?? 0.5), fy = clamp(f.y ?? 0.5);
      const fw = clamp(f.w ?? 0.74, 0.08, 1), fh = clamp(f.h ?? 0.12, 0.05, 0.6);
      return { render(lt, beat) {
        const { cx, u } = ctx.stage, box = frame(ctx, img);
        const { x, y, w, h } = box;
        const a = B.fadeIO(lt, beat.dur), reveal = prog(lt, beat.dur * 0.34, beat.dur * 0.18);
        const detail = prog(lt, beat.dur * 0.52, beat.dur * 0.25, "inOut");
        if (img && reveal > 0) {
          const magnification = 1 + detail * Math.min(1.2, 1 / fw - 1);
          const sw = img.width / magnification, sh = img.height / magnification;
          const sx = clamp(img.width * lerp(0.5, fx, detail) - sw * 0.5, 0, img.width - sw);
          const sy = clamp(img.height * lerp(0.5, fy, detail) - sh * 0.5, 0, img.height - sh);
          G.save();
          G.globalAlpha = a * reveal;
          G.beginPath(); G.rect(x, y, w, h); G.clip();
          G.filter = "grayscale(1) contrast(1.08)";
          G.drawImage(img, sx, sy, sw, sh, x, y, w, h);
          G.filter = "none";
          const rx = x + (img.width * (fx - fw / 2) - sx) * w / sw;
          const ry = y + (img.height * (fy - fh / 2) - sy) * h / sh;
          const rw = img.width * fw * w / sw, rh = img.height * fh * h / sh;
          G.globalAlpha = a * detail * 0.46;
          G.fillStyle = "#000";
          G.beginPath(); G.rect(x, y, w, h); G.rect(rx, ry, rw, rh); G.fill("evenodd");
          G.globalAlpha = a * detail;
          G.strokeStyle = "#171717"; G.lineWidth = Math.max(2, u * 0.42);
          G.strokeRect(rx, ry, rw, rh);
          G.restore();
        }
        if (p.title) B.tag(G, p.title, cx, y + h + u * 3.2, { u, size: 1.4, alpha: a });
        if (!img) B.tag(G, "DOCUMENTO PENDIENTE", cx, y + h / 2, { u, size: 1.4, alpha: a });
      } };
    },
  });
})();

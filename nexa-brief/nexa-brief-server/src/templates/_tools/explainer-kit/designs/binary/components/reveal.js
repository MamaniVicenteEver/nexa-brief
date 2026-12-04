(function () {
  const K = Kit, B = Kit.binary;
  const { clamp, ease } = K;

  function area(ctx) {
    const { content } = ctx.stage;
    return {
      x: content.x + content.w * 0.055,
      y: content.y + content.h * 0.09,
      w: content.w * 0.89,
      h: content.h * 0.76,
    };
  }

  K.register({
    name: "binary.reveal", tags: ["archivo", "imagen", "glifos", "revelado"], layer: "main",
    summary: "Reconstruye una foto en 0 y 1. Puede mantener los glifos o revelar la misma imagen en blanco y negro.",
    example: { src: "assets/media/brandenburgo.jpg", caption: "PUERTA DE BRANDEBURGO", ending: "photo" },
    params: {
      src: { type: "image", required: true, doc: "Fotografía acreditada del personaje, lugar u objeto." },
      caption: { type: "string", default: "", doc: "Identificación breve bajo la imagen." },
      ending: { type: "enum", options: ["photo", "glyphs"], default: "photo", doc: "Termina con la foto en blanco y negro o conserva los dígitos." },
      cell: { type: "number", default: 0.86, min: 0.6, max: 1.3, doc: "Separación entre dígitos. Un valor menor conserva más detalle." },
      morph: { type: "number", default: 1.1, min: 0.3, max: 2.5, doc: "Segundos para formar la imagen." },
    },
    points(ctx, p) {
      return B.pack(B.sampleImage(ctx.img(p.src), area(ctx), {
        cell: B.cellOf(ctx, p.cell), contrast: 1.16, brightness: 1.06, threshold: 0.10,
        gamma: 1, keyBackground: false, vignette: false, treatment: "clear",
      }), ctx.family.binary.N);
    },
    create(ctx, p) {
      const img = ctx.img(p.src), box = area(ctx), G = ctx.g.top;
      return {
        render(lt, beat) {
          const { cx, u } = ctx.stage;
          const alpha = clamp(lt / 0.35);
          if (!img) {
            B.tag(G, "IMAGEN PENDIENTE", cx, box.y + box.h / 2, { u, size: 1.4, alpha });
            return;
          }
          const bounds = B.imageBounds(img, box);
          const start = Math.min(beat.dur * 0.7, Math.max(p.morph + 0.25, beat.dur * 0.54));
          const reveal = ease.inOut(clamp((lt - start) / Math.max(0.1, beat.dur * 0.24)));
          if (p.ending === "photo" && reveal > 0) {
            G.save();
            G.globalAlpha = reveal;
            G.fillStyle = "#000000";
            G.fillRect(bounds.x, bounds.y, bounds.w, bounds.h);
            G.filter = "grayscale(1) contrast(1.10)";
            G.drawImage(img, bounds.x, bounds.y, bounds.w, bounds.h);
            G.restore();
          }
          if (p.caption) {
            B.tag(G, p.caption, cx, box.y + box.h + u * 2.5, { u, size: 1.45, alpha });
          }
        },
      };
    },
  });
})();

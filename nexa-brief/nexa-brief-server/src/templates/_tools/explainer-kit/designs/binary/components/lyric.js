(function () {
  const K = Kit, B = Kit.binary;
  const { prog } = K;
  const FONT = "900 100px Inter";

  function timedWords(ctx, p) {
    const { t0, t1 } = ctx.beat;
    const timed = ctx.words.filter(w => w.start >= t0 - 0.05 && w.start < t1 - 0.05);
    if (!p.text) return timed.slice(0, 12);
    const words = p.text.trim().split(/\s+/).filter(Boolean).slice(0, 12);
    const matches = timed.length === words.length && timed.every((w, i) => K.norm(w.text) === K.norm(words[i]));
    return matches ? timed : words.map((text, index) => ({
      text, start: t0 + 0.15 + index * Math.min(0.62, ctx.beat.dur * 0.75 / words.length),
    }));
  }

  function layout(ctx, words) {
    const { content, cx, cy, portrait } = ctx.stage;
    const measure = document.createElement("canvas").getContext("2d");
    measure.font = FONT;
    const space = measure.measureText(" ").width;
    const lines = [];
    let width = 0;
    for (const word of words) {
      const text = word.text.trim().toLocaleUpperCase("es"), w = measure.measureText(text).width;
      if (!lines.length || width + space + w > (portrait ? 720 : 1000)) {
        lines.push([]);
        width = 0;
      }
      lines.at(-1).push({ ...word, text, w });
      width += width > 0 ? w + space : w;
    }
    if (!lines.length) return [];
    const widths = lines.map(line => line.reduce((sum, word) => sum + word.w, space * (line.length - 1)));
    const scale = Math.min(content.w * 0.92 / Math.max(...widths), content.h * 0.52 / (lines.length * 107));
    const height = 106 * scale;
    const cell = Math.min(B.cellOf(ctx, 0.98), height * 0.075);
    return lines.flatMap((line, index) => {
      let x = cx - widths[index] * scale / 2;
      const y = cy + (index - (lines.length - 1) / 2) * height;
      return line.map(word => {
        const w = word.w * scale;
        const points = B.clearText(B.sampleText(word.text, {
          x, y: y - height / 2, w, h: height,
        }, { cell, font: FONT, jitter: 0.045, edge: true }), 2);
        x += w + space * scale;
        return { ...word, points };
      });
    });
  }

  K.register({
    name: "binary.lyric", tags: ["texto", "glifos", "narración", "énfasis"], layer: "main",
    summary: "Las palabras de una frase breve se encienden en 0 y 1 al ritmo de la voz. La frase queda visible al terminar.",
    example: { text: "UNA SEÑAL CAMBIÓ TODO", label: "EL MOMENTO DEL GIRO" },
    params: {
      text: { type: "string", default: "", doc: "Frase breve, de hasta doce palabras. Vacía usa la transcripción de la escena." },
      label: { type: "string", default: "", doc: "Rótulo opcional sobre la frase." },
    },
    create(ctx, p) {
      const words = layout(ctx, timedWords(ctx, p)), G = ctx.g.top;
      if (words.length) ctx.beat.hideCaptions = true;
      return { render(lt, beat, time) {
        const { cx, cy, u, content } = ctx.stage, a = B.fadeIO(lt, beat.dur);
        if (p.label) B.tag(G, p.label, cx, cy - content.h * 0.34, { u, size: 1.3, alpha: a });
        words.forEach((word, i) => {
          const q = prog(time, word.start, 0.22, "out");
          const following = words[i + 1];
          const dim = following && time >= following.start ? 0.83 : 1;
          if (q > 0) B.drawPts(G, word.points, 0, 0, { alpha: a * q * dim }, ctx);
        });
      } };
    },
  });
})();

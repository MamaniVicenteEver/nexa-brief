// Primitives for Binary's explanatory diagrams. Coordinates use the kit's safe area.
(function () {
  const K = Kit, B = K.binary;
  const { clamp, lerp } = K;
  const title = { type: "string", default: "", doc: "Título breve de la explicación." };
  const list = (doc) => ({ type: "array", required: true, doc });
  const text = (doc, value = "") => ({ type: "string", default: value, doc });
  const number = (doc, value, min, max) => ({ type: "number", default: value, min, max, doc });
  const image = (doc) => ({ type: "image", required: true, doc });
  const rows = (values, count) => Array.isArray(values) ? values.filter(v => v != null).slice(0, count) : [];
  const num = (value, fallback = 0) => Number.isFinite(Number(value)) ? Number(value) : fallback;
  const rate = (t, start, end) => K.ease.inOut(clamp((t - start) / (end - start)));

  function register(name, summary, tags, example, params, setup) {
    K.register({
      name: "binary." + name, summary, tags, example, params: { title, ...params }, layer: "main",
      create(ctx, p) {
        const { u, content, portrait } = ctx.stage;
        const G = ctx.g.top, c = content, x = (f) => c.x + c.w * f, y = (f) => c.y + c.h * f;
        const box = (left, top, right, bottom) => ({
          x: x(left), y: y(top), w: c.w * (right - left), h: c.h * (bottom - top),
        });
        const d = { ctx, G, c, u, portrait, x, y, box, alpha: 1 };

        function label(value, x0, y0, o = {}) {
          const s = String(value ?? "").trim();
          if (!s) return;
          G.save();
          G.globalAlpha = clamp(d.alpha * (o.alpha ?? 1));
          G.fillStyle = o.color || "#fff";
          const font = Math.max(13, u * (o.size ?? 2.9));
          G.font = (o.weight ?? 650) + " " + font + "px " +
            (o.mono === false ? "Inter, sans-serif" : "'JetBrains Mono', monospace");
          G.textBaseline = "middle";
          G.textAlign = o.align || "center";
          if (o.back) {
            const w = Math.min(G.measureText(s).width, o.max ?? c.w * 0.94);
            G.fillStyle = "#101010";
            G.fillRect(x0 - (G.textAlign === "center" ? w / 2 : G.textAlign === "right" ? w : 0) - u, y0 - font * 0.65, w + u * 2, font * 1.3);
            G.fillStyle = "#fff";
          }
          G.fillText(s, x0, y0, o.max ?? c.w * 0.94);
          G.restore();
        }
        function rect(b, opacity = 0.35, fill = "") {
          if (b.w <= 0 || b.h <= 0) return;
          G.save();
          G.globalAlpha = d.alpha;
          if (fill) {
            G.fillStyle = fill;
            G.fillRect(b.x, b.y, b.w, b.h);
          }
          G.strokeStyle = "rgba(255,255,255," + opacity + ")";
          G.lineWidth = Math.max(1, u * 0.14);
          G.strokeRect(b.x, b.y, b.w, b.h);
          G.restore();
        }
        function rule(ax, ay, bx, by, opacity = 0.24, width = 0.16) {
          G.save();
          G.globalAlpha = d.alpha * clamp(opacity);
          G.strokeStyle = "#fff";
          G.lineWidth = Math.max(0.7, u * width);
          G.beginPath();
          G.moveTo(ax, ay);
          G.lineTo(bx, by);
          G.stroke();
          G.restore();
        }
        function renderDigits(points, alpha = 1, cx = 0, cy = 0) {
          if (alpha > 0 && d.alpha > 0) B.drawPts(G, points, cx, cy, { alpha: clamp(alpha * d.alpha) }, ctx);
        }
        function ring(x0, y0, radius, opacity = 0.42) {
          B.ring(G, x0, y0, Math.max(1, radius), { width: Math.max(1, u * 0.18), color: "#fff", alpha: clamp(opacity * d.alpha) });
        }
        function tag(value, x0, y0, o = {}) {
          label(value, x0, y0, { size: 2.3, ...o, back: true });
        }
        function photo(src, b) {
          return B.sampleImage(ctx.img(src), b, {
            cell: u * 1.55, threshold: 0.075, contrast: 1.17, gamma: 0.86,
            vignette: false, keyBackground: false, treatment: "clear", detail: 0.28,
          }).map(q => ({ ...q, glyphScale: q.s === 2 ? 1.21 : 1.14 }));
        }
        Object.assign(d, { label, rect, rule, digits: renderDigits, ring, tag, photo });
        const draw = setup(d, p);
        return { render(lt, beat) {
          const t = clamp(lt / Math.max(0.1, beat.dur));
          d.alpha = clamp(lt / 0.24);
          if (lt >= beat.dur) return;
          G.save();
          if (p.title) {
            rule(x(0.02), y(0.083), x(0.98), y(0.083), 0.22);
            label(p.title, x(0.5), y(0.035), { size: 2.7, weight: 800 });
          }
          draw(t);
          G.restore();
        } };
      },
    });
  }

  function dot(x, y, i, a = 1, size = 1.52) {
    return { x, y, g: K.hash(i + 17) % 2, c: 1, s: 2, a: clamp(a), glyphScale: size };
  }
  function line(ax, ay, bx, by, gap, seed = 0) {
    const n = Math.min(260, Math.ceil(Math.hypot(bx - ax, by - ay) / gap));
    return Array.from({ length: n + 1 }, (_, i) => dot(
      lerp(ax, bx, i / (n || 1)), lerp(ay, by, i / (n || 1)), seed + i,
    ));
  }
  function matrix(b, cols, count, gapY = b.h / Math.ceil(count / cols)) {
    return Array.from({ length: count }, (_, i) => dot(
      b.x + b.w * (i % cols + 0.5) / cols, b.y + gapY * (Math.floor(i / cols) + 0.5), i,
    ));
  }
  function arc(x, y, w, h, n, from = 0, to = Math.PI * 2) {
    return Array.from({ length: n }, (_, i) => {
      const theta = lerp(from, to, i / n) - Math.PI / 2;
      return dot(x + Math.cos(theta) * w, y + Math.sin(theta) * h, i);
    });
  }

  B.explain = { register, dot, line, matrix, arc, rate, rows, num, list, text, number, image };
})();

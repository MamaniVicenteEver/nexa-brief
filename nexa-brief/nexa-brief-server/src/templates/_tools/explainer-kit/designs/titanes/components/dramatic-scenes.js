(function () {
  "use strict";

  const K = window.Kit;
  const definitions = K.titanes.dramaticScenes;
  const layerComponent = K.registry.get("common.capas");
  const layerScenes = new WeakMap();
  const layouts = {
    wide: { width: 1200, height: 675, title: [78, 231, 425, 76], visual: [536, 77, 616, 530], detail: [78, 425, 429], sourceY: 596 },
    portrait: { width: 675, height: 1200, title: [58, 162, 554, 84], visual: [44, 340, 587, 632], detail: [58, 986, 554], sourceY: 1088 },
  };
  const smooth = value => {
    const x = K.clamp(value);
    return x * x * (3 - 2 * x);
  };
  const hex = (value, fallback) => /^#[0-9a-f]{6}$/i.test(value) ? value : fallback;

  function palette(def, params) {
    const colors = { ...definitions.palette, ...def.palette, accent: def.accent };
    for (const key of Object.keys(colors)) colors[key] = hex(params[key], colors[key]);
    return colors;
  }

  function layerScene(def, params) {
    const colors = palette(def, params);
    const set = params.set ?? def.set;
    const solid = def.presentation === "solid";
    const actors = Object.entries(def.actors);
    const transform = ([x, y, escala]) => ({ x, y, escala });
    return {
      fondo: { preset: solid ? "liso" : "foco", color: colors.background, acento: colors.light,
        grano: solid ? 0 : .12, vineta: solid ? 0 : .65 },
      camara: { mov: "acercar", intensidad: params.drift ?? definitions.params.drift.default },
      elenco: [
        ...(set ? [{ id: "set", asset: set, x: .5, y: .5, escala: 1.8, profundidad: .61,
          estilo: { halo: 0, sombra: false } }] : []),
        ...actors.map(([id, actor]) => ({
          id: id.toLowerCase(), asset: params.cast?.[id]?.asset || actor.asset,
          pose: params.cast?.[id] ? params.cast[id].pose : actor.pose,
          ...transform(actor.wide), profundidad: .17, espejo: !!actor.mirror,
          estilo: { brillo: colors.accent, halo: solid ? 0 : .2, sombra: !solid },
        })),
      ],
      formato: { "9x16": { elenco: {
        ...(set ? { set: { escala: 1.8 } } : {}),
        ...Object.fromEntries(actors.map(([id, actor]) => [id.toLowerCase(), transform(actor.portrait)])),
      } } },
    };
  }

  function line(g, points, color, width = 1) {
    g.beginPath();
    g.moveTo(...points[0]);
    for (const point of points.slice(1)) g.lineTo(...point);
    g.strokeStyle = color;
    g.lineWidth = width;
    g.stroke();
  }

  function panel(g, x, y, w, h, fill, edge, radius = 5) {
    g.beginPath();
    g.roundRect(x, y, w, h, radius);
    g.fillStyle = fill;
    g.fill();
    if (edge) {
      g.strokeStyle = edge;
      g.lineWidth = 1.25;
      g.stroke();
    }
  }

  function shape(g, points, fill, edge) {
    g.beginPath();
    g.moveTo(...points[0]);
    for (const point of points.slice(1)) g.lineTo(...point);
    g.closePath();
    g.fillStyle = fill;
    g.fill();
    if (edge) {
      g.strokeStyle = edge;
      g.lineWidth = 1.25;
      g.stroke();
    }
  }

  function dot(g, x, y, radius, color) {
    g.beginPath();
    g.arc(x, y, radius, 0, Math.PI * 2);
    g.fillStyle = color;
    g.fill();
  }

  function glow(g, x, y, radius, color, strength) {
    const light = g.createRadialGradient(x, y, 0, x, y, radius);
    light.addColorStop(0, color);
    light.addColorStop(1, color + "00");
    g.save();
    g.globalAlpha *= strength;
    g.fillStyle = light;
    g.fillRect(x - radius, y - radius, radius * 2, radius * 2);
    g.restore();
  }

  function alpha(g, fraction, draw) {
    if (fraction <= 0) return;
    g.save();
    g.globalAlpha *= fraction;
    draw();
    g.restore();
  }

  function text(g, value, x, y, width, size, color, font = "Inter", weight = 400, align = "left", outline) {
    if (value == null || value === "") return;
    g.font = weight + " " + size + "px " + font + ", sans-serif";
    g.textAlign = align;
    g.textBaseline = "alphabetic";
    g.fillStyle = color;
    if (outline) {
      g.strokeStyle = outline;
      g.lineWidth = Math.max(1.25, size * .047);
      g.lineJoin = "round";
      g.strokeText(String(value), x, y, width);
    }
    g.fillText(String(value), x, y, width);
  }

  function title(g, value, position, color, outline) {
    const [x, y, width, size] = position;
    const words = String(value || "").toLocaleUpperCase().split(/\s+/).filter(Boolean);
    const maxLines = 3;
    for (let height = size; height >= size * .44; height -= 2) {
      g.font = "400 " + height + "px Anton, sans-serif";
      const rows = [];
      for (const word of words) {
        const last = rows.at(-1);
        if (last && g.measureText(last + " " + word).width <= width) rows[rows.length - 1] += " " + word;
        else rows.push(word);
      }
      if (rows.length <= maxLines || height - 2 < size * .44) {
        if (rows.length > maxLines) rows.splice(maxLines - 1, rows.length, rows.slice(maxLines - 1).join(" "));
        rows.forEach((row, index) => text(g, row, x, y + index * height * 1.03, width, height, color, "Anton", 400, "left", outline));
        return;
      }
    }
  }

  function tag(g, value, x, y, width, c, highlighted) {
    panel(g, x, y, width, 51, c.background, (highlighted ? c.accent : c.muted) + "80");
    text(g, value, x + width / 2, y + 33, width - 22, 20, highlighted ? c.ink : c.muted, "Inter", 900, "center");
  }

  function drawThreshold(g, p, c, width, height, portrait, q) {
    const center = width * (portrait ? .50 : .728);
    const top = height * (portrait ? .357 : .218);
    const bottom = height * (portrait ? .702 : .734);
    const gap = p.access === "open" ? q * width * .095 : 0;
    const weight = portrait ? 3 : 4;
    const edge = p.access === "pending" || q < .30 ? c.muted : c.accent;
    if (gap > 0) {
      line(g, [[center - gap, top], [center - gap, bottom]], edge, weight);
      line(g, [[center + gap, top], [center + gap, bottom]], edge, weight);
    } else {
      line(g, [[center, top], [center, bottom]], edge, weight);
      line(g, [[center - 16, top], [center + 16, top]], edge, weight);
    }
  }

  function paper(g, value, x, y, w, h, angle, c) {
    g.save();
    g.translate(x, y);
    g.rotate(angle);
    shape(g, [[-w / 2, 0], [w / 2, 0], [w * .43, -h], [-w * .43, -h]], c.ink, c.background);
    line(g, [[-w * .37, -h * .75], [w * .37, -h * .75]], c.accent, 2);
    text(g, value, 0, -h * .29, w * .78, Math.min(21, h * .41), c.background, "Inter", 900, "center");
    g.restore();
  }

  function renderFullFrame(ctx, def, p, c, layers, t, progress, q) {
    const g = ctx.g.main;
    const { portrait, W, H } = ctx.stage;
    const width = portrait ? 675 : 1200;
    const height = portrait ? 1200 : 675;
    layers.render(t);
    if (layers.errors?.length) return;

    g.save();
    g.scale(W / width, H / height);
    const x = width * (portrait ? .077 : .052);
    const content = width * (portrait ? .84 : .44);
    const ink = c.ink;
    const outline = ctx.beat.params?.set ? c.background : undefined;
    const kickerY = height * (portrait ? .084 : .101);
    text(g, p.kicker, x, kickerY, content, portrait ? 19 : 17, c.accent, "Inter", 900, "left", outline);
    title(g, p.title, [x, height * (portrait ? .153 : .263), content, portrait ? 82 : 92], ink, outline);

    if (def.id === "bargainingTable") {
      const secondAt = Math.min(.89, p.revealAt + .08);
      const second = smooth((progress - secondAt) / Math.min(.21, 1 - secondAt));
      const paperWidth = width * (portrait ? .30 : .16);
      const paperHeight = height * (portrait ? .052 : .074);
      const tableY = height * (portrait ? .758 : .833);
      paper(g, p.firstTerm, width * (portrait ? .227 + q * .07 : .601 + q * .029),
        tableY, paperWidth, paperHeight, -.055, c);
      paper(g, p.secondTerm, width * (portrait ? .773 - second * .07 : .852 - second * .021),
        tableY - paperHeight * .09, paperWidth, paperHeight, .048, c);
    } else {
      drawThreshold(g, p, c, width, height, portrait, q);
      text(g, p.condition, x, height * (portrait ? .763 : .701), content,
        portrait ? 28 : 25, ink, "Inter", 900, "left", outline);
    }

    if (q >= .30) text(g, p.outcome, x, height * (portrait ? .923 : .846), width * .87,
      portrait ? 31 : 30, ink, "Inter", 900, "left", outline);
    text(g, p.source, x, height * (portrait ? .957 : .975), width * .86,
      portrait ? 15 : 13, ink, "Inter", 900, "left", outline);
    g.restore();
  }

  function dependencyChain({ g, p, c, q }) {
    const broken = p.status === "interrupted" ? q : 0;
    const edge = p.status === "atRisk" ? c.accent + "80" : c.accent;
    panel(g, 59, 392, 124, 78, c.background, c.muted + "92");
    panel(g, 415, 392, 124, 78, c.background, c.muted + "92");
    for (const x of [91, 446]) {
      panel(g, x, 412, 59, 27, c.light, c.muted + "63", 2);
      line(g, [[x + 12, 452], [x + 47, 452]], c.muted, 2);
    }
    line(g, [[183, 431], [299 - broken * 31, 431]], edge, 2);
    line(g, [[299 + broken * 31, 431], [415, 431]], edge, 2);
    alpha(g, q, () => {
      const width = 26 + broken * 42;
      glow(g, 299, 430, 107, c.accent, .28);
      panel(g, 299 - width / 2, 415, width, 32, c.background, c.accent);
      if (broken > .08) line(g, [[306, 418], [294, 430], [307, 436], [295, 447]], c.accent, 2);
      tag(g, p.dependency, 369, 492, 216, c, true);
    });
    tag(g, p.product, 33, 492, 183, c, false);
  }

  function attentionShift({ g, p, c, q }) {
    const phoneY = 237 - q * 14;
    panel(g, 32, phoneY, 114, 220, c.background, c.muted, 13);
    panel(g, 42, phoneY + 33, 94, 149, c.light, c.muted + "67", 4);
    line(g, [[72, phoneY + 15], [108, phoneY + 15]], c.accent + "91", 2);
    for (const [index, fill] of [c.muted, c.accent].entries()) {
      panel(g, 56, phoneY + 49 + index * 62, 66, 47, fill + (index ? "58" : "43"), fill + "8C", 4);
    }
    const locale = p.locale || "es-419";
    const format = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 });
    const max = Math.max(p.firstValue, p.secondValue, 1);
    panel(g, 203, 416, 364, 137, c.background, c.muted + "66");
    for (const [i, name, value] of [[0, p.firstName, p.firstValue], [1, p.secondName, p.secondValue]]) {
      const y = 455 + i * 39;
      text(g, name, 222, y, 102, 20, c.ink);
      panel(g, 340, y - 13, 135, 4, c.light);
      if (value > 0 && q > 0) panel(g, 340, y - 14, 135 * value / max * q, 6, i ? c.muted : c.accent);
      alpha(g, q, () => text(g, format.format(value), 544, y, 61, 22, c.ink, "Inter", 900, "right"));
    }
    text(g, p.metric, 222, 533, 321, 17, c.muted);
  }

  function beforeTheApplause({ g, p, c, q, archive }) {
    if (archive?.videoWidth) {
      g.save();
      g.beginPath();
      g.roundRect(8, 35, 584, 440, 4);
      g.clip();
      const sourceWidth = Math.min(archive.videoWidth, archive.videoHeight * 584 / 440);
      const sourceHeight = sourceWidth * 440 / 584;
      g.drawImage(archive, (archive.videoWidth - sourceWidth) / 2,
        (archive.videoHeight - sourceHeight) / 2, sourceWidth, sourceHeight, 8, 35, 584, 440);
      g.restore();
    } else {
      shape(g, [[238, 349], [358, 349], [344, 461], [254, 461]], c.background, c.accent + "86");
      line(g, [[241, 348], [247, 324], [281, 307]], c.muted, 2);
      line(g, [[357, 348], [351, 326], [319, 313]], c.muted, 2);
      dot(g, 282, 307, 4, c.accent);
      dot(g, 319, 313, 4, c.accent);
      for (let index = 0; index < 13; index++) {
        const x = 48 + index * 42;
        const y = 478 - 24 * Math.cos(index * 1.9);
        dot(g, x, y, 12, c.background);
        shape(g, [[x - 22, 517], [x - 17, y + 11], [x + 15, y + 11], [x + 23, 517]], c.background);
        if (p.reaction === "applause") alpha(g, q, () => {
          const rise = q * (index % 3 === 1 ? 18 : 9);
          line(g, [[x - 15, y + 16], [x - 20, y + 4 - rise], [x - 16, y - 2 - rise]], c.accent + "9C", 2);
        });
        if (p.reaction === "objection" && index === 8) alpha(g, q, () => {
          line(g, [[x + 11, y + 16], [x + 19, y - 15 - q * 18]], c.accent, 4);
        });
      }
    }
    tag(g, p.line, 64, 525, 472, c, q > .5);
  }

  function theDissentingSeat({ g, p, c, q }) {
    const heard = p.response === "heard";
    const deferred = p.response === "deferred";
    shape(g, [[73, 457], [128, 386], [548, 386], [565, 457]], c.light, c.muted + "96");
    panel(g, 73, 457, 492, 31, c.background, c.muted + "62");
    line(g, [[176, 425], [173, 386], [198, 363]], c.accent + "AD", 2.5);
    dot(g, 198, 363, 5, c.accent);
    line(g, [[446, 413], [444, 388], [416, 372]], c.muted + "AB", 2);
    dot(g, 416, 372, 4, c.muted);
    alpha(g, q, () => {
      const litX = deferred ? 302 : heard ? 416 : 198;
      glow(g, litX, 369, 86, c.accent, heard ? .33 : .18);
      line(g, [[198, 366], [198, 443], [litX, 443]], c.accent + "8B", 2);
      tag(g, p.objection, 110, 502, 380, c, true);
    });
  }

  function afterHours({ g, p, c, q, progress, portrait }) {
    const roof = portrait ? 62 : 12;
    for (let index = 0; index < 6; index++) {
      const x = 43 + index * 89;
      const light = 1 - smooth((progress - p.revealAt * .60 - index * .045) / .15);
      line(g, [[x + 21, 0], [x + 21, roof]], c.muted + "35");
      panel(g, x, roof, 42, 5, c.light, c.muted + "32");
      alpha(g, light, () => {
        glow(g, x + 21, roof + 12, 83, c.muted, .22);
        panel(g, x, roof, 42, 5, c.ink);
      });
    }
    const deskX = portrait ? 162 : 203;
    shape(g, [[deskX, 419], [deskX + 245, 419], [deskX + 275, 451], [deskX - 32, 451]], c.light, c.accent + "70");
    line(g, [[deskX - 12, 452], [deskX - 12, 515]], c.muted + "8D", 3);
    line(g, [[deskX + 250, 452], [deskX + 250, 515]], c.muted + "8D", 3);
    const lampX = deskX + 209;
    line(g, [[lampX, 420], [lampX, 357], [lampX - 40, 332]], c.accent + "B2", 2);
    shape(g, [[lampX - 64, 348], [lampX - 49, 326], [lampX - 32, 336], [lampX - 32, 348]], c.background, c.accent);
    glow(g, lampX - 45, 360, 104, c.accent, .16 + q * .17);
    panel(g, 40, 195, 112, 51, c.background, c.muted + "76");
    text(g, p.clock, 96, 232, 92, 34, c.ink, "Anton", 400, "center");
  }

  function warningOnTheTable({ g, p, c, q }) {
    const paperX = 114 + q * 53;
    const paperY = 379 - q * 3;
    shape(g, [[70, 476], [123, 393], [488, 393], [548, 476]], c.light, c.muted + "8C");
    g.save();
    g.translate(paperX, paperY);
    g.rotate(-.13 * (1 - q));
    panel(g, 0, 0, 287, 136, c.ink, c.ink, 2);
    line(g, [[16, 17], [269, 17]], c.background + "85");
    text(g, p.document, 16, 39, 255, 20, c.background, "Inter", 900);
    for (const [y, width] of [[52, 229], [64, 218], [108, 202], [120, 164]]) {
      line(g, [[16, y], [16 + width, y]], c.background + "53", 1.5);
    }
    alpha(g, q, () => {
      panel(g, 12, 73, 263, 27, c.accent, "", 1);
      text(g, p.warning, 18, 92, 250, 16, c.background, "Inter", 900);
    });
    g.restore();
  }

  function pointOfNoReturn({ g, p, c, q, progress }) {
    const x = 155, y = 384, w = 290;
    if (p.action === "send") {
      panel(g, x, y, w, 118, c.background, c.muted + "91");
      text(g, p.commitment, x + 18, y + 37, 252, 21, c.ink);
      panel(g, x + 197, y + 59, 72, 42, q > .5 ? c.accent : c.light, c.accent);
      const color = q > .5 ? c.background : c.ink;
      line(g, [[x + 216, y + 82], [x + 247, y + 70], [x + 236, y + 90], [x + 227, y + 82]], color, 1.8);
      shape(g, [[x + 144 + q * 63, y + 94], [x + 151 + q * 63, y + 113],
        [x + 158 + q * 63, y + 101]], c.ink);
    } else if (p.action === "announce") {
      shape(g, [[x + 46, y], [x + w - 46, y], [x + w - 62, y + 121], [x + 63, y + 121]], c.background, c.muted);
      line(g, [[x + 135, y], [x + 143, y - 45], [x + 173, y - 58]], c.muted, 3);
      dot(g, x + 173, y - 58, 5, c.accent);
      glow(g, x + 173, y - 58, 88, c.accent, q * .39);
      text(g, p.commitment, x + 144, y + 71, 160, 22, c.ink, "Inter", 900, "center");
    } else {
      panel(g, x, y, w, 118, c.ink, c.ink, 2);
      text(g, p.commitment, x + 18, y + 32, 252, 22, c.background, "Inter", 900);
      line(g, [[x + 19, y + 45], [x + 235, y + 45]], c.background + "64");
      line(g, [[x + 138, y + 96], [x + 267, y + 96]], c.background + "64");
      alpha(g, q, () => {
        g.beginPath();
        g.moveTo(x + 153, y + 92);
        g.bezierCurveTo(x + 187, y + 53, x + 174, y + 116, x + 207, y + 73);
        g.bezierCurveTo(x + 210, y + 66, x + 218, y + 99, x + 250, y + 79);
        g.strokeStyle = c.background;
        g.lineWidth = 2.3;
        g.stroke();
      });
      const tipX = x + 153 + q * 103;
      const tipY = y + 92 - (1 - smooth(progress / p.revealAt)) * 38;
      line(g, [[tipX, tipY], [tipX + 61, tipY - 57]], c.background, 7);
      line(g, [[tipX + 6, tipY - 5], [tipX + 61, tipY - 57]], c.accent, 2);
    }
  }

  function whoPaysThePrice({ g, p, c, q }) {
    line(g, [[38, 481], [169, 415], [478, 415], [572, 481]], c.muted + "80", 1.5);
    line(g, [[36, 489], [570, 489]], c.accent + "79", 1.5);
    const x = 66 + q * 32, y = 358 + q * 25;
    glow(g, x + 51, y + 70, 104, c.accent, .07 + q * .11);
    panel(g, x, y, 104, 126, c.background, c.accent + "C0", 4);
    panel(g, x + 12, y + 21, 80, 58, c.light, c.muted + "79", 3);
    dot(g, x + 52, y + 40, 9, c.accent);
    g.beginPath();
    g.arc(x + 52, y + 74, 19, Math.PI, Math.PI * 2);
    g.fillStyle = c.accent;
    g.fill();
    for (const [offset, width] of [[91, 64], [100, 54], [109, 68]]) {
      line(g, [[x + 15, y + offset], [x + 15 + width, y + offset]], c.muted + "8A", 1.4);
    }
    tag(g, p.role, 63, 319, 184, c, false);
    alpha(g, q, () => tag(g, p.impact, 176, 508, 399, c, true));
  }

  const drawings = { dependencyChain, attentionShift, beforeTheApplause,
    theDissentingSeat, afterHours, warningOnTheTable, pointOfNoReturn, whoPaysThePrice };
  const displayDetail = (id, params) => params.outcome ?? (id === "afterHours" ? params.pressure : null);

  function renderScene(ctx, def, p, layers, t, beat) {
    const g = ctx.g.main;
    const portrait = ctx.stage.portrait;
    const l = layouts[portrait ? "portrait" : "wide"];
    const c = palette(def, p);
    const progress = K.clamp(t / Math.max(.1, beat.dur));
    const q = smooth((progress - p.revealAt) / Math.min(.23, .98 - p.revealAt));
    if (def.presentation === "solid") return renderFullFrame(ctx, def, p, c, layers, t, progress, q);
    layers.render(t);
    if (layers.errors?.length) return;

    g.save();
    g.scale(ctx.stage.W / l.width, ctx.stage.H / l.height);
    const shade = portrait ? g.createLinearGradient(0, 0, 0, l.height) : g.createLinearGradient(0, 0, l.width, 0);
    shade.addColorStop(0, c.background);
    shade.addColorStop(.36, c.background + "E8");
    shade.addColorStop(.57, c.background + "35");
    shade.addColorStop(1, c.background + "06");
    g.fillStyle = shade;
    g.fillRect(0, 0, l.width, l.height);

    const [vx, vy, vw, vh] = l.visual;
    const archive = p.archiveClip ? ctx.clip(p.archiveClip, t + p.start) : null;
    g.save();
    g.translate(vx, vy);
    g.scale(vw / 600, vh / 600);
    drawings[def.id]({ g, p, c, q, progress, portrait, archive });
    g.restore();

    const [tx, ty, tw] = l.title;
    const kickerY = portrait ? 67 : 136;
    line(g, [[tx, kickerY - 24], [tx + 37, kickerY - 24]], c.accent, 2);
    text(g, p.kicker, tx, kickerY, tw, portrait ? 17 : 16, c.accent, "Inter", 900);
    title(g, p.title, l.title, c.ink);

    const [dx, dy, dw] = l.detail;
    const detail = displayDetail(def.id, p);
    alpha(g, q, () => {
      if (!detail) return;
      const detailShade = g.createLinearGradient(dx, dy - 24, dx + dw, dy - 24);
      detailShade.addColorStop(0, c.background + "EE");
      detailShade.addColorStop(1, c.background + "00");
      g.fillStyle = detailShade;
      g.fillRect(dx - 4, dy - 25, dw + 12, 43);
      line(g, [[dx, dy - 19], [dx, dy + 4]], c.accent, 2);
      text(g, detail, dx + 13, dy, dw - 13, portrait ? 25 : 22, c.ink);
    });
    if (p.source) {
      const footer = g.createLinearGradient(tx - 10, l.sourceY, tx + tw, l.sourceY);
      footer.addColorStop(0, c.background + "D6");
      footer.addColorStop(1, c.background + "00");
      g.fillStyle = footer;
      g.fillRect(tx - 10, l.sourceY - 19, tw, 27);
      text(g, p.source, tx, l.sourceY, tw, portrait ? 14 : 13, c.ink);
    }
    g.restore();
  }

  for (const def of definitions.scenes) {
    const defaults = { ...palette(def, {}), set: def.set || "" };
    const params = { ...definitions.params, ...def.params };
    for (const [key, value] of Object.entries(defaults)) params[key] = { ...params[key], default: value };
    K.register({
      name: "titanes." + def.id, label: def.label, layer: "main", opaque: true, post: 0,
      tags: ["editorial", "dramatic scenes", ...def.tags], summary: def.summary,
      params,
      example: { ...def.example, accent: def.accent, ...(def.palette && { background: def.palette.background }) },
      prepare(beats, options) {
        const withLayers = beats.map(beat => {
          const params = layerScene(def, beat.params || {});
          layerScenes.set(beat, params);
          return { ...beat, params };
        });
        return layerComponent.prepare(withLayers, options);
      },
      create(ctx, params) {
        const layers = K.capas.create(ctx, layerScenes.get(ctx.beat), ctx.beat.dur);
        return {
          render(t, beat) { renderScene(ctx, def, params, layers, t, beat); },
          dispose() { layers.dispose(); },
        };
      },
    });
  }
})();

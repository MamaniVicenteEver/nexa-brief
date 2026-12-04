export function cineDatumBox(format, width, height) {
  const desktop = format === 'escritorio';
  return {
    x: width * (desktop ? .065 : .075),
    y: height * (desktop ? .186 : .515),
    w: width * (desktop ? .305 : .85),
    h: height * (desktop ? .385 : .173),
  };
}

const overlap = (a, b, gap) =>
  a.x < b.x + b.w + gap && b.x < a.x + a.w + gap &&
  a.y < b.y + b.h + gap && b.y < a.y + a.h + gap;

// It only runs in authored Cine shots. The positions are resolved anew from the
// current frame, so seeking and rendering frames out of order give the same image.
export function createCineLabels(plan, format, width, height) {
  const desktop = format === 'escritorio';
  const unit = Math.min(width, height) / 1080;
  const margin = 26 * unit;
  const top = height * (desktop ? .115 : .085);
  const bottom = height * (desktop ? .872 : .705);
  const reserved = plan.ficha ? [cineDatumBox(format, width, height)] : [];
  const queued = [];
  const principal = new Set(plan.principales ?? []);
  return {
    add(g, {id, main = false, choices, draw}) {
      queued.push({
        rank: principal.has(id) ? 2 : main ? 1 : 0,
        opacity: g.globalAlpha,
        transform: g.getTransform(),
        choices,
        draw,
      });
    },
    draw(g) {
      const limit = plan.maximo ?? (desktop ? 3 : 2);
      let shown = 0;
      for (const option of queued.sort((a,b) => b.rank - a.rank)) {
        if (shown >= limit) break;
        const choice = option.choices.find(({box}) =>
          box.x >= margin && box.x + box.w <= width - margin &&
          box.y >= top && box.y + box.h <= bottom &&
          !reserved.some(other => overlap(box, other, 14 * unit)));
        if (!choice) continue;
        g.save();
        try {
          g.setTransform(option.transform);
          g.globalAlpha = option.opacity * (option.rank ? 1 : .62);
          option.draw(choice);
        } finally {
          g.restore();
        }
        reserved.push(choice.box);
        shown++;
      }
    },
  };
}

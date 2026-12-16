import type { SKRSContext2D as Context } from '@napi-rs/canvas';
import type { Design, Layout } from '../lib/catalog';
import { at, type Divider, type PanelLabel } from './Panel';
import { lettering, type Wordmark } from './Wordmark';

type Point = [number, number];

// All coordinates are in the parent's artboard space. No dependency on a network's pixel size.
export function NodeTech(
  ctx: Context,
  layout: Layout,
  design: Design,
  settings: NonNullable<Design['rough']>,
  halfHeight: number,
  mode: 'wide' | 'page' | 'portrait',
) {
  const { palette, fonts } = design;
  const { grid, trace, sketch, tag } = settings;
  const w = layout.artWidth,
    center = w / 2;
  const unit = layout.logoWidth / 300;

  function line(points: Point[], color: string, weight: number) {
    ctx.beginPath();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = color;
    ctx.lineWidth = weight;
    for (const [x, y] of points) ctx.lineTo(x, y);
    ctx.stroke();
  }
  function pin(x: number, y: number, r: number) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = palette.background;
    ctx.fill();
    ctx.stroke();
  }
  function background() {
    ctx.save();
    const step = grid.spacing * unit;
    if (!Number.isFinite(step) || step < 1) throw new Error('Invalid Rough grid spacing');
    ctx.globalAlpha = grid.opacity;
    ctx.fillStyle = palette.ink;
    ctx.beginPath();
    for (let y = 0; y < halfHeight; y += step)
      for (let x = center % step; x < w; x += step) {
        const r = grid.radius * unit;
        ctx.moveTo(x + r, y);
        ctx.arc(x, y, r, 0, Math.PI * 2);
        if (y) {
          ctx.moveTo(x + r, -y);
          ctx.arc(x, -y, r, 0, Math.PI * 2);
        }
      }
    ctx.fill();
    // The circuit continues across the TV margins beyond the cropped web strip.
    if (mode === 'wide')
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.translate(center, 0);
        ctx.scale(side, side);
        ctx.globalAlpha = 0.32;
        const y = layout.stripHeight / 2 + step * 4;
        for (let n = 0; n < 3; n++) {
          const offset = n * step,
            end = step * (8 + 4 * n);
          line(
            [
              [-center, y + offset],
              [-step * 15, y + offset],
              [-step * 10, y + step * 5 + offset],
              [end, y + step * 5 + offset],
            ],
            palette.ink,
            1.6,
          );
          pin(end, y + step * 5 + offset, 4);
        }
        ctx.restore();
      }
    ctx.restore();
  }
  const divider: typeof Divider = (_, l, x, top, bottom, origin = l.axis) => {
    ctx.save();
    const path: Point[] = [];
    for (let i = 0; i <= 21; i++) {
      const y = top + ((bottom - top) * i) / 21;
      path.push([at(x, y, l, origin) + Math.sin(x + i * 7.98) * l.stroke * 0.14, y]);
    }
    line(path, palette.background, l.stroke * 2.3);
    line(path, palette.accent, l.stroke);
    ctx.restore();
  };

  const label: typeof PanelLabel = (_, data, l, index, x, y, available, direction) => {
    const panel = data.panels[index]!;
    const text = panel.labels?.[mode] ?? panel.label,
      h = l.tagHeight;
    const width = Math.min(available - h * 0.67, h * (1.1 + 0.436 * text.length));
    const left =
      direction === 0 ? x - width / 2 : direction === 1 ? x + h * 0.35 : x - h * 0.35 - width;
    ctx.save();
    ctx.globalAlpha = tag.opacity;
    ctx.fillStyle = tag.background;
    ctx.fillRect(left, y - h / 2, width, h);
    ctx.globalAlpha = 1;
    ctx.fillStyle = tag.marker;
    ctx.fillRect(left, y - h / 2, h * 0.15, h);
    const textWidth = Math.min(width - h * 0.64, h * 0.447 * text.length);
    lettering(
      ctx,
      text,
      fonts.label,
      palette.label,
      left + (width - textWidth) / 2 + h * 0.06,
      y - h * 0.27,
      textWidth,
      h * 0.54,
    );
    ctx.restore();
  };

  function annotations() {
    // Small freehand code brackets on the left and a click pointer on the right.
    ctx.save();
    ctx.globalAlpha = sketch.opacity;
    ctx.scale(sketch.scale, sketch.scale);
    const ink = sketch.color;
    ctx.translate(-40, 0);
    line(
      [
        [-179, -79],
        [-196, -69],
        [-203, -63],
        [-194, -57],
        [-182, -53],
      ],
      ink,
      3.3,
    );
    line(
      [
        [-161, -87],
        [-169, -66],
        [-176, -45],
      ],
      ink,
      3.3,
    );
    line(
      [
        [-153, -79],
        [-140, -71],
        [-134, -67],
        [-142, -60],
        [-155, -55],
      ],
      ink,
      3.3,
    );
    ctx.translate(80, 0);
    line(
      [
        [153, -58],
        [165, -26],
        [171, -39],
        [182, -29],
        [187, -34],
        [176, -45],
        [189, -48],
        [153, -58],
      ],
      ink,
      3.2,
    );
    line(
      [
        [144, -67],
        [136, -75],
      ],
      ink,
      3.2,
    );
    line(
      [
        [155, -70],
        [158, -81],
      ],
      ink,
      3.2,
    );
    line(
      [
        [141, -56],
        [130, -54],
      ],
      ink,
      3.2,
    );
    ctx.restore();
  }

  const wordmark: typeof Wordmark = (_, data, l, start, end) => {
    const { logoWidth: width, logoHeight: height, axis } = l;
    ctx.save();
    ctx.translate(center, axis);
    ctx.scale(unit, unit);
    const a = trace.amplitude;
    const left = (start - center) / unit,
      right = (end - center) / unit;
    for (const side of [-1, 1]) {
      const extent = side === 1 ? right : -left;
      ctx.save();
      ctx.scale(side, 1);
      line(
        [
          [extent, 0],
          [extent - 24, 0],
          [extent - 36, -12],
          [extent - 54, -12],
          [extent - 66, 0],
          [150, 0],
        ],
        palette.accent,
        trace.width,
      );
      pin(extent - 54, -12, trace.terminal);
      ctx.restore();
    }
    line(
      [
        [-150, 0],
        [-51, 0],
        [-44, 0],
        [-44, -a],
        [-23, -a],
        [-23, a],
        [0, a],
        [0, -a],
        [23, -a],
        [23, 0],
        [150, 0],
      ],
      palette.accent,
      trace.width,
    );
    pin(-124, 0, trace.terminal);
    pin(124, 0, trace.terminal);
    annotations();
    ctx.restore();
    lettering(
      ctx,
      data.brand,
      fonts.title,
      palette.title,
      center - width / 2,
      axis - l.logoGap - height,
      width,
      height,
      data.treatment.titleWeight,
    );
    ctx.save();
    const box = l.subtitleHeight;
    ctx.translate(center, axis + l.subtitleGap + box / 2);
    ctx.rotate(settings.tapeAngle);
    // Offset marker strokes keep the edges irregular without obscuring the type.
    ctx.fillStyle = palette.accent;
    ctx.fillRect(-width * 0.486, -box / 2, width * 0.972, box);
    for (const sign of [-1, 1]) {
      const x = (sign * width) / 2;
      ctx.beginPath();
      for (let i = 0; i <= 16; i++) {
        const y = box * (i / 16 - 0.5);
        ctx.lineTo(x - y * 0.17 + Math.sin(i * 9.2 + sign) * unit * 4, y);
      }
      ctx.lineTo(x * 0.88, box / 2);
      ctx.lineTo(x * 0.88, -box / 2);
      ctx.fill();
    }
    const topicWidth = width * l.subtitleRatio;
    lettering(
      ctx,
      data.topic,
      fonts.subtitle,
      palette.subtitle,
      -topicWidth / 2,
      -box * 0.346,
      topicWidth,
      box * 0.692,
      data.treatment.subtitleWeight,
    );
    ctx.restore();
  };
  return { background, divider, wordmark, label };
}

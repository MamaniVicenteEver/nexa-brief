import type { SKRSContext2D as Context } from '@napi-rs/canvas';
import type { Design, Layout } from '../lib/catalog';

// Fit the actual glyphs (not the em box) to their target rectangle.
export function lettering(
  ctx: Context,
  value: string,
  font: string,
  color: string,
  x: number,
  y: number,
  w: number,
  h: number,
  weight = 0,
) {
  ctx.save();
  ctx.font = '200px "' + font + '"';
  const m = ctx.measureText(value);
  ctx.translate(x, y);
  ctx.scale(
    w / (m.actualBoundingBoxLeft + m.actualBoundingBoxRight),
    h / (m.actualBoundingBoxAscent + m.actualBoundingBoxDescent),
  );
  ctx.fillStyle = color;
  ctx.fillText(value, m.actualBoundingBoxLeft, m.actualBoundingBoxAscent);
  if (weight) {
    ctx.strokeStyle = color;
    ctx.lineWidth = weight;
    ctx.lineJoin = 'round';
    ctx.strokeText(value, m.actualBoundingBoxLeft, m.actualBoundingBoxAscent);
  }
  ctx.restore();
}
export function Wordmark(
  ctx: Context,
  { brand, topic, palette, fonts, treatment }: Design,
  l: Layout,
  start: number,
  end: number,
) {
  const { axis, logoWidth: w, logoHeight: h, subtitleHeight: box, tick } = l;
  ctx.save();
  ctx.strokeStyle = palette.accent;
  ctx.lineWidth = l.stroke * 0.85;
  ctx.lineCap = 'round';
  const cx = l.artWidth / 2,
    x = cx - w / 2;
  ctx.beginPath();
  ctx.moveTo(start, axis);
  ctx.lineTo(end, axis);
  for (const [i, position] of l.ticks.entries()) {
    const tx = x + w * position;
    ctx.moveTo(tx, axis - tick);
    ctx.lineTo(tx, axis + (i === 0 ? tick : 0));
  }
  ctx.stroke();
  lettering(
    ctx,
    brand,
    fonts.title,
    palette.title,
    x,
    axis - l.logoGap - h,
    w,
    h,
    treatment.titleWeight,
  );
  const top = axis + l.subtitleGap;
  ctx.fillStyle = palette.accent;
  ctx.fillRect(x, top, w, box);
  lettering(
    ctx,
    topic,
    fonts.subtitle,
    palette.subtitle,
    x + (w * (1 - l.subtitleRatio)) / 2,
    top + box * 0.13,
    w * l.subtitleRatio,
    box * 0.74,
    treatment.subtitleWeight,
  );
  ctx.restore();
}

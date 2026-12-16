import { createCanvas, type SKRSContext2D as Context, type Image } from '@napi-rs/canvas';
import type { Design, Panel, Layout } from '../lib/catalog';
import { lettering } from './Wordmark';

type Frame = { left: number; right: number; top: number; bottom: number; center: number };
export const at = (x: number, y: number, l: Layout, center = l.axis) => x + (center - y) * l.slant;

export function PanelImage(
  ctx: Context,
  l: Layout,
  p: Panel,
  image: Image,
  frame: Frame,
  wide: boolean,
  seed: number,
  overlay?: Design['treatment']['photoOverlay'],
) {
  const { left, right, top, bottom, center } = frame;
  const width = right - left,
    height = bottom - top;
  const cut = (x: number, y: number) => at(x, y, l, center);
  ctx.save();
  ctx.beginPath();
  // Continue beyond the desktop band with a torn edge for the TV composition.
  const edge = (a: number, b: number, y: number) => {
    const delta = b - a,
      steps = Math.ceil(Math.abs(delta) / 3);
    for (let step = 0; step <= steps; step++) {
      const x = a + (delta * step) / steps;
      const rough = wide
        ? Math.sin(x * 0.045 + seed) * 6 + Math.sin(x * 0.17) * 2 + Math.sin(x * 2.997) * 3
        : 0;
      ctx.lineTo(cut(x, y + rough), y + rough);
    }
  };
  edge(left, right, top);
  edge(right, left, bottom);
  ctx.closePath();
  ctx.clip();
  const pad = Math.max(Math.abs(center - top), Math.abs(center - bottom)) * l.slant;
  const [sx, sy, sw, sh] = p.source ?? [0, 0, image.width, image.height];
  if (sx < 0 || sy < 0 || sw <= 0 || sh <= 0 || sx + sw > image.width || sy + sh > image.height)
    throw new Error('Invalid panel coordinates: ' + p.image);
  // Extend the edge of a tile when a focal point is close to a slanted cut.
  const [before, after] = p.bleed ?? [0, 0];
  const scale =
    Math.max((width + pad * 2) / (sw + before + after), (height + 24) / sh) *
    l.zoom *
    (wide ? p.zoom : 1);
  const w = sw * scale,
    h = sh * scale;
  const x = Math.max(
    right + pad - w - after * scale,
    Math.min(left - pad + before * scale, left + p.position[0]! * width - p.focus[0]! * w),
  );
  const y = Math.max(
    bottom + 12 - h,
    Math.min(top - 12, top + p.position[1]! * height - p.focus[1]! * h),
  );
  if (before) ctx.drawImage(image, sx, sy, 2, sh, x - before * scale, y, before * scale + 1, h);
  if (after) ctx.drawImage(image, sx + sw - 2, sy, 2, sh, x + w - 1, y, after * scale + 1, h);
  if (p.curve) {
    const sample = p.soften ?? 1;
    const layer = createCanvas(Math.round(sw * sample), Math.round(sh * sample));
    const photo = layer.getContext('2d');
    photo.drawImage(image, sx, sy, sw, sh, 0, 0, layer.width, layer.height);
    const pixels = photo.getImageData(0, 0, layer.width, layer.height);
    const values = p.curve;
    // Equally spaced luminance stops for archival monochrome panels.
    const lut = Uint8ClampedArray.from({ length: 256 }, (_, n) => {
      const level = (n * (values.length - 1)) / 255,
        i = Math.floor(level);
      return values[i]! + (level - i) * ((values[i + 1] ?? values[i]!) - values[i]!);
    });
    for (let i = 0; i < pixels.data.length; i += 4) {
      const luma = lut[pixels.data[i]!]!;
      pixels.data[i] = pixels.data[i + 1] = pixels.data[i + 2] = luma;
    }
    photo.putImageData(pixels, 0, 0);
    ctx.drawImage(layer, x, y, w, h);
  } else if (p.source) ctx.drawImage(image, sx, sy, sw, sh, x, y, w, h);
  else ctx.drawImage(image, x, y, w, h);

  if (overlay) {
    ctx.globalAlpha = overlay.opacity;
    ctx.fillStyle = overlay.color;
    ctx.fill();
  }
  ctx.restore();
}

export function Divider(
  ctx: Context,
  l: Layout,
  x: number,
  top: number,
  bottom: number,
  center = l.axis,
) {
  ctx.beginPath();
  ctx.moveTo(at(x, top, l, center), top);
  ctx.lineTo(at(x, bottom, l, center), bottom);
  ctx.stroke();
}

export function PanelLabel(
  ctx: Context,
  design: Design,
  l: Layout,
  index: number,
  x: number,
  y: number,
  available: number,
  direction: number,
) {
  const { fonts, palette, panels } = design;
  const h = l.tagHeight;
  const value = panels[index]!.label;
  const w = Math.min(available - h * 0.95, Math.max(h * 2.35, h * (0.49 * value.length + 0.48)));
  const gap = h * 0.27;
  const length = Math.min(h * 1.22, available - w - gap - h * 0.25);
  const anchor = x + direction * (length + gap);
  const left = direction === 0 ? x - w / 2 : direction === 1 ? anchor : anchor - w;
  ctx.save();
  ctx.lineWidth = l.stroke;
  ctx.strokeStyle = palette.accent;
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x + length * direction, y);
  ctx.stroke();
  ctx.fillStyle = palette.accent;
  ctx.fillRect(left, y - h / 2, w, h);
  lettering(
    ctx,
    value,
    fonts.label,
    palette.label,
    left + h * 0.29,
    y - h * 0.307,
    w - h * 0.58,
    h * 0.614,
  );
  ctx.restore();
}

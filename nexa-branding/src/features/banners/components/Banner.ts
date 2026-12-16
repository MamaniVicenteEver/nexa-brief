import { createCanvas, GlobalFonts, loadImage } from '@napi-rs/canvas';
import { resolve } from 'node:path';
import type { Platform } from '@/features/channels/model/types';
import { designs, formats, layouts } from '../lib/catalog';
import { printTexture } from '../lib/print';
import { PanelImage, Divider, PanelLabel, at } from './Panel';
import { Wordmark } from './Wordmark';
import { NodeTech } from './NodeTech';

const resources = resolve('public/banners/youtube');
const registered = new Set<string>();
export async function Banner(channel: string, platform: Platform) {
  const design = designs[channel];
  if (!design || design.panels.length !== 6)
    throw new Error(channel + ': expected six banner panels');
  const format = formats[platform];
  const layout = format.layout as keyof typeof layouts;
  const l = { ...layouts[layout], ...design.layouts?.[layout] };
  const { width, height } = format;
  const { panels, palette, fonts } = design;
  for (const font of Object.values(fonts)) {
    if (registered.has(font)) continue;
    if (!GlobalFonts.registerFromPath(resolve(resources, 'fonts', font), font))
      throw new Error('Missing font ' + font);
    registered.add(font);
  }
  const canvas = createCanvas(width, height);
  const ctx = canvas.getContext('2d');
  const scale = width / l.artWidth,
    halfHeight = height / scale / 2;
  ctx.fillStyle = palette.background;
  ctx.fillRect(0, 0, width, height);
  ctx.translate(0, height / 2);
  ctx.scale(scale, scale);
  ctx.imageSmoothingQuality = 'high';
  const vertical = format.layout === 'portrait',
    wide = format.layout === 'wide';
  const { artWidth: w, stripHeight: h, edges, axis } = l;
  const child = design.rough
    ? NodeTech(ctx, l, design, design.rough, halfHeight, layout)
    : undefined;
  const drawLabel = child?.label ?? PanelLabel;
  const drawDivider = child?.divider ?? Divider;
  const drawTitle = child?.wordmark ?? Wordmark;
  child?.background();
  const margin = (l.slant * h) / 2 + 20;
  const leftStrip = [-margin, ...edges.slice(0, 3)];
  const rightStrip = [...edges.slice(3), w + margin];
  const portraitStrip = [-margin, ...edges, w + margin];
  const labels: (() => void)[] = [];
  const lines: (() => void)[] = [];
  const images = new Map<string, Awaited<ReturnType<typeof loadImage>>>();
  for (const [index, panel] of panels.entries()) {
    const image =
      images.get(panel.image) ?? (await loadImage(resolve(resources, 'img', channel, panel.image)));
    images.set(panel.image, image);
    const first = index < 3,
      i = index % 3;
    const top = vertical ? (first ? -halfHeight : halfHeight - h) : -h / 2;
    const bottom = top + h;
    const center = vertical ? (top + bottom) / 2 : axis;
    const strip = vertical ? portraitStrip : first ? leftStrip : rightStrip;
    const left = strip[i]!,
      right = strip[i + 1]!;
    PanelImage(
      ctx,
      l,
      panel,
      image,
      { left, right, top, bottom, center },
      wide,
      index * 3,
      design.treatment.photoOverlay,
    );
    if (vertical) {
      if (i !== 2) lines.push(() => drawDivider(ctx, l, right, top, bottom, center));
      const tagY = first ? bottom - l.labelInset : top + l.labelInset;
      labels.push(() =>
        drawLabel(ctx, design, l, index, at(((i + 0.5) * w) / 3, tagY, l, center), tagY, w / 3, 0),
      );
    } else {
      const line = first ? right : left;
      const begin = index === 2 ? l.startCut : top - l.overhang;
      const end = index === 3 ? l.endCut : bottom + l.overhang;
      lines.push(() => drawDivider(ctx, l, line, begin, end));
      const y = panel.tagY * l.tagScale;
      const onRight = l.anchors[index] === 'right';
      const x = at(onRight ? right : left, y, l),
        space = Math.min(right - left, onRight ? x : w - x);
      labels.push(() => drawLabel(ctx, design, l, index, x, y, space, onRight ? -1 : 1));
    }
  }
  printTexture(ctx, design);
  ctx.strokeStyle = palette.accent;
  ctx.lineWidth = l.stroke;
  ctx.lineCap = 'round';
  for (const line of lines) line();
  if (vertical) {
    for (const y of [h - halfHeight, halfHeight - h]) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
  }
  drawTitle(ctx, design, l, vertical ? 0 : edges[2]!, vertical ? w : edges[3]!);
  for (const label of labels) label();
  for (let quality = 95; quality >= 45; quality -= 5) {
    const jpg = await canvas.encode('jpeg', quality);
    if (jpg.byteLength <= format.maxBytes) return new Uint8Array(jpg);
  }
  throw new Error(channel + ' / ' + platform + ': JPEG exceeds byte limit');
}

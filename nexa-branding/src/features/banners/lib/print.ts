import type { SKRSContext2D as Context } from '@napi-rs/canvas';
import type { Design } from './catalog';

// Fixed seed: successive builds of the same design have the same paper grain.
export function printTexture(ctx: Context, design: Design) {
  const { palette, treatment: t } = design;
  const { width, height } = ctx.canvas;
  const pixels = ctx.getImageData(0, 0, width, height),
    data = pixels.data;
  const background = parseHex(palette.background);
  const [red, green, blue] = background;
  const ink = parseHex(palette.ink);
  let seed = t.seed;
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  const field = new Float32Array(width * height);
  for (const [step, amount] of [
    [2, 0.3],
    [6, 0.19],
    [35, 0.17],
    [180, 0.28],
  ] as const) {
    const columns = Math.ceil(width / step) + 1;
    const grid = Float32Array.from(
      { length: columns * (Math.ceil(height / step) + 1) },
      () => random() - 0.5,
    );
    for (let y = 0; y < height; y++) {
      const v = (y % step) / step;
      for (let x = 0; x < width; x++) {
        const u = (x % step) / step,
          i = Math.floor(y / step) * columns + Math.floor(x / step);
        const a = grid[i]! * (1 - u) + grid[i + 1]! * u,
          b = grid[i + columns]! * (1 - u) + grid[i + columns + 1]! * u;
        const k = y * width + x;
        field[k] = field[k]! + ((1 - v) * a + v * b) * amount;
      }
    }
  }
  for (let k = 0; k < field.length; k++) {
    const i = k * 4,
      r = data[i]!,
      g = data[i + 1]!,
      b = data[i + 2]!;
    const paper = r === red && g === green && b === blue;
    const lum = r * 0.299 + g * 0.587 + b * 0.114;
    const noise = t.grain * ((random() - 0.5) * (paper ? 0.68 : 1.45) + field[k]! * 2.3);
    for (let j = 0; j < 3; j++) {
      const color = data[i + j]!;
      const adjusted = 128 + (lum + (color - lum) * t.saturation - 128) * t.contrast;
      data[i + j] = (paper ? color : adjusted * (1 - t.warmth) + background[j]! * t.warmth) + noise;
    }
  }
  ctx.putImageData(pixels, 0, 0);
  ctx.save();
  ctx.resetTransform();
  ctx.fillStyle = 'rgb(' + ink.join(',') + ')';
  for (let n = 0; n < (width * height) / 2900; n++) {
    ctx.globalAlpha = random() * 0.46;
    ctx.beginPath();
    ctx.arc(random() * width, random() * height, random() * 1.6, 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.restore();
}
function parseHex(value: string) {
  if (!/^#[0-9a-f]{6}$/i.test(value)) throw new Error('Invalid banner color: ' + value);
  return [
    parseInt(value.slice(1, 3), 16),
    parseInt(value.slice(3, 5), 16),
    parseInt(value.slice(5), 16),
  ] as const;
}

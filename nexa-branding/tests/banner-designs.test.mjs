import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const read = (path) => JSON.parse(readFileSync(path, 'utf8'));
const dir = 'src/features/banners/data';
const catalog = read('src/features/channels/data/channels.json');
const formats = read(join(dir, 'formats.json'));
const layouts = read(join(dir, 'layouts.json'));

for (const file of readdirSync(join(dir, 'channels')).filter((name) => name.endsWith('.json'))) {
  const channel = file.slice(0, -5);
  const design = read(join(dir, 'channels', file));
  test(channel + ' uses local assets and editable panel coordinates', () => {
    assert.ok(catalog.some((c) => c.id === channel && c.name === design.brand + design.topic));
    assert.equal(design.panels.length, 6);
    for (const font of Object.values(design.fonts))
      assert.ok(existsSync(join('public/banners/youtube/fonts', font)), font);
    for (const panel of design.panels) {
      assert.ok(existsSync(join('public/banners/youtube/img', channel, panel.image)), panel.image);
      assert.ok(panel.label && panel.zoom >= 1);
      for (const pair of [panel.position, panel.focus]) {
        assert.equal(pair.length, 2);
        assert.ok(pair.every((coord) => coord >= 0 && coord <= 1));
      }
    }
  });
  test(channel + ' keeps the wordmark inside each central crop', () => {
    for (const format of Object.values(formats)) {
      const l = { ...layouts[format.layout], ...design.layouts?.[format.layout] };
      const scale = format.width / l.artWidth;
      const crop = format.mobile || format.preview;
      const safeHeight =
        Math.min(format.height, format.preview[1], (format.width * crop[1]) / crop[0]) / scale;
      const safeWidth = Math.min(format.width, (format.height * crop[0]) / crop[1]) / scale;
      const half = format.layout === 'portrait' ? safeHeight / 2 - l.stripHeight : safeHeight / 2;
      assert.ok(l.axis - l.logoGap - l.logoHeight > -half, format.name);
      assert.ok(l.axis + l.subtitleGap + l.subtitleHeight < half, format.name);
      assert.ok(l.logoWidth < safeWidth, format.name);
      assert.ok(l.edges.every((edge, i) => edge > (l.edges[i - 1] ?? 0) && edge < l.artWidth));
    }
  });
}

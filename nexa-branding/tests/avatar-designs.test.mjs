import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';

const features = 'src/features';
const json = (path) => JSON.parse(readFileSync(join(features, path), 'utf8'));
const channels = json('channels/data/channels.json');

for (const file of readdirSync(join(features, 'avatars/data/channels'))) {
  if (!file.endsWith('.json')) continue;
  const id = file.slice(0, -5);
  test(id + ' has an approved square profile with a transparent source and localized names', () => {
    const channel = channels.find((item) => item.id === id);
    const { profile, prompt } = json('avatars/data/channels/' + file);
    assert.equal(prompt.canal, channel.name);
    assert.ok(existsSync('public' + channel.symbol));
    for (const locale of ['es', 'en', 'pt-BR']) assert.ok(profile.name[locale].trim());
    assert.match(profile.image, /^\/avatars\/[a-z0-9-]+\.png$/);
    const png = readFileSync('public' + profile.image);
    assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
    assert.equal(png.readUInt32BE(16), png.readUInt32BE(20));
    assert.ok(png.readUInt32BE(16) > 0);
  });
}

test('each catalog entry has usable profile and banner prompts', () => {
  for (const channel of channels) {
    for (const kind of ['perfil', 'banner']) {
      const output = execFileSync(
        process.execPath,
        ['scripts/visual-prompt.mjs', kind, channel.id],
        { encoding: 'utf8' },
      );
      const data = JSON.parse(output.slice(output.indexOf('\n{')));
      assert.equal(data.canal, channel.name);
      assert.ok(data.identidad && data.gesto && Object.keys(data.paleta).length >= 2);
      if (kind === 'perfil') {
        assert.ok(data.simbolo && output.includes(channel.symbol));
      } else {
        assert.equal(data.escenas.length, 6);
        for (const [label, subject] of data.escenas) assert.ok(label && subject);
      }
    }
  }
});

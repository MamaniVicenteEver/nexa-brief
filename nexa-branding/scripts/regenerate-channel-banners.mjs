import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const root = dirname(dirname(fileURLToPath(import.meta.url)));
const channels = JSON.parse(
  readFileSync(join(root, 'src/features/channels/data/channels.json'), 'utf8'),
);
const renderer = join(root, 'public/banners/youtube/render.mjs');
for (const channel of channels) {
  const topic = channel.name.startsWith('NODE') ? channel.name.slice(4) : channel.name;
  const result = spawnSync(
    process.execPath,
    [renderer, '--channel-id', channel.id, '--topic', topic],
    { stdio: 'inherit', env: process.env },
  );
  if (result.status !== 0) process.exit(result.status || 1);
}

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createBrandingServer } from '../scripts/visual-settings-server.mjs';

test('shared settings persist, validate input, reject cross-origin and concurrent updates', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'nexa-settings-'));
  const file = join(dir, 'visual.json');
  const server = createBrandingServer({
    distDir: dir,
    settingsPath: file,
    allowedChannels: new Set(['nodetech', 'nodehistory']),
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;
  const get = () => fetch(`${base}/api/visual-settings`);
  const put = (body, etag, origin = base) =>
    fetch(`${base}/api/visual-settings`, {
      method: 'PUT',
      headers: { origin, 'content-type': 'application/json', 'if-match': etag },
      body: JSON.stringify(body),
    });
  try {
    const initial = await get();
    assert.deepEqual(await initial.json(), { version: 1, channels: {} });
    const tag = initial.headers.get('etag');
    const chosen = { version: 1, channels: { nodetech: { banner: 'v4', profile: 'v2' } } };
    assert.equal((await put(chosen, tag, 'https://example.com')).status, 403);
    assert.equal(
      (await put({ version: 1, channels: { nodetech: { banner: '../bad', profile: 'v2' } } }, tag))
        .status,
      400,
    );
    const results = await Promise.all([put(chosen, tag), put(chosen, tag)]);
    assert.deepEqual(results.map((result) => result.status).sort(), [200, 409]);
    assert.deepEqual(JSON.parse(await readFile(file, 'utf8')), chosen);
    const loaded = await get();
    assert.deepEqual(await loaded.json(), chosen);
    assert.notEqual(loaded.headers.get('etag'), tag);
  } finally {
    await new Promise((resolve) => server.close(resolve));
    await rm(dir, { recursive: true, force: true });
  }
});

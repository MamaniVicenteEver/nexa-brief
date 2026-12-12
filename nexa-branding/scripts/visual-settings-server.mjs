import { createServer } from 'node:http';
import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import sirv from 'sirv';

const DEFAULTS = { version: 1, channels: {} };
const validChoice = (value) => ['default', 'v1', 'v2', 'v3', 'v4'].includes(value);
const revision = (state) => `"${createHash('sha256').update(JSON.stringify(state)).digest('hex')}"`;

export function validateSettings(input, allowedChannels) {
  if (
    !input ||
    input.version !== 1 ||
    typeof input.channels !== 'object' ||
    !input.channels ||
    Array.isArray(input.channels)
  )
    throw new Error('Configuración inválida.');
  const channels = {};
  for (const [id, choices] of Object.entries(input.channels)) {
    if (
      !allowedChannels.has(id) ||
      !choices ||
      typeof choices !== 'object' ||
      !validChoice(choices.banner) ||
      !validChoice(choices.profile)
    )
      throw new Error(`Selección inválida: ${id}`);
    channels[id] = { banner: choices.banner, profile: choices.profile };
  }
  return { version: 1, channels };
}

export function createBrandingServer({ distDir, settingsPath, allowedChannels }) {
  const staticFiles = sirv(distDir, { etag: true, dev: true });
  let writes = Promise.resolve();
  const load = async () => {
    try {
      return validateSettings(JSON.parse(await readFile(settingsPath, 'utf8')), allowedChannels);
    } catch (error) {
      if (error.code === 'ENOENT') return DEFAULTS;
      throw error;
    }
  };
  const send = (res, status, payload, headers = {}) => {
    res.writeHead(status, {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      'x-content-type-options': 'nosniff',
      ...headers,
    });
    res.end(JSON.stringify(payload));
  };
  const update = async (req, res) => {
    let origin;
    try {
      origin = new URL(req.headers.origin || '');
    } catch {
      return send(res, 403, { error: 'Origen no permitido.' });
    }
    if (!['http:', 'https:'].includes(origin.protocol) || origin.host !== req.headers.host)
      return send(res, 403, { error: 'Origen no permitido.' });
    if (
      !String(req.headers['content-type'] || '')
        .toLowerCase()
        .startsWith('application/json')
    )
      return send(res, 415, { error: 'Se requiere JSON.' });
    let raw = '';
    for await (const chunk of req) {
      raw += chunk;
      if (Buffer.byteLength(raw) > 16384)
        return send(res, 413, { error: 'Configuración demasiado grande.' });
    }
    let next;
    try {
      next = validateSettings(JSON.parse(raw), allowedChannels);
    } catch (error) {
      return send(res, 400, { error: error.message });
    }
    const previous = writes;
    let release;
    writes = new Promise((resolve) => {
      release = resolve;
    });
    await previous;
    try {
      const current = await load();
      if (req.headers['if-match'] !== revision(current))
        return send(res, 409, { error: 'La configuración cambió. Recarga antes de guardar.' });
      await mkdir(dirname(settingsPath), { recursive: true });
      const tmp = `${settingsPath}.${randomUUID()}.tmp`;
      try {
        await writeFile(tmp, `${JSON.stringify(next, null, 2)}\n`, { mode: 0o600 });
        await rename(tmp, settingsPath);
      } finally {
        await rm(tmp, { force: true });
      }
      return send(res, 200, next, { etag: revision(next) });
    } finally {
      release();
    }
  };
  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url || '/', 'http://localhost');
      if (url.pathname === '/api/visual-settings') {
        if (req.method === 'GET') {
          const state = await load();
          return send(res, 200, state, { etag: revision(state) });
        }
        if (req.method === 'PUT') return await update(req, res);
        return send(res, 405, { error: 'Método no permitido.' }, { allow: 'GET, PUT' });
      }
      return staticFiles(req, res, () => {
        res.statusCode = 404;
        res.end('Not found');
      });
    } catch (error) {
      console.error('Error de configuración visual:', error.message);
      if (!res.headersSent)
        send(res, 500, { error: 'No se pudo guardar o leer la configuración.' });
      else res.end();
    }
  });
}

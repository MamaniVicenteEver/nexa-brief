#!/usr/bin/env node
// Exporta las plantillas JSON para las plataformas configuradas, con Chrome o Chromium.
// node render.mjs                      todas las plantillas y plataformas
// node render.mjs 4                    V4 para todas las plataformas
// node render.mjs 1 3 --platform youtube
// node render.mjs --platform facebook  una plataforma para todas las plantillas
// CHROME=/ruta/al/navegador indica un ejecutable alternativo.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const dir = dirname(fileURLToPath(import.meta.url));
const readJSON = (path) => JSON.parse(readFileSync(join(dir, path), 'utf8'));
const manifest = readJSON('plantillas/index.json');
const templates = manifest.plantillas.map((path) => readJSON(join('plantillas', path)));
const platforms = readJSON('plataformas.json').platforms;
const args = process.argv.slice(2);
let page = 'index.html';
let selectedPlatform = 'all';
let channelId = '';
let topic = '';
const requested = [];
for (let i = 0; i < args.length; i += 1) {
  if (args[i] === '--page') page = args[++i];
  else if (args[i] === '--platform' || args[i] === '--plataforma') selectedPlatform = args[++i];
  else if (args[i] === '--channel-id') channelId = args[++i];
  else if (args[i] === '--topic') topic = args[++i];
  else if (args[i] === '--help') {
    console.log('Uso: node render.mjs [1 2 3 4] [--platform youtube|facebook|tiktok|bilibili|instagram|all]');
    process.exit(0);
  } else if (args[i].startsWith('-')) throw new Error(`Opción desconocida: ${args[i]}`);
  else requested.push(args[i].replace(/^v/, ''));
}
const selectedTemplates = requested.length
  ? requested.map((id) => {
      const template = templates.find((item) => item.id === `v${id}`);
      if (!template) throw new Error(`Plantilla desconocida: ${id}`);
      return template;
    })
  : templates;
const selectedPlatforms = selectedPlatform === 'all' ? platforms : platforms.filter((item) => item.id === selectedPlatform);
if (!selectedPlatforms.length) throw new Error(`Plataforma desconocida: ${selectedPlatform}`);
if ((channelId || topic) && (!/^[a-z][a-z0-9-]*$/.test(channelId) || !/^[A-Z0-9]{1,16}$/.test(topic))) throw new Error('Canal o tema inválido.');
for (const template of selectedTemplates) {
  if (!/^[a-z0-9-]+$/.test(template.channel) || !/^v\d+$/.test(template.id)) throw new Error('ID de plantilla o canal inválido.');
}

const browserCache = join(homedir(), '.cache', 'ms-playwright');
const cachedChrome = existsSync(browserCache)
  ? readdirSync(browserCache).filter((name) => /^chromium-\d+$/.test(name)).sort().reverse().map((name) => join(browserCache, name, 'chrome-linux64', 'chrome'))
  : [];
const candidates = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ...cachedChrome].filter(Boolean);
const chrome = candidates.find((path) => existsSync(path));
if (!chrome) throw new Error('No se encontró Chrome ni Chromium. Defina CHROME=/ruta/al/navegador.');

const port = 9300 + Math.floor(Math.random() * 500);
const profile = mkdtempSync(join(tmpdir(), 'nb-render-'));
const child = spawn(chrome, [
  '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', '--no-first-run',
  `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, 'about:blank',
], { stdio: 'ignore' });
let stopped = false;
const stop = () => {
  if (stopped) return;
  stopped = true;
  child.kill('SIGKILL');
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* perfil temporal */ }
};
process.on('exit', stop);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function connect() {
  for (let i = 0; i < 100; i += 1) {
    try {
      const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
      const target = targets.find((t) => t.type === 'page');
      if (target) return target.webSocketDebuggerUrl;
    } catch { /* navegador iniciando */ }
    await sleep(150);
  }
  throw new Error('Chrome no respondió.');
}
let socket;
try {
  socket = new WebSocket(await connect());
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  let id = 0;
  const pending = new Map();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.id && pending.has(message.id)) {
      const { resolve, reject } = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) reject(new Error(message.error.message)); else resolve(message.result);
    }
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const callId = ++id;
    pending.set(callId, { resolve, reject });
    socket.send(JSON.stringify({ id: callId, method, params }));
  });
  await send('Emulation.setDeviceMetricsOverride', { width: 2560, height: 1440, deviceScaleFactor: 1, mobile: false });
  mkdirSync(join(dir, 'out'), { recursive: true });
  for (const template of selectedTemplates) {
    const url = `${pathToFileURL(join(dir, page)).href}?export=1&v=${template.id.slice(1)}${topic ? `&topic=${encodeURIComponent(topic)}` : ''}`;
    const navigation = await send('Page.navigate', { url });
    if (navigation.errorText) throw new Error(`No se pudo abrir ${url}: ${navigation.errorText}`);
    let state = '';
    for (let i = 0; i < 240 && !state; i += 1) {
      await sleep(150);
      const { result } = await send('Runtime.evaluate', {
        expression: `location.href === ${JSON.stringify(url)} ? (document.documentElement.dataset.ready || document.documentElement.dataset.error || "") : ""`,
      });
      state = result.value || '';
    }
    if (state !== 'true') throw new Error(`${template.id}: no terminó de cargar: ${state || 'tiempo agotado'}`);
    if (channelId) {
      const target = join(dir, 'por-canal');
      mkdirSync(target, { recursive: true });
      await send('Runtime.evaluate', { expression: "document.documentElement.classList.remove('avatar-mode')" });
      const banner = await send('Page.captureScreenshot', { format: 'jpeg', quality: 88, clip: { x: 0, y: 0, width: 2560, height: 1440, scale: 1 } });
      writeFileSync(join(target, `${channelId}-${template.id}-banner.jpg`), Buffer.from(banner.data, 'base64'));
      await send('Runtime.evaluate', { expression: "document.documentElement.classList.add('avatar-mode')" });
      const profile = await send('Page.captureScreenshot', { format: 'jpeg', quality: 88, clip: { x: 800, y: 240, width: 960, height: 960, scale: 1 } });
      writeFileSync(join(target, `${channelId}-${template.id}-perfil.jpg`), Buffer.from(profile.data, 'base64'));
      console.log(`${channelId} · ${template.id}: portada e imagen de perfil preparadas`);
      continue;
    }
    for (const platform of selectedPlatforms) {
      await send('Runtime.evaluate', {
        expression: `document.documentElement.classList.toggle('avatar-mode', ${['tiktok', 'instagram'].includes(platform.id)})`,
      });
      for (const asset of platform.assets) {
        if (![platform.id, asset.id].every((value) => /^[a-z0-9-]+$/.test(value))) throw new Error('ID de plataforma o formato inválido.');
        const region = asset.source;
        const scale = asset.width / region.w;
        if (Math.abs(region.h * scale - asset.height) > 0.1) throw new Error(`Proporción incorrecta: ${platform.id}/${asset.id}`);
        const clip = { x: region.x, y: region.y, width: region.w, height: region.h, scale };
        const base = join(dir, 'out', `${template.channel}-${template.id}-${platform.id}-${asset.id}-${asset.width}x${asset.height}`);
        const png = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip });
        const pngBytes = Buffer.from(png.data, 'base64');
        writeFileSync(`${base}.png`, pngBytes);
        let jpgBytes;
        let quality = 92;
        for (; quality >= 30; quality -= 7) {
          const jpg = await send('Page.captureScreenshot', { format: 'jpeg', quality, captureBeyondViewport: true, clip });
          jpgBytes = Buffer.from(jpg.data, 'base64');
          if (!asset.maxJpegBytes || jpgBytes.length <= asset.maxJpegBytes) break;
        }
        if (asset.maxJpegBytes && jpgBytes.length > asset.maxJpegBytes) throw new Error(`${base}: el JPG excede ${asset.maxJpegBytes} bytes.`);
        writeFileSync(`${base}.jpg`, jpgBytes);
        console.log(`${template.id} · ${platform.name} · ${asset.label}: ${asset.width}×${asset.height}, JPG ${Math.round(jpgBytes.length / 1024)} KiB`);
        if (platform.id === 'youtube' && pngBytes.length > 6000000) console.warn(`  PNG de ${template.id} supera 6 MB; usa el JPG para YouTube.`);
      }
    }
  }
} finally {
  if (socket) socket.close();
  stop();
}

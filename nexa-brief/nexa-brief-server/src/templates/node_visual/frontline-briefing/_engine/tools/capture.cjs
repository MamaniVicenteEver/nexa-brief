// Frontline · captura de cuadros para revisión (no graba video).
// node capture.cjs <url index.html o showcase> <carpeta> <t1,t2,...> [16x9|9x16] [lado largo, 960]
// Requiere playwright (npm i playwright) y un Chromium; CHROME=<ruta> para elegir el ejecutable.
// Usa SwiftShader (sin GPU): la escena demo tarda unos 25 s en quedar lista y cada cuadro 0,2 a 1,3 s.
// playwright se busca junto a la carpeta de trabajo (npm i playwright) o junto al script.
const { chromium } = require(require.resolve('playwright', { paths: [process.cwd(), __dirname] }));
const fs = require('fs');
const [,, url, out, times, aspect = '16x9', res = '960'] = process.argv;
if (!url || !out || !times) { console.error('uso: node capture.cjs <url> <carpeta> <t1,t2,...> [16x9|9x16] [res]'); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
(async () => {
  const opts = { args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] };
  if (process.env.CHROME) opts.executablePath = process.env.CHROME;
  const b = await chromium.launch(opts);
  const [W, H] = aspect === '9x16' ? [540, 960] : [960, 540];
  const p = await b.newPage({ viewport: { width: W, height: H } });
  const logs = [];
  p.on('console', m => { if (['error', 'warning'].includes(m.type())) logs.push(`${m.type()}: ${m.text()}`); });
  p.on('pageerror', e => logs.push(`pageerror: ${e.message}`));
  const t0 = Date.now();
  await p.goto(`${url}${url.includes('?') ? '&' : '?'}paused&mute&aspect=${aspect}&res=${res}`, { waitUntil: 'load' });
  try { await p.waitForFunction('window.__promo && document.documentElement.dataset.ready === "true"', null, { timeout: 240000 }); }
  catch { console.log('sin data-ready\n' + logs.join('\n')); await b.close(); process.exit(1); }
  console.log(`listo en ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  for (const t of times.split(',').map(Number)) {
    const s = Date.now();
    await p.evaluate(t => window.__promo.seek(t), t);
    await p.locator('canvas').screenshot({ path: `${out}/${t.toFixed(2).padStart(7, '0')}.jpg`, type: 'jpeg', quality: 82 });
    process.stdout.write(`${t}:${Date.now() - s}ms `);
  }
  const miss = await p.evaluate(() => window.__promo.missingAssets?.() || []);
  const warn = await p.evaluate(() => window.__frontline?.warnings || []);
  console.log(`\nfaltan ${JSON.stringify(miss)} · avisos ${JSON.stringify(warn)}`);
  if (logs.length) console.log(logs.slice(0, 30).join('\n'));
  await b.close();
})();

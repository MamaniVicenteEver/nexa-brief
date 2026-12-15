// Runs inside the private worker's network namespace and per-job tmpfs.
import { spawn } from "node:child_process";
import { createReadStream } from "node:fs";
import { mkdir, readFile, stat, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join, resolve, sep } from "node:path";

const puppeteerRoot = new URL("../../hyperframes/node_modules/puppeteer-core/", import.meta.url);
const puppeteerManifest = JSON.parse(await readFile(new URL("package.json", puppeteerRoot), "utf8"));
const { default: puppeteer } = await import(new URL(puppeteerManifest.main, puppeteerRoot).href);

const [project, output, resolution, workerCount, chromium] = process.argv.slice(2);
const job = JSON.parse(await readFile(join(project, "_nexa_recording.json"), "utf8"));
if (job.version !== 1 || !["portrait", "landscape"].includes(resolution) ||
    (job.seconds !== null && (!Number.isFinite(job.seconds) || job.seconds <= 0 || job.seconds > 3600))) {
  throw new Error("invalid_native_project");
}
const query = new URLSearchParams({ t: "0", headless: "1" });
for (const [key, value] of Object.entries(job.query ?? {})) {
  if (!["intro", "outro", "edition", "revision"].includes(key) || typeof value !== "string" || value.length > 32) {
    throw new Error("invalid_native_query");
  }
  query.set(key, value);
}
if (job.audio && !/^_recording_audio\.(mp3|wav|ogg|m4a|aac|flac|opus)$/i.test(job.audio)) {
  throw new Error("invalid_native_audio");
}
const types = new Map(Object.entries({
  ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript",
  ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml",
  ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".png": "image/png",
  ".mp4": "video/mp4", ".webm": "video/webm", ".mp3": "audio/mpeg", ".ttf": "font/ttf",
  ".woff2": "font/woff2",
}));
const server = createServer(async (request, response) => {
  try {
    if (!["GET", "HEAD"].includes(request.method)) {
      response.writeHead(405).end();
      return;
    }
    const url = new URL(request.url, "http://127.0.0.1");
    const file = resolve(project, "." + decodeURIComponent(url.pathname));
    if (!file.startsWith(project + sep)) {
      response.writeHead(404).end();
      return;
    }
    const { size } = await stat(file);
    if (!size) {
      response.writeHead(404).end();
      return;
    }
    const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.range ?? "");
    const start = range ? Number(range[1]) : 0;
    const end = range?.[2] ? Math.min(Number(range[2]), size - 1) : size - 1;
    if (start > end) {
      response.writeHead(416, { "Content-Range": `bytes */${size}` }).end();
      return;
    }
    const headers = {
      "Content-Type": types.get(extname(file).toLowerCase()) ?? "application/octet-stream",
      "Content-Length": end - start + 1,
      "Accept-Ranges": "bytes",
      "Cache-Control": "no-store",
    };
    if (range) headers["Content-Range"] = `bytes ${start}-${end}/${size}`;
    response.writeHead(range ? 206 : 200, headers);
    if (request.method === "HEAD") response.end();
    else {
      const stream = createReadStream(file, { start, end });
      stream.on("error", () => response.destroy());
      response.on("close", () => stream.destroy());
      stream.pipe(response);
    }
  } catch {
    if (response.headersSent) response.destroy();
    else response.writeHead(404).end();
  }
});

function run(program, args, capture = false) {
  return new Promise((fulfill, reject) => {
    const child = spawn(program, args, { stdio: ["ignore", capture ? "pipe" : "ignore", "ignore"] });
    const chunks = [];
    child.stdout?.on("data", (chunk) => chunks.push(chunk));
    child.once("error", reject);
    child.once("close", (code) => code === 0 ? fulfill(Buffer.concat(chunks)) : reject(new Error("encoder_failed")));
  });
}

const report = (event) => process.stdout.write(JSON.stringify(event) + "\n");
const tmp = process.env.TMPDIR;
const frames = join(tmp, "frames");
await mkdir(frames, { mode: 0o700 });
await new Promise((done) => server.listen(0, "127.0.0.1", done));
const origin = `http://127.0.0.1:${server.address().port}`;
const capturePortrait = resolution === "portrait" || job.portrait_player === true;
const viewport = capturePortrait ? { width: 1080, height: 1920 } : { width: 1920, height: 1080 };
const workers = Math.max(1, Math.min(4, Number(workerCount) || 1));
let browser;
let duration;
let total;
try {
  browser = await puppeteer.launch({
    executablePath: chromium,
    userDataDir: join(tmp, "browser"),
    headless: "shell",
    pipe: true,
    args: ["--no-sandbox", "--disable-dev-shm-usage", "--disable-background-networking", "--disable-crash-reporter",
      "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
    env: { ...process.env, HOME: tmp, XDG_CACHE_HOME: tmp, XDG_CONFIG_HOME: tmp },
  });
  const failures = new Set();
  const open = async () => {
    const page = await browser.newPage();
    page.on("request", (request) => {
      const address = new URL(request.url());
      const allowed = address.origin === origin || ["data:", "blob:"].includes(address.protocol);
      if (!allowed) failures.add("nonlocal_asset");
      void (allowed ? request.continue() : request.abort()).catch(() => {});
    });
    page.on("response", (response) => {
      if (response.status() >= 400 && /\.(js|mjs|css|ttf|woff2?|jpe?g|png|mp4|webm|mp3)(?:\?|$)/i.test(response.url())) {
        failures.add("missing_asset");
      }
    });
    page.on("pageerror", () => failures.add("player_error"));
    await page.setViewport(viewport);
    await page.setRequestInterception(true);
    await page.goto(`${origin}/index.html?${query}`, { waitUntil: "load" });
    await page.waitForFunction(() => window.__promo?.scenes?.().length > 0, { timeout: 60000 });
    await page.evaluate(() => document.fonts.ready.then(() => true));
    if (failures.size) throw new Error([...failures][0]);
    return page;
  };
  const first = await open();
  const info = await first.evaluate(() => ({
    end: window.__promo.scenes().at(-1).t1,
    intro: window.__promo.introDuration ?? 0,
    outro: window.__promo.outroDuration ?? 0,
  }));
  duration = Math.min(info.end, job.seconds ?? info.end);
  if (!Number.isFinite(duration) || duration <= 0 || duration > 3600 ||
      (info.intro > 0) !== (query.get("intro") === "1") ||
      (info.outro > 0) !== (query.get("outro") === "1")) throw new Error("invalid_native_timeline");
  total = Math.round(duration * 30);
  const pages = [first];
  for (let i = 1; i < workers; i++) pages.push(await open());
  let done = 0;
  let milestone = 0;
  await Promise.all(pages.map(async (page, index) => {
    for (let frame = index; frame < total; frame += pages.length) {
      await page.evaluate((t) => window.__promo.seek(t), frame / 30);
      const pixels = await page.screenshot({ type: "jpeg", quality: 92 });
      await writeFile(join(frames, `${String(frame).padStart(6, "0")}.jpg`), pixels);
      if (failures.size) throw new Error([...failures][0]);
      const progress = Math.floor(++done * 4 / total) * 20;
      if (progress > milestone) {
        milestone = progress;
        report({ event: "progress", progress });
      }
    }
  }));
  const filter = resolution === "landscape" && capturePortrait
    ? "scale=-2:1080,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p"
    : "setsar=1,format=yuv420p";
  const args = ["-v", "error", "-y", "-framerate", "30", "-i", join(frames, "%06d.jpg")];
  if (job.audio) {
    args.push("-i", join(project, job.audio), "-map", "0:v", "-map", "1:a", "-c:a", "aac",
      "-b:a", "128k", "-af", `adelay=${Math.round(info.intro * 1000)}:all=1,apad`);
  } else {
    args.push("-an");
  }
  await browser.close();
  browser = null;
  await run("ffmpeg", [...args, "-t", String(duration), "-vf", filter, "-c:v", "libx264", "-preset",
    "veryfast", "-crf", "23", "-maxrate", "6M", "-bufsize", "12M", "-threads", "4",
    "-movflags", "+faststart", output]);
  const probe = await run("ffprobe", ["-v", "error", "-show_entries", "format=duration,size", "-of", "json", output], true);
  const format = JSON.parse(probe).format;
  report({ event: "result", payload: { duration_seconds: Number(format.duration), size_bytes: Number(format.size) } });
} finally {
  if (browser) await browser.close();
  server.close();
}

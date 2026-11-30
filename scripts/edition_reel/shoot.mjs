// The reel's dailies shooter: one A4 contact sheet and one phone strip per real day.
//
// Offline by construction: every non-loopback request is served from the warmed picture
// cache or aborted. No image fetch, no URL in a log; failures carry a hash only.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { execFileSync, spawn } from 'node:child_process';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const args = new Map();
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) args.set(argv[i].replace(/^--/, ''), argv[i + 1]);
const required = ['bundles', 'out', 'cache', 'tree', 'days', 'port'];
for (const name of required) if (!args.has(name)) throw new Error(`--${name} is required`);
const bundles = resolve(args.get('bundles'));
const out = resolve(args.get('out'));
const cache = resolve(args.get('cache'));
const tree = resolve(args.get('tree'));
const days = args.get('days').split(',').filter(Boolean);
const frames = (args.get('frames') ?? 'a4,phone').split(',').filter(Boolean);
const port = Number(args.get('port'));
const allowMissing = args.has('allow-missing-pictures');
mkdirSync(out, { recursive: true });

const playwright = await import(pathToFileURL(resolve(tree, 'frontend/node_modules/playwright/index.mjs')).href);
const base = `http://127.0.0.1:${port}`;
const pidFile = resolve(out, 'server.pid');
const child = spawn('npm', ['run', 'dev', '--', '--host', '127.0.0.1', '--port', String(port), '--strictPort'], {
  cwd: resolve(tree, 'frontend'),
  env: { ...process.env, CURATED_FIXTURE_DIR: bundles, WEB_PORT: String(port) },
  stdio: 'ignore',
  detached: true,
});
// The pid travels with the output so a crashed shooter can be cleaned up by its owner.
writeFileSync(pidFile, `${child.pid}\n`);
// npm spawns vite; killing only npm leaves a stale server on the slot's port.
const killTree = (pid) => {
  try {
    for (const line of execFileSync('pgrep', ['-P', String(pid)], { encoding: 'utf8' }).split('\n')) {
      const childPid = Number(line.trim());
      if (childPid) killTree(childPid);
    }
    process.kill(pid, 'SIGKILL');
  } catch { /* already gone */ }
};
const kill = () => {
  try {
    const pid = Number(readFileSync(pidFile, 'utf8').trim()) || child.pid;
    // npm and vite share this process group; killing the group leaves no orphan on the port.
    try { process.kill(-pid, 'SIGKILL'); } catch { killTree(pid); }
  } catch {
    killTree(child.pid);
  }
  rmSync(pidFile, { force: true });
};

const hash = (url) => createHash('sha256').update(url).digest('hex');
const cacheFile = (id) => {
  const name = readdirSync(cache).find((entry) => entry.startsWith(`${id}.`));
  return name ? resolve(cache, name) : null;
};
const contentType = (path) => ({
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp',
  gif: 'image/gif', avif: 'image/avif', svg: 'image/svg+xml',
}[path.split('.').pop()?.toLowerCase()] ?? 'application/octet-stream');

try {
  const token = resolve(bundles, '..').split('/').pop();
  let served = false;
  for (let attempt = 0; attempt < 120; attempt += 1) {
    try {
      const response = await fetch(`${base}/dev/curated/review`);
      if (response.ok && (await response.text()).includes(token)) { served = true; break; }
    } catch { /* not listening yet */ }
    await new Promise((done) => setTimeout(done, 500));
  }
  if (!served) throw new Error(`the review station on ${base} did not serve ${token}`);

  const browser = await playwright.chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 2560, height: 1400 }, deviceScaleFactor: 1 });
    const manifest = [];
    const external = new Set();
    await page.route('**/*', async (route) => {
      const url = new URL(route.request().url());
      if (!['http:', 'https:'].includes(url.protocol) ||
          url.hostname === '127.0.0.1' || url.hostname === 'localhost') return route.continue();
      const id = hash(url.href);
      const file = cacheFile(id);
      if (!file) { external.add(id.slice(0, 16)); return route.abort(); }
      return route.fulfill({ path: file, contentType: contentType(file) });
    });

    for (const day of days) {
      const bundle = JSON.parse(readFileSync(resolve(bundles, `${day}.json`), 'utf8'));
      for (const frame of frames) {
        const entry = bundle.frames.find((candidate) => candidate.frame.frame_id === frame);
        if (!entry || !entry.plan) {
          manifest.push({ day, frame, refusal: entry?.refusal ?? 'no frame', pages: 0, shot: 0 });
          continue;
        }
        const width = entry.frame.width_px;
        const height = entry.frame.height_px;
        const columns = frame === 'phone' ? entry.plan.pages.length : 3;
        const gap = frame === 'phone' ? 12 : 24;
        const pad = 24;
        const rows = Math.ceil(entry.plan.pages.length / columns);
        const gridWidth = columns * width + Math.max(0, columns - 1) * gap + 2 * pad;
        const gridHeight = rows * height + Math.max(0, rows - 1) * gap + 2 * pad;
        await page.setViewportSize({
          width: Math.max(2560, gridWidth), height: Math.max(1400, gridHeight),
        });
        const response = await page.goto(`${base}/dev/curated?fixture=${day}-${frame}`, {
          waitUntil: 'domcontentloaded',
        });
        if (!response?.ok()) throw new Error(`no page plan ${day}-${frame} (${response?.status()})`);
        await page.evaluate(() => document.fonts.ready);
        // The page view recalculates its scale on resize, so a plain inline override
        // is lost to Svelte. An !important stylesheet is the one authority here.
        await page.addStyleTag({ content: `
          .curated-viewport { position: static !important; inset: auto !important;
            width: auto !important; height: auto !important; overflow: visible !important;
            padding: ${pad}px !important; background: #f2f2f0 !important;
            transform: none !important; }
          .curated-pages { display: grid !important;
            grid-template-columns: repeat(${columns}, ${width}px) !important;
            gap: ${gap}px !important; transform: none !important;
            width: auto !important; height: auto !important; }
        ` });
        await page.waitForSelector('.curated-page');
        await page.evaluate(() => Promise.all([...document.images].filter((image) => !image.complete)
          .map((image) => new Promise((done) => { image.onload = done; image.onerror = done; }))));
        // Paint-ready, not a sleep: positioned text is the last primitive the reader draws.
        // A bounded wait fails loudly if the reader stops painting; a fixed 350 ms let
        // sub-0.1% pixel diffs through between runs (BL-1's first-render finding).
        await page.waitForFunction(
          () => document.fonts.status === 'loaded'
            && document.querySelectorAll("[data-primitive='text']").length > 0,
          null,
          { timeout: 15_000 },
        );
        await page.evaluate(
          () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))),
        );
        const state = await page.evaluate(() => ({
          pages: document.querySelectorAll('.curated-page').length,
          printed: [...document.images].filter((image) => image.complete && image.naturalWidth > 0).length,
          broken: [...document.images].filter((image) => image.complete && image.naturalWidth === 0).length,
        }));
        // `complete` can be true before a lazy image has decoded or painted; a
        // screenshot taken on that race prints a framed white box (day-28 p4).
        // Wait for decode on every image, including the ones outside the viewport.
        await page.evaluate(() => Promise.all([...document.images].map((image) =>
          image.decode ? image.decode().catch(() => {}) : Promise.resolve())));
        const expected = entry.plan.pages.length;
        if (state.pages !== expected) throw new Error(`${day} ${frame}: ${state.pages}/${expected} pages in the DOM`);
        const target = resolve(out, `${day}-${frame}.png`);
        await page.locator('.curated-viewport').screenshot({ path: target });
        const data = readFileSync(target);
        manifest.push({
          day, frame, pages: expected, shot: state.pages,
          pictures: { printed: state.printed, broken: state.broken },
          png_sha256: createHash('sha256').update(data).digest('hex'),
          png_bytes: statSync(target).size,
          grid: { columns, width, gap },
          refusal: null,
        });
        console.log(`${day} ${frame}: ${state.pages}/${expected} pages, ${state.printed} pictures, ` +
          `${Math.round(statSync(target).size / 1024)} KB`);
      }
    }
    writeFileSync(resolve(out, 'shoot-manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
    writeFileSync(resolve(out, 'shoot-failures.json'), JSON.stringify([...external].sort(), null, 2) + '\n');
    await browser.close();
    if (external.size) {
      console.error(`[offline] ${external.size} uncached image request(s): ${[...external].slice(0, 8).join(', ')}`);
      if (!allowMissing) throw new Error('offline reel needs reel-warm first; --allow-missing-pictures to shoot anyway');
    }
  } catch (error) {
    kill();
    throw error;
  }
} finally {
  kill();
}

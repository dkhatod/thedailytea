// One page of one night, at native scale, through the reader's own renderer.
//
// The one-page half of `scripts/page_png.py`: it spawns the dev server on a bundle directory,
// draws `/dev/curated?fixture=<day>-<frame>`, and saves each requested `.curated-page` element as
// `<out>/page-NN.png` at the frame's own pixels (a4 794×1123, phone 390×844, deviceScaleFactor 1).
// Offline by construction: the picture router `pictures.mjs` serves every non-loopback image from
// the warmed cache, and an uncached one is counted and named, never silently drawn empty.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { execFileSync, spawn } from 'node:child_process';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

import { routePictures } from './pictures.mjs';

const args = new Map();
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) args.set(argv[i].replace(/^--/, ''), argv[i + 1]);
const required = ['bundles', 'out', 'cache', 'tree', 'day', 'frame', 'port'];
for (const name of required) if (!args.has(name)) throw new Error(`--${name} is required`);
const bundles = resolve(args.get('bundles'));
const out = resolve(args.get('out'));
const cache = resolve(args.get('cache'));
const tree = resolve(args.get('tree'));
const day = args.get('day');
const frame = args.get('frame');
const asked = (args.get('pages') ?? '').split(',').filter(Boolean).map(Number);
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
    try { process.kill(-pid, 'SIGKILL'); } catch { killTree(pid); }
  } catch {
    killTree(child.pid);
  }
  rmSync(pidFile, { force: true });
};

// Images count as settled whether they loaded or failed: a broken picture is a fact to report,
// not a reason to wait out the timeout.
const settle = (node) => Promise.all([...node.querySelectorAll('img')]
  .filter((image) => !image.complete)
  .map((image) => new Promise((done) => { image.onload = done; image.onerror = done; })));

let result = { frame, pages: [] };
try {
  // Readiness is the station answering at all; the plan route's own status below says whether
  // the fixture this run wrote is the one the server reads.
  let served = false;
  for (let attempt = 0; attempt < 120; attempt += 1) {
    try {
      const response = await fetch(`${base}/dev/curated/review`);
      if (response.ok) { served = true; break; }
    } catch { /* not listening yet */ }
    await new Promise((done) => setTimeout(done, 500));
  }
  if (!served) throw new Error(`the dev server on ${base} did not answer (tree ${tree})`);

  const browser = await playwright.chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1400, height: 1200 }, deviceScaleFactor: 1 });
    const external = await routePictures(page, cache);
    const response = await page.goto(`${base}/dev/curated?fixture=${day}-${frame}`, {
      waitUntil: 'domcontentloaded',
    });
    if (!response?.ok()) throw new Error(`no page plan ${day}-${frame} (${response?.status()})`);
    await page.evaluate(() => document.fonts.ready);
    // The one page per row: the view scales the sheet to fit the window, and a page's own
    // pixels are what a lane crops. The override is the one authority (a Svelte style beats
    // an inline one, measured in `shoot.mjs`).
    await page.addStyleTag({ content: `
      .curated-dev { position: static !important; inset: auto !important; overflow: visible !important; }
      .curated-viewport { position: static !important; inset: auto !important; width: auto !important;
        height: auto !important; overflow: visible !important; display: block !important; }
      .curated-pages { display: block !important; transform: none !important;
        width: auto !important; height: auto !important; }
    ` });
    await page.waitForSelector('.curated-page');
    // Every page the plan holds, not the first one: the reader mounts page by page, and a
    // partial DOM draws the wrong sheet for the page a lane asked for (measured here: an
    // offset of one on the phone). `main[data-pages]` is the count the route states.
    await page.waitForFunction(
      () => {
        const main = document.querySelector('main[data-pages]');
        return Boolean(main)
          && document.querySelectorAll('.curated-page').length === Number(main.dataset.pages);
      },
      null,
      { timeout: 15_000 },
    );
    // Paint-ready, not a sleep: positioned text is the last primitive the reader draws.
    await page.waitForFunction(
      () => document.fonts.status === 'loaded'
        && document.querySelectorAll("[data-primitive='text']").length > 0,
      null,
      { timeout: 15_000 },
    );
    const drawn = await page.locator('.curated-page').evaluateAll(
      (nodes) => nodes.map((node) => Number(node.getAttribute('data-page'))),
    );
    const pages = asked.length ? asked.filter((n) => drawn.includes(n)) : drawn;
    if (!pages.length) {
      throw new Error(`${day}-${frame} has no page in ${asked.join(',')} (it draws ${drawn.join(',')})`);
    }
    for (const n of pages) {
      // `data-page` is the plan's own page number (`Page.svelte:66`), so `--pages 21` means page
      // 21 on the paper and never "the 21st element": a lane names a page, not an offset.
      const element = page.locator(`.curated-page[data-page="${n}"]`);
      await element.scrollIntoViewIfNeeded();
      await element.evaluate(settle);
      const state = await element.evaluate((node) => {
        const images = [...node.querySelectorAll('img')];
        return {
          printed: images.filter((image) => image.complete && image.naturalWidth > 0).length,
          broken: images.filter((image) => image.complete && image.naturalWidth === 0).length,
          pictures: images.length,
          // A picture that did not draw is named by its alt (the page's own words) and by the
          // hash of its address: the URL never reaches a log, and the frame is never silent.
          missing: images
            .filter((image) => image.complete && image.naturalWidth === 0)
            .map((image) => ({ alt: (image.alt || '').trim(), src: image.currentSrc || image.src })),
        };
      });
      const path = resolve(out, `page-${String(n).padStart(2, '0')}.png`);
      await element.screenshot({ path });
      const missing = state.missing.map((one) => ({
        name: one.alt || null,
        hash: createHash('sha256').update(one.src).digest('hex').slice(0, 16),
      }));
      delete state.missing;
      result.pages.push({ n, path, ...state, missing });
    }
    await page.evaluate(
      () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))),
    );
    // The browser also asks for pictures on pages this run did not shoot: count them for the
    // report, but a page's own `broken` list is what says its frame is empty.
    result.uncached = external.size;
  } finally {
    await browser.close();
  }
} catch (error) {
  result = { ...result, error: String(error?.message ?? error) };
} finally {
  kill();
}
console.log(JSON.stringify(result));
const broken = result.pages.reduce((sum, one) => sum + one.broken, 0);
process.exit(result.error || (broken && !allowMissing) ? 1 : 0);

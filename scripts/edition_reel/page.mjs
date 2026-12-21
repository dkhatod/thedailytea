// One page of one night, at native scale, through the reader's own renderer.
//
// The one-page half of `scripts/page_png.py`: it spawns the dev server on a bundle directory,
// draws `/dev/curated?fixture=<day>-<frame>`, and saves each requested `.curated-page` element as
// `<out>/page-NN.png` at the frame's own pixels (a4 794×1123, phone 390×844, deviceScaleFactor 1).
// Offline by construction: the picture router `pictures.mjs` serves every non-loopback image from
// the warmed cache, and an uncached one is counted and named, never silently drawn empty.
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { execFileSync, spawn } from 'node:child_process';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

import { pictureTally, routePictures } from './pictures.mjs';

const args = new Map();
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) args.set(argv[i].replace(/^--/, ''), argv[i + 1]);
const required = ['bundles', 'out', 'cache', 'tree', 'day', 'frame', 'port'];
for (const name of required) if (!args.has(name)) throw new Error(`--${name} is required`);
const bundles = resolve(args.get('bundles'));
const out = resolve(args.get('out'));
const cache = resolve(args.get('cache'));
const tree = resolve(args.get('tree'));

// The derived picture store a plan's matte offers point into (`/cutouts/<digest>.webp`):
// `DERIVED_PICTURE_DIR` if the caller states it, else the tree's own disposable cache.
const derivedCutouts = () =>
  resolve(process.env.DERIVED_PICTURE_DIR ?? resolve(tree, '.cache/derived-pictures'), 'cutouts');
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

// Paint-ready, not a sleep. One self-contained function, because `locator.evaluate` ships the
// function's source alone: a helper beside it in this module would not exist in the page.
//
// The reader declares its cuts with `font-display: block` (a printed page never shows a fallback
// face), so **a face that has not loaded is invisible type**: a fresh compose can screenshot
// every rule and mark of a page and none of its words (NR1g reproduced it three times; FD1's
// baseline caught one on 2 Dec). `document.fonts.ready` alone is a one-shot promise and misses a
// face whose load starts after it resolved, so this waits until every family a text node is set in
// answers `document.fonts.check(...)`, no face is still loading, every picture is decoded (an
// `<img>`, or a CSS background on a span: a ground picture and a numeral fill), and two animation
// frames have committed the layout that arrived with them.
const settle = async (node) => {
  const ready = [];
  const decoded = new WeakSet();
  const failedImages = new Set();
  const failedBackgrounds = new Set();
  const noteImage = (image) => {
    const src = image.currentSrc || image.src || '';
    if (src) failedImages.add(src);
  };
  for (let attempt = 0; attempt < 240; attempt += 1) {
    const fontsLoading = document.fonts.status !== 'loaded'
      || [...document.fonts].some((face) => face.status === 'loading');
    const unloaded = [...node.querySelectorAll('*')].some((element) => {
      if (!element.textContent || !element.textContent.trim()) return false;
      const style = getComputedStyle(element);
      return !document.fonts.check(`${style.fontSize} ${style.fontFamily}`);
    });
    const pendingImages = [];
    for (const image of node.querySelectorAll('img')) {
      if (decoded.has(image)) continue;
      if (!image.complete) { pendingImages.push(image); continue; }
      if (image.naturalWidth === 0) { decoded.add(image); noteImage(image); continue; }
      try {
        await image.decode();
      } catch {
        noteImage(image);
      }
      if (image.naturalWidth === 0) noteImage(image);
      decoded.add(image);
    }
    const BACKGROUND = /url\((?:"|')?(.*?)(?:"|')?\)/g;
    const urls = new Set();
    for (const element of node.querySelectorAll('*')) {
      for (const match of getComputedStyle(element).backgroundImage.matchAll(BACKGROUND)) {
        if (match[1] && !match[1].startsWith('data:')) urls.add(match[1]);
      }
    }
    const pending = [...urls].filter((url) => !ready.includes(url));
    if (!fontsLoading && !unloaded && !pendingImages.length && !pending.length) break;
    await Promise.all(pending.map((url) => new Promise((done) => {
      const probe = new Image();
      let settled = false;
      let started = false;
      const mark = () => {
        if (settled) return;
        settled = true;
        ready.push(url);
        done();
      };
      const finish = () => {
        if (started) return;
        started = true;
        if (probe.naturalWidth > 0) {
          probe.decode().then(mark, () => { failedBackgrounds.add(url); mark(); });
        } else {
          failedBackgrounds.add(url);
          mark();
        }
      };
      probe.onload = finish;
      probe.onerror = () => {
        started = true;
        failedBackgrounds.add(url);
        mark();
      };
      probe.src = url;
      if (probe.complete) finish();
    })));
    await new Promise((done) => requestAnimationFrame(done));
  }
  for (const image of node.querySelectorAll('img')) {
    if (!image.complete || image.naturalWidth === 0) noteImage(image);
  }
  await document.fonts.ready;
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  return { images: [...failedImages], backgrounds: [...failedBackgrounds] };
};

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
    const external = new Set();
    const served = new Set();
    const failedUrls = new Set();
    // why: a broken img is removed by the reader before settle sees it, so capture the error event · page-png-picture-fetch-1-pass2
    await page.addInitScript(() => {
      window.__pictureFailures = [];
      window.addEventListener('error', (event) => {
        const target = event.target;
        if (target && target.tagName === 'IMG') {
          const src = target.currentSrc || target.src;
          if (src) window.__pictureFailures.push(src);
        }
      }, true);
    });
    // The matte offers a plan carries are served from the derived store beside the tree, so a
    // shot draws the cut-out the plan states (see `pictures.mjs`; the reader's own route is a
    // named gap). A tree with no store simply has no plate to serve.
    await routePictures(page, cache, external, served, derivedCutouts());
    const bundle = JSON.parse(readFileSync(resolve(bundles, `${day}.json`), 'utf8'));
    const framePlan = bundle.frames.find((candidate) => candidate.frame.frame_id === frame);
    const plan = framePlan?.plan ?? { pages: [] };
    const response = await page.goto(`${base}/dev/curated?fixture=${day}-${frame}`, {
      waitUntil: 'domcontentloaded',
    });
    if (!response?.ok()) throw new Error(`no page plan ${day}-${frame} (${response?.status()})`);
    await page.waitForSelector('main[data-hydrated="true"]', { timeout: 15_000 });
    await page.evaluate(
      () => new Promise((done) => document.fonts.ready.then(() => done())),
    );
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
    const settlePage = async (n) => {
      const report = await page.locator(`.curated-page[data-page="${n}"]`).evaluate(settle);
      for (const url of report?.images ?? []) failedUrls.add(url);
      for (const url of report?.backgrounds ?? []) failedUrls.add(url);
    };
    for (const n of pages) {
      // `data-page` is the plan's own page number (`Page.svelte:66`), so `--pages 21` means page
      // 21 on the paper and never "the 21st element": a lane names a page, not an offset.
      const element = page.locator(`.curated-page[data-page="${n}"]`);
      await element.scrollIntoViewIfNeeded();
      // The page's own settle: fonts, pictures, backgrounds, then two frames (see `settle`).
      await settlePage(n);
      const path = resolve(out, `page-${String(n).padStart(2, '0')}.png`);
      // A stable frame, not a single grab. A cold page can serve a stale tile whose type was
      // never rasterised ("rules drawn, no words": NR1g's defect and FD1's first baseline), and
      // the first grab is also what forces the compositor to paint this region. So: paint, settle,
      // grab; grab again; if the two differ the page was still moving, so settle and grab once
      // more and keep the frame that repeated. Three is the ceiling: a fourth grab of a moving
      // page is a page that never settles, and that is worth a red, not a loop.
      await element.screenshot();
      let previous = null;
      for (let attempt = 0; attempt < 3; attempt += 1) {
        await settlePage(n);
        const frame = await element.screenshot({ path });
        if (previous && previous.equals(frame)) break;
        previous = frame;
      }
      for (const url of await page.evaluate(() => window.__pictureFailures ?? [])) {
        failedUrls.add(url);
      }
      // why: served bytes that fail to decode are broken, not drawn · page-png-picture-fetch-1-pass2
      result.pages.push({
        n,
        path,
        ...pictureTally(plan, n, served, external, failedUrls),
        // G23b: a picture whose file did not arrive draws a stated plate; the shot counts them,
        // so a page of quiet plates is a fact in the report, not an empty frame nobody sees.
        missingFrames: await page
          .locator(`.curated-page[data-page="${n}"] [data-missing='true']`)
          .count(),
      });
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

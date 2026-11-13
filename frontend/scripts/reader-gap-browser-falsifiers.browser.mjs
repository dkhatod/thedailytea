/*
 * Opt-in end-to-end falsifiers for the real reader audit.
 *
 * Run: CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
 *        node --test frontend/scripts/reader-gap-browser-falsifiers.browser.mjs
 *
 * This starts its own development reader and proxy, creates a temporary synthetic plan, invokes
 * the real audit CLI, then removes everything it created. The audit pins the plan bytes; its
 * historical mode does NOT bind the renderer like --snapshot. It records a moved tree rather than
 * asserting the run was current. These tests exercise the actual browser observation path, not
 * just assessPage. They must not be interpreted as a quality verdict on a real edition.
 */
import assert from 'node:assert/strict';
import { spawn, execFile } from 'node:child_process';
import { createServer } from 'node:http';
import { createServer as createPortServer } from 'node:net';
import { mkdtemp, mkdir, rm, unlink, writeFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { chromium } from 'playwright';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { after, before, test } from 'node:test';

const exec = promisify(execFile);
const frontend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const repo = path.dirname(frontend);
const grid = { columns: 2, span: 12, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 };
const fixture = {
  schema: 1, title: 'Audit falsifier', label: 'Audit falsifier',
  geometry: { format: 'a4', page_w: 793.7, page_h: 1122.52, content_w: 657.64,
    content_h: 880.96, line_px: 22.5, font_px: 15 },
  pages: [{ number: 1, role: 'reading', item: 'story-a', opens: true, head_px: 45,
    masthead_rows: 0, reserve_px: 130, used_px: 300, grid,
    regions: [
      { item: 'story-a', role: 'opening', continued: false, blocks: { title: 'The first story',
        source: 'First source', body: [{ kind: 'paragraph', block: 0, text: 'The first story has its own words.' }] } },
      { item: 'story-b', role: 'opening', continued: false, blocks: { title: 'The second story',
        source: 'Second source', body: [{ kind: 'paragraph', block: 0, text: 'The second story has different words.' }] } }
    ] }]
};

let temp, child, proxy, origin, planFile, witnessFile, witnessName, mutation = '', blockFonts = false;
async function freePort() {
  const server = createPortServer();
  await new Promise((resolve, reject) => server.once('error', reject).listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise((resolve) => server.close(resolve));
  return port;
}
async function untilReady(url) {
  const end = Date.now() + 30_000;
  while (Date.now() < end) {
    if (child.exitCode !== null) throw new Error('isolated reader exited before it was ready');
    try { if ((await fetch(url)).ok) return; } catch { /* wait for the spawned reader */ }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error('isolated reader did not become ready');
}

before(async () => {
  temp = await mkdtemp(path.join(tmpdir(), 'reader-falsifier-'));
  planFile = path.join(temp, 'fixture-a4.json');
  await writeFile(planFile, JSON.stringify(fixture));
  witnessName = `test-witness-${randomUUID()}`;
  const fixtures = path.join(repo, 'harness-local', 'plan-reader');
  await mkdir(fixtures, { recursive: true });
  witnessFile = path.join(fixtures, `${witnessName}-a4.json`);
  await writeFile(witnessFile, JSON.stringify(fixture), { flag: 'wx' });
  const vitePort = await freePort();
  child = spawn(process.execPath, [path.join(frontend, 'node_modules/vite/bin/vite.js'),
    '--host', '127.0.0.1', '--port', String(vitePort), '--strictPort'],
  { cwd: frontend, stdio: 'ignore', env: { ...process.env, NODE_ENV: 'development' } });
  await untilReady(`http://127.0.0.1:${vitePort}/workbench/plan`);
  proxy = createServer(async (request, response) => {
    try {
      const target = new URL(request.url, `http://127.0.0.1:${vitePort}`);
      if (blockFonts && /\.woff2?(?:$|\?)/i.test(target.pathname + target.search)) {
        response.writeHead(404); response.end(); return;
      }
      const upstream = await fetch(target, { headers: { accept: request.headers.accept ?? '*/*', 'accept-encoding': 'identity' } });
      const headers = Object.fromEntries(upstream.headers);
      delete headers['content-length'];
      delete headers['content-encoding'];
      if (target.pathname === '/workbench/plan' && mutation) {
        const html = await upstream.text();
        response.writeHead(upstream.status, headers);
        response.end(html.replace('</head>', `<style data-audit-falsifier>${mutation}</style></head>`));
      } else {
        response.writeHead(upstream.status, headers);
        response.end(Buffer.from(await upstream.arrayBuffer()));
      }
    } catch (error) { response.writeHead(502); response.end(String(error)); }
  });
  await new Promise((resolve, reject) => proxy.once('error', reject).listen(0, '127.0.0.1', resolve));
  origin = `http://127.0.0.1:${proxy.address().port}`;
});

after(async () => {
  if (proxy) await new Promise((resolve) => proxy.close(resolve));
  if (child && child.exitCode === null) {
    child.kill('SIGTERM');
    await new Promise((resolve) => { child.once('exit', resolve); setTimeout(resolve, 3000).unref(); });
  }
  if (witnessFile) await unlink(witnessFile).catch(() => {});
  if (temp) await rm(temp, { recursive: true, force: true });
});

async function audit(css = '') {
  mutation = css;
  let stdout;
  try {
    ({ stdout } = await exec(process.execPath, [path.join(frontend, 'scripts/reader-gap-check.mjs'),
      planFile, 'a4', 'estimate', origin, '--historical'], { cwd: repo, timeout: 120_000, maxBuffer: 10_000_000 }));
  } catch (error) {
    // 1 is a real finding, 2 is an explicitly incomplete historical run. A crash or invalid
    // report is not a test pass: JSON.parse and the assertions below expose it.
    if (![1, 2].includes(error.code) || !error.stdout) throw error;
    stdout = error.stdout;
  }
  const result = JSON.parse(stdout);
  assert.equal(result.header.plan_sha256.length, 64, 'the report names its pinned plan');
  assert.equal(result.pages.length, 1, 'the real reader drew the supplied one-page plan');
  assert.equal(result.provenance.measured_through.moved?.head, null, 'HEAD did not move during this run');
  assert.deepEqual(result.provenance.measured_through.moved?.modules, [], 'the renderer files did not move during this run');
  return result.pages[0];
}

async function witnessCollision(css) {
  mutation = css;
  const browser = await chromium.launch({ headless: true,
    ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}) });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(`${origin}/workbench/plan?snapshot=${witnessName}&shape=a4`, { waitUntil: 'networkidle' });
    await page.locator('article[data-page="A1"] [data-item="story-b:1"] .story-headline').waitFor();
    await page.evaluate(() => document.fonts.ready);
    return await page.evaluate(() => {
      const a = document.querySelector('article[data-page="A1"] [data-item="story-a:0"] .story-headline');
      const b = document.querySelector('article[data-page="A1"] [data-item="story-b:1"] .story-headline');
      const ra = a.getBoundingClientRect(); const rb = b.getBoundingClientRect();
      const region = b.closest('[data-item]'); const regionBox = region.getBoundingClientRect();
      const body = region.querySelector('.story-body'); const bodyBox = body.getBoundingClientRect();
      const range = document.createRange(); range.selectNodeContents(body);
      const text = range.getBoundingClientRect();
      return { transform: getComputedStyle(b).transform, x: Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left),
        y: Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top),
        region_overflow: rb.bottom - regionBox.bottom, headline_height: rb.height,
        clipping: getComputedStyle(body).overflow, text_below_clip: text.bottom - bodyBox.bottom,
        body_region_overflow: text.bottom - regionBox.bottom,
        fonts_failed: [...document.fonts].filter((face) => face.status === 'error').length };
    });
  } finally { await browser.close(); }
}

// Deliberately separate the clean control and the mutation: a check that cannot pass a clean page
// is not proved by failing a broken one. A baseline issue leaves these red rather than hiding it.
test('the real audit can observe a clean shared page without inventing overlap', { timeout: 180_000 }, async () => {
  // Warm the isolated dev server's first transform and independently check the unmutated layout.
  // Do not retry an incomplete audit: a moving page is not a clean measurement.
  const witness = await witnessCollision('');
  assert.ok(witness.x <= 1 || witness.y <= 1, `the clean headlines are separate: ${JSON.stringify(witness)}`);
  const page = await audit();
  assert.notEqual(page.mechanical, 'incomplete', JSON.stringify(page));
  assert.ok(!page.failures.some((finding) => finding.code === 'reader.text-overlap'), JSON.stringify(page.failures));
});

test('the real audit catches a headline that is forced over its sibling inside the sheet', { timeout: 180_000 }, async () => {
  const css = 'article[data-page="A1"] [data-item="story-b:1"] .story-headline { transform: translateY(-180px) !important; }';
  const witness = await witnessCollision(css);
  assert.notEqual(witness.transform, 'none', 'the falsifier was actually applied');
  assert.ok(witness.x > 1 && witness.y > 1, `headlines really intersect: ${JSON.stringify(witness)}`);
  const page = await audit(css);
  assert.equal(page.mechanical, 'fail', JSON.stringify(page));
  assert.ok(page.failures.some((finding) => finding.code === 'reader.text-overlap'), JSON.stringify(page.failures));
});

test('the real audit catches a headline beyond its placement but inside the sheet', { timeout: 180_000 }, async () => {
  const css = 'article[data-page="A1"] [data-item="story-b:1"] .story-headline { transform: translateY(120px) !important; }';
  const witness = await witnessCollision(css);
  assert.ok(witness.region_overflow > 1, `the headline actually leaves its placement: ${JSON.stringify(witness)}`);
  const page = await audit(css);
  assert.equal(page.mechanical, 'fail', JSON.stringify(page));
  assert.ok(page.failures.some((finding) => finding.code === 'reader.region-overflow'), JSON.stringify(page.failures));
});

test('a wrapping oversized opening cannot silently overflow its planned placement', { timeout: 180_000 }, async () => {
  const css = 'article[data-page="A1"] [data-item="story-b:1"] .story-headline { font-size: 110px !important; }';
  const witness = await witnessCollision(css);
  assert.ok(witness.region_overflow > 1, `the enlarged headline actually leaves its allocation: ${JSON.stringify(witness)}`);
  const page = await audit(css);
  assert.equal(page.mechanical, 'fail', JSON.stringify(page));
  assert.ok(page.failures.some((finding) => finding.code === 'reader.region-overflow'), JSON.stringify(page.failures));
});

test('enlarged body text cannot silently escape the placement', { timeout: 180_000 }, async () => {
  const css = 'article[data-page="A1"] [data-item="story-b:1"] .story-body { font-size: 65px !important; line-height: 1.2 !important; }';
  const witness = await witnessCollision(css);
  assert.ok(witness.body_region_overflow > 1, `the enlarged body actually leaves its allocation: ${JSON.stringify(witness)}`);
  const page = await audit(css);
  assert.equal(page.mechanical, 'fail', JSON.stringify(page));
  assert.ok(page.failures.some((finding) => finding.code === 'reader.region-overflow'), JSON.stringify(page.failures));
});

test('a sheet hidden from the browser is incomplete, never a pass', { timeout: 180_000 }, async () => {
  const page = await audit('article[data-page="A1"] { display: none !important; }');
  assert.equal(page.mechanical, 'incomplete', JSON.stringify(page));
  assert.ok(page.note, 'the unobserved page names why it could not be measured');
});

test('a reader whose fonts failed must not be passed as measured', { timeout: 180_000 }, async () => {
  blockFonts = true;
  try {
    const witness = await witnessCollision('');
    assert.ok(witness.fonts_failed > 0, `the fixture actually failed to load a font: ${JSON.stringify(witness)}`);
    const page = await audit('');
    assert.notEqual(page.mechanical, 'pass', `failed fonts must not pass: ${JSON.stringify(page)}`);
    assert.ok(page.unmeasured.some((row) => row.code === 'reader.font-not-loaded'), JSON.stringify(page));
  } finally { blockFonts = false; }
});

test('the real audit must not pass text clipped by an inner ancestor', { timeout: 180_000 }, async () => {
  const css = 'article[data-page="A1"] [data-item="story-b:1"] .story-body { max-height: 4px !important; overflow: hidden !important; }';
  const witness = await witnessCollision(css);
  assert.equal(witness.clipping, 'hidden', 'the clipping ancestor was actually applied');
  assert.ok(witness.text_below_clip > 1, `text actually crosses the clipping edge: ${JSON.stringify(witness)}`);
  const page = await audit(css);
  assert.notEqual(page.mechanical, 'pass', `clipped text must not pass: ${JSON.stringify(page)}`);
});

/* Opt-in real-reader regressions. Run from repo root:
 * CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
 *   node --test frontend/scripts/reader-edition-truth.browser.mjs
 * This uses a synthetic, uniquely named temporary plan in the dev route. It starts its own Vite
 * instance. No slice output is overwritten; the temporary plan is always removed. The optional
 * COMPOSITION_REVIEW_PLAN input enables tests on caller-supplied mixed-day plan bytes.
 */
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { createServer as createImageServer } from 'node:http';
import { mkdir, readFile, unlink, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { after, before, test } from 'node:test';
import { chromium } from 'playwright';

const frontend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const repo = path.dirname(frontend);
const dir = path.join(repo, 'harness-local/plan-reader');
const grid = { columns: 2, span: 12, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 };
const geometry = { format: 'a4', page_w: 793.7, page_h: 1122.52, content_w: 657.64,
  content_h: 880.96, line_px: 22.5, font_px: 15 };
const region = (item, title, text, continued = false) => ({ item, role: continued ? 'continuation' : 'opening',
  continued, blocks: { title, source: `${item} source`, body: [{ kind: 'paragraph', block: continued ? 1 : 0, text }] } });
const base = { schema: 1, title: 'Reader truth fixture', geometry, held: [], pages: [
  { number: 1, role: 'front', item: 'alpha', opens: true, grid, head_px: 45, masthead_rows: 8,
    regions: [region('alpha', 'Alpha opening', 'Alpha starts here.')] },
  { number: 2, role: 'reading', item: 'alpha', grid, head_px: 45, masthead_rows: 0,
    regions: [region('alpha', '', 'Alpha continues here.', true), region('beta', 'Beta opening', 'Beta starts here.')] },
  { number: 3, role: 'index', item: 'alpha', grid, regions: [], index: {
    inside: [{ title: 'Alpha opening', page: 1 }, { title: 'Beta opening', page: 2 }],
    held: [{ title: 'Held story', page: null, reason: { code: 'held.length' } }] } },
  { number: 4, role: 'close', item: 'alpha', grid, regions: [],
    counts: { edition_pages: 4, blocks: 3, held: 1 },
    briefs: [{ item: 'held', title: 'Held story', summary: 'A source-backed summary.',
      url: 'https://example.test/held', source: 'Held source' }] }
] };

let child, browser, origin, imageServer, imageOrigin;
const files = new Set();
async function port() {
  const server = createServer();
  await new Promise((resolve, reject) => server.once('error', reject).listen(0, '127.0.0.1', resolve));
  const value = server.address().port;
  await new Promise((resolve) => server.close(resolve));
  return value;
}
before(async () => {
  await mkdir(dir, { recursive: true });
  imageServer = createImageServer((request, response) => {
    if (request.url === '/portrait.svg') {
      response.writeHead(200, { 'content-type': 'image/svg+xml' });
      response.end('<svg xmlns="http://www.w3.org/2000/svg" width="80" height="240"><rect width="80" height="240" fill="steelblue"/></svg>');
    } else { response.writeHead(404); response.end(); }
  });
  await new Promise((resolve, reject) => imageServer.once('error', reject).listen(0, '127.0.0.1', resolve));
  imageOrigin = `http://127.0.0.1:${imageServer.address().port}`;
  const p = await port(); origin = `http://127.0.0.1:${p}`;
  child = spawn(process.execPath, [path.join(frontend, 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1',
    '--port', String(p), '--strictPort'], { cwd: frontend, stdio: 'ignore', env: { ...process.env, NODE_ENV: 'development' } });
  const end = Date.now() + 30_000;
  while (Date.now() < end) {
    if (child.exitCode !== null) throw new Error('test reader exited before ready');
    try { if ((await fetch(`${origin}/workbench/plan`)).ok) break; } catch { /* wait */ }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  browser = await chromium.launch({ headless: true,
    ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}) });
});
after(async () => {
  await browser?.close();
  if (imageServer) await new Promise((resolve) => imageServer.close(resolve));
  if (child && child.exitCode === null) {
    child.kill('SIGTERM');
    await new Promise((resolve) => { child.once('exit', resolve); setTimeout(resolve, 3000).unref(); });
  }
  await Promise.all([...files].map((file) => unlink(file).catch(() => {})));
});
async function open(plan) {
  const name = `truth-${randomUUID()}`;
  const file = path.join(dir, `${name}-a4.json`);
  await writeFile(file, JSON.stringify(plan), { flag: 'wx' }); files.add(file);
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(`${origin}/workbench/plan?snapshot=${name}&shape=a4`, { waitUntil: 'networkidle' });
  assert.ok((await page.locator('body').textContent()).includes(name), 'the route selected the intended plan');
  await page.locator('article[data-page="A4"]').waitFor({ state: 'attached' });
  return page;
}
async function indexMismatches(page, titles = ['Alpha opening', 'Beta opening']) {
  const indexSheet = page.locator('article[data-page]').filter({ has: page.locator('[data-index-rows]') });
  const label = await indexSheet.getAttribute('data-page');
  assert.ok(label, 'the index sheet has a folio');
  await page.getByRole('button', { name: new RegExp(`^${label}(, current page)?$`) }).click();
  await indexSheet.waitFor({ state: 'visible' });
  const index = await indexSheet.locator('[data-index-rows]').innerText();
  const mismatch = [];
  for (const title of titles) {
    const headings = page.locator('article[data-page] .story-headline').filter({ hasText: title });
    assert.equal(await headings.count(), 1, `exactly one opening headline for ${title}`);
    const pageLabel = await headings.first().evaluate((node) => node.closest('article[data-page]')?.getAttribute('data-page'));
    const safeTitle = title.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const number = new RegExp(`(\\d+)\\s+${safeTitle}`).exec(index)?.[1];
    if (number !== pageLabel?.slice(1)) mismatch.push({ title, listed: number ?? null, opening: pageLabel });
  }
  return mismatch;
}

test('the real index lists each shared-page opening on the sheet that actually opens it', { timeout: 90_000 }, async () => {
  const page = await open(base);
  try {
    assert.deepEqual(await indexMismatches(page), []);
    const index = await page.locator('article[data-page="A3"] [data-index-rows]').innerText();
    assert.match(index, /not in this edition\s+Held story/i);
    assert.doesNotMatch(index, /\d+\s+Held story/);
  } finally { await page.close(); }
});

test('the supplied mixed-day plan indexes the actual reader openings',
  { timeout: 90_000, skip: !process.env.COMPOSITION_REVIEW_PLAN && 'set COMPOSITION_REVIEW_PLAN to a pinned mixed-day plan' }, async () => {
    const plan = JSON.parse(await readFile(process.env.COMPOSITION_REVIEW_PLAN, 'utf8'));
    const page = await open(plan);
    try {
      assert.deepEqual(await indexMismatches(page, [
        'Ferry timetable returns to the winter sheet', 'Lamp replacement reaches the east pier',
        'Council meeting moved to the school hall', 'Six places open before seven'
      ]), []);
    } finally { await page.close(); }
  });

test('the supplied mixed-day close states the actual number of drawn sheets',
  { timeout: 90_000, skip: !process.env.COMPOSITION_REVIEW_PLAN && 'set COMPOSITION_REVIEW_PLAN to a pinned mixed-day plan' }, async () => {
    const plan = JSON.parse(await readFile(process.env.COMPOSITION_REVIEW_PLAN, 'utf8'));
    const close = plan.pages.find((entry) => entry.role === 'close');
    assert.ok(close, 'the plan has a close page');
    const page = await open(plan);
    try {
      const actual = await page.locator('article[data-page]').count();
      const label = `A${close.number}`;
      await page.getByRole('button', { name: new RegExp(`^${label}(, current page)?$`) }).click();
      const sheet = page.locator(`article[data-page="${label}"]`);
      await sheet.waitFor({ state: 'visible' });
      const text = await sheet.innerText();
      assert.match(text, new RegExp(`\\b${actual} pages\\b`, 'i'), 'the reader close must state the drawn sheet count');
    } finally { await page.close(); }
  });

test('the index comparison detects a deliberately wrong folio', { timeout: 90_000 }, async () => {
  const broken = structuredClone(base); broken.pages[2].index.inside[1].page = 3;
  const page = await open(broken);
  try { assert.deepEqual(await indexMismatches(page), [{ title: 'Beta opening', listed: '3', opening: 'A2' }]); }
  finally { await page.close(); }
});

test('after a sheet is inserted, the index follows the new opening sheet', { timeout: 90_000 }, async () => {
  const shifted = structuredClone(base);
  shifted.pages.splice(1, 0, { number: 2, role: 'reading', item: 'alpha', grid, regions: [region('alpha', '', 'Alpha extra continuation.', true)] });
  for (let i = 2; i < shifted.pages.length; i += 1) shifted.pages[i].number += 1;
  shifted.pages[3].index.inside[1].page = 3;
  shifted.pages[4].counts.edition_pages = 5;
  const page = await open(shifted);
  try { assert.deepEqual(await indexMismatches(page), []); }
  finally { await page.close(); }
});

test('the real close states the supplied counts and its held-story door has the source URL', { timeout: 90_000 }, async () => {
  const page = await open(base);
  try {
    await page.getByRole('button', { name: /^A4(?:, current page)?$/ }).click();
    const close = page.locator('article[data-page="A4"]');
    const text = await close.innerText();
    assert.match(text, /4 pages/i); assert.match(text, /3 source blocks/i); assert.match(text, /1 held/i);
    const link = close.locator('[data-door-link]');
    assert.equal(await link.count(), 1);
    assert.equal(await link.getAttribute('href'), 'https://example.test/held');
    assert.match(await link.innerText(), /Held story/);
    await page.context().route('https://example.test/held', (route) => route.fulfill({ status: 200, body: 'Held destination' }));
    // rel=noopener can detach the opener relationship; listen at the browser context, not page.
    const [popup] = await Promise.all([page.context().waitForEvent('page'), link.click()]);
    await popup.waitForLoadState('domcontentloaded');
    assert.equal(popup.url(), 'https://example.test/held');
    assert.match(await popup.locator('body').innerText(), /Held destination/);
    await popup.close();
  } finally { await page.close(); }
});


test('a real portrait loads with its supplied alt and its visible pixels are measured separately from its box', { timeout: 90_000 }, async () => {
  const withImage = structuredClone(base);
  withImage.pages[1].regions[1].blocks.body.push({ kind: 'image', block: 1,
    url: `${imageOrigin}/portrait.svg`, alt: 'A portrait fixture', width_px: 300, height_px: 100 });
  const page = await open(withImage);
  try {
    await page.getByRole('button', { name: /^A2/ }).click();
    const image = page.locator('article[data-page="A2"] img[alt="A portrait fixture"]');
    await image.scrollIntoViewIfNeeded();
    const fact = await image.evaluate(async (img) => {
      await img.decode();
      const rect = img.getBoundingClientRect();
      const scale = Math.min(rect.width / img.naturalWidth, rect.height / img.naturalHeight);
      return { width: rect.width, height: rect.height, naturalWidth: img.naturalWidth,
        naturalHeight: img.naturalHeight, fit: getComputedStyle(img).objectFit,
        containedWidth: img.naturalWidth * scale, containedHeight: img.naturalHeight * scale };
    });
    assert.equal(fact.naturalWidth, 80); assert.equal(fact.naturalHeight, 240);
    assert.ok(fact.width > 0 && fact.height > 0, JSON.stringify(fact));
    assert.ok(fact.containedWidth > 0 && fact.containedHeight > 0, JSON.stringify(fact));
    // Element width alone is not proof of image-pixel width. If the reader contains a portrait in
    // a wider box, record the calculated letterbox instead of asserting that the photo fills it.
    if (fact.fit === 'contain' && fact.width / fact.height > fact.naturalWidth / fact.naturalHeight) {
      assert.ok(fact.containedWidth < fact.width, JSON.stringify(fact));
    }
  } finally { await page.close(); }
});

test('a broken picture never counts as a successfully loaded source image', { timeout: 90_000 }, async () => {
  const broken = structuredClone(base);
  broken.pages[1].regions[1].blocks.body.push({ kind: 'image', block: 1,
    url: `${imageOrigin}/missing.svg`, alt: 'A missing portrait', width_px: 300, height_px: 100 });
  const page = await open(broken);
  try {
    await page.getByRole('button', { name: /^A2/ }).click();
    const sheet = page.locator('article[data-page="A2"]');
    await sheet.locator('[role="img"][aria-label="A missing portrait"]').waitFor({ state: 'attached' });
    assert.equal(await sheet.locator('img[alt="A missing portrait"]').count(), 0);
  } finally { await page.close(); }
});

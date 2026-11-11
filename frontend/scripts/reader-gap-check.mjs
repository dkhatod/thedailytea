#!/usr/bin/env node
/** Browser evidence for gaps in a pinned plan drawn by the real development reader. */
import { readFile, writeFile, mkdir, unlink } from 'node:fs/promises';
import { createHash, randomBytes } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { assessPage } from './reader-gap-core.mjs';
import { startReaderSnapshot } from './reader-audit-snapshot.mjs';

const [input, shape, pass, origin, mode, reference, ...extraArgs] = process.argv.slice(2);
if (!input || !['a4', 'phone'].includes(shape) || !['estimate', 'measured'].includes(pass) || !origin ||
    !(['--historical', '--reference', '--snapshot'].includes(mode)) || (mode === '--reference' ? !reference : Boolean(reference)) || extraArgs.length ||
    (mode === '--snapshot' && origin !== 'private')) {
  console.error('Usage: node scripts/reader-gap-check.mjs PLAN.json <a4|phone> <estimate|measured> (private --snapshot | local-origin --historical | local-origin --reference PLAN.json)');
  process.exit(2);
}
const host = mode === '--snapshot' ? null : new URL(origin);
if (host && !['localhost', '127.0.0.1', '[::1]'].includes(host.hostname)) {
  console.error('Only a local development reader may be inspected.');
  process.exit(2);
}
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const extra = path.join(root, 'harness-local', 'plan-reader');
const name = `audit-${randomBytes(12).toString('hex')}`;
const pinned = path.join(extra, `${name}-${shape}.json`);
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
let browser;
let snapshot;
let created = false;
try {
  const revision = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim();
  const dirty = Boolean(execFileSync('git', ['status', '--porcelain'], { cwd: root, encoding: 'utf8' }).trim());
  const bytes = await readFile(input);
  const plan = JSON.parse(bytes.toString());
  if (!Array.isArray(plan.pages) || !plan.pages.length) throw new Error('plan has no pages');
  if (plan.geometry?.format && plan.geometry.format !== shape) throw new Error('shape does not match the plan');
  if (mode === '--reference') {
    const referenceDigest = digest(await readFile(reference));
    const match = digest(bytes) === referenceDigest;
    console.log(JSON.stringify({
      overall: match ? 'incomplete' : 'stale',
      header: { revision, working_tree_dirty: dirty, plan_sha256: digest(bytes), reference_plan_sha256: referenceDigest,
        material_sha256: plan.material_sha256 ?? null, shape, pass, pass_source: 'caller-supplied, not independently verified' },
      provenance: { plan: match ? 'match' : 'mismatch', reference: 'caller-selected, currentness unverified', renderer: 'unverified' },
      pages: [],
      note: match ? 'The plan matches the selected reference, but the reader renderer is not bound. No current-build findings were produced.' :
        'The plan differs from the selected reference. No current-build findings were produced.'
    }, null, 2));
    process.exit(2);
  }
  if (mode === '--snapshot') {
    snapshot = await startReaderSnapshot(path.join(root, 'frontend'), bytes, shape);
  } else {
    await mkdir(extra, { recursive: true });
    await writeFile(pinned, bytes, { flag: 'wx', mode: 0o400 });
    created = true;
  }
  const url = new URL('/workbench/plan', snapshot?.origin ?? host);
  url.searchParams.set('snapshot', snapshot?.name ?? name);
  url.searchParams.set('shape', shape);
  browser = await chromium.launch({ headless: true, ...(process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {}) });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const response = await page.goto(url.href, { waitUntil: 'domcontentloaded' });
  if (!response?.ok()) throw new Error(`reader HTTP ${response?.status() ?? 'no response'}`);
  const fixtureName = snapshot?.name ?? name;
  if (!(await page.locator('body').textContent())?.includes(fixtureName)) throw new Error('reader did not load the pinned fixture');
  await page.locator('article[data-page]').first().waitFor({ state: 'attached', timeout: 15000 });
  await page.evaluate(() => document.fonts.ready);
  const pageLabel = (index) => `${String.fromCharCode(65 + Math.floor(index / 26) % 26)}${index % 26 + 1}`;
  const assessments = [];
  for (let i = 0; i < plan.pages.length; i++) {
    const planned = plan.pages[i];
    const label = pageLabel(i);
    const sheet = page.locator(`article[data-page="${label}"]`);
    if (!await sheet.count()) {
      assessments.push({ page: i + 1, mechanical: 'incomplete', failures: [], editorial: [], note: 'No reader sheet was found.' });
      continue;
    }
    const tab = page.getByRole('button', { name: new RegExp(`^${label}(, current page)?$`) });
    if (await tab.count()) await tab.first().click();
    try {
      await sheet.waitFor({ state: 'visible', timeout: 5000 });
      await page.waitForFunction((key) => {
        const node = document.querySelector(`article[data-page="${key}"]`);
        return node && !node.classList.contains('is-off');
      }, label, { timeout: 5000 });
      await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const observation = await sheet.evaluate((element) => {
        const box = element.getBoundingClientRect();
        const grid = element.querySelector(':scope > .grid');
        const body = element.querySelectorAll('[data-item] .story-body');
        if (!grid || box.height === 0) return null;
        const gridRect = grid.getBoundingClientRect();
        const style = getComputedStyle(grid);
        const cols = style.gridTemplateColumns.split(/\s+/).filter(Boolean).length;
        const scale = box.height / parseFloat(getComputedStyle(element).height);
        const lines = Array.from({ length: cols }, () => new Set());
        let over = 0;
        for (const section of body) {
          const walker = document.createTreeWalker(section, NodeFilter.SHOW_TEXT);
          while (walker.nextNode()) {
            const node = walker.currentNode;
            if (!node.textContent?.trim()) continue;
            const range = document.createRange(); range.selectNodeContents(node);
            for (const rect of range.getClientRects()) {
              if (!rect.width || !rect.height) continue;
              over = Math.max(over, (rect.bottom - box.bottom) / scale, (rect.right - box.right) / scale);
              if (rect.top >= box.bottom || rect.bottom <= box.top || rect.left >= box.right || rect.right <= box.left) continue;
              const col = Math.max(0, Math.min(cols - 1, Math.floor((rect.left - gridRect.left) / (gridRect.width / cols))));
              lines[col].add(Math.round((rect.top - box.top) / scale));
            }
          }
        }
        return { drawnColumns: cols, columnLines: lines.map((line) => line.size), overflowPx: Math.max(0, over) };
      });
      if (!observation) throw new Error('Sheet has no measurable grid');
      const next = plan.pages[i + 1];
      const continuedOnNextPage = Boolean(next && next.item === planned.item && (next.regions ?? []).some((r) => (r.blocks?.body ?? []).length));
      assessments.push({ ...assessPage({ page: i + 1, plannedColumns: planned.grid?.columns ?? null, ...observation, continuedOnNextPage }),
        planned: { role: planned.role ?? null, used_px: planned.used_px ?? null, break_code: planned.reason?.code ?? null } });
    } catch (error) {
      assessments.push({ page: i + 1, mechanical: 'incomplete', failures: [], editorial: [], note: `Page could not be measured: ${error instanceof Error ? error.message.split('\n')[0] : String(error)}` });
    }
  }
  const planPath = snapshot ? path.join(snapshot.temp, 'harness-local', 'plan-reader', `${snapshot.name}-${shape}.json`) : pinned;
  if (digest(await readFile(planPath)) !== digest(bytes)) throw new Error('pinned plan changed during the run');
  if (snapshot && !await snapshot.verify()) throw new Error('private renderer snapshot changed during the run');
  const finalRevision = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim();
  if (!snapshot && revision !== finalRevision) throw new Error('Git revision changed during the run');
  const result = {
    // This first check cannot yet prove that a whole edition is good.
    overall: `${snapshot ? 'snapshot' : 'historical'}-${assessments.some((row) => row.mechanical === 'fail') ? 'fail' : 'incomplete'}`,
    header: { revision, final_revision: finalRevision, working_tree_dirty: dirty, plan_sha256: digest(bytes), material_sha256: plan.material_sha256 ?? null, shape, pass,
      pass_source: 'caller-supplied, not independently verified', renderer_snapshot_sha256: snapshot?.fingerprint ?? null,
      browser_version: browser.version(), node_version: process.version },
    provenance: { plan: snapshot ? 'caller-supplied-input' : 'historical-input',
      renderer: snapshot ? 'private-source-and-dependencies' : 'unverified', current_build_claim: false },
    scope: snapshot ? 'private reader snapshot; input currentness, external resources and browser executable are not bound' :
      'historical plan observed in an unbound development reader; not evidence about the current build or historical renderer',
    pages: assessments,
    not_checked: ['complete reading order and continuity', 'missing or duplicated text', 'all block accounting', 'image clipping', 'editorial quality', 'input currentness', 'external resources', 'browser executable binding', 'renderer revision binding']
  };
  console.log(JSON.stringify(result, null, 2));
  process.exitCode = result.overall.endsWith('-fail') ? 1 : 2;
} catch (error) {
  console.error(`Reader gap check incomplete: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 2;
} finally {
  await browser?.close();
  await snapshot?.close();
  if (created) await unlink(pinned).catch(() => {});
}

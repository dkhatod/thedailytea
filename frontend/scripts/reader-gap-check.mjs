#!/usr/bin/env node
/**
 * Browser evidence for a pinned plan drawn by the real development reader.
 *
 * Two halves, and the split is the point. `reader-gap-plan.mjs` checks five mechanical invariants
 * and can fail the run; `reader-gap-editorial.mjs` writes a page-level report for a person and can
 * never fail it. A finding names its unit and its scope — "page 6 of mixed-day a4" — and a page
 * the run could not see is `incomplete`, never a pass.
 */
import { readFile, writeFile, mkdir, unlink } from 'node:fs/promises';
import { createHash, randomBytes } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { assessPage } from './reader-gap-core.mjs';
import { checkPlan } from './reader-gap-plan.mjs';
import { editorialReport } from './reader-gap-editorial.mjs';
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

/**
 * What to call the plan in a finding.
 *
 * A slice plan is `out/<snapshot>/plan-<shape>.json`, so the snapshot is its directory. The
 * reader's own exports are `plan-reader/<name>-<shape>.json`, so the snapshot is its file name.
 * Either way the finding says `page 6 of mixed-day a4`, never `a page`.
 */
function planScopeName(file) {
  const base = path.basename(file).replace(/\.json$/, '');
  const shaped = new RegExp(`^(.*?)-?(${shape})$`).exec(base);
  if (/^plan-/.test(base)) return path.basename(path.dirname(file));
  return shaped?.[1] || base;
}

/**
 * One verdict for one run. A finding is a failure; a check this run could not take is
 * `incomplete`, and only a run that saw everything it asked for is `mechanical-clear`. Nothing is
 * ever `pass`: a clear mechanical half says what it checked, not that the paper is good.
 */
function verdictOf(mechanical, unmeasured = [], failedPages = false) {
  if (mechanical.findings.length || failedPages) return 'fail';
  const blind = unmeasured.length > 0 || mechanical.notes.some((note) => /unmeasured|unstated/.test(note.code));
  return blind ? 'incomplete' : 'mechanical-clear';
}

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const extra = path.join(root, 'harness-local', 'plan-reader');
const name = `audit-${randomBytes(12).toString('hex')}`;
const pinned = path.join(extra, `${name}-${shape}.json`);
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
const scopeName = planScopeName(input);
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

  /**
   * The plan half. It runs without a browser, so a reference run — the only run with two plans in
   * hand — can compare free space even though it draws nothing.
   */
  const referencePlan = reference ? JSON.parse((await readFile(reference)).toString()) : null;
  const referenceName = reference ? planScopeName(reference) : null;

  if (mode === '--reference') {
    const referenceDigest = digest(await readFile(reference));
    const match = digest(bytes) === referenceDigest;
    const mechanical = checkPlan(plan, { name: scopeName, shape, reference: referencePlan, referenceName });
    const result = {
      overall: match ? 'incomplete' : 'stale',
      header: { revision, working_tree_dirty: dirty, plan_sha256: digest(bytes), reference_plan_sha256: referenceDigest,
        material_sha256: plan.material_sha256 ?? null, shape, pass, pass_source: 'caller-supplied, not independently verified' },
      provenance: { plan: match ? 'match' : 'mismatch', reference: 'caller-selected, currentness unverified', renderer: 'unverified' },
      mechanical: { ...mechanical, unmeasured_pages: [], verdict: verdictOf(mechanical) },
      editorial: editorialReport(plan, { name: scopeName, shape }),
      pages: [],
      note: match ? 'The plan matches the selected reference, but the reader renderer is not bound. No current-build findings were produced.' :
        'The plan differs from the selected reference. No current-build findings were produced.'
    };
    console.log(JSON.stringify(result, null, 2));
    // One meaning per code: 1 is a mechanical finding, in every mode. The provenance verdict is
    // still `stale` or `incomplete`; a plan can be broken and currentness unproven at once.
    process.exit(mechanical.findings.length ? 1 : 2);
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
  /** Every sheet the reader drew, by its own label. The second opinion on the plan's page count. */
  const drawn = await page.locator('article[data-page]').evaluateAll((nodes) =>
    nodes.map((node) => node.getAttribute('data-page')).filter(Boolean));
  const assessments = [];
  for (let i = 0; i < plan.pages.length; i++) {
    const planned = plan.pages[i];
    const label = pageLabel(i);
    const sheet = page.locator(`article[data-page="${label}"]`);
    if (!await sheet.count()) {
      assessments.push({ page: i + 1, mechanical: 'incomplete', failures: [], editorial: [], heads: null, missing: true, note: 'No reader sheet was found.' });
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
        // The sheet's own extent, in the same untransformed CSS pixels as every rect below: the
        // audit reads it as the page's edge, so a line the sheet cuts is not a line the reader saw.
        const sheet = getComputedStyle(element);
        const size = { width: parseFloat(sheet.width), height: parseFloat(sheet.height) };
        const bounds = Number.isFinite(size.width) && Number.isFinite(size.height) ? size : null;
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
        // The line boxes of one element's own text, in the sheet's own pixels. Element boxes are
        // not enough: a grid item that overflows its row keeps its own small box and paints its
        // text over the next row, which is exactly the collision this run has to see. A text
        // rect is the *glyph* box, which overhangs its line on display type (a 45px headline in
        // 1.04 leading reports 62px), so each rect is recentred on the element's own line height:
        // a line of type occupies its leading, and that is what a reader sees crowded.
        const lineRects = (node, origin) => {
          const own = [...node.childNodes].filter((child) => child.nodeType === 3 && child.textContent.trim());
          const leading = parseFloat(getComputedStyle(node).lineHeight);
          const rects = [];
          for (const text of own) {
            const range = document.createRange();
            range.selectNodeContents(text);
            for (const rect of range.getClientRects()) {
              if (rect.width < 0.5 || rect.height < 0.5) continue;
              // All four numbers below are in the same space: `leading` is a CSS length on the
              // untransformed sheet, so it is scaled exactly as the rect is.
              const scaled = Number.isFinite(leading) && leading > 0 ? leading * scale : rect.height;
              const height = Math.min(scaled, rect.height);
              const middle = (rect.top + rect.bottom) / 2;
              const half = height / 2;
              rects.push([(rect.left - origin.left) / scale, (middle - half - origin.top) / scale,
                (rect.right - origin.left) / scale, (middle + half - origin.top) / scale]
                .map((n) => Math.round(n * 10) / 10));
            }
          }
          return rects;
        };
        // What every placement was given, and the lowest line box printed inside it. The ink is
        // the visible text, not `scrollHeight`: a legitimate overhang must not be called a fault.
        const rowPx = parseFloat(style.gridTemplateRows.split(/\s+/)[0]);
        const regions = Array.from(grid.querySelectorAll(':scope > [data-item]')).map((node) => {
          const own = node.getBoundingClientRect();
          const span = Number(/span (\d+)/.exec(getComputedStyle(node).gridRow)?.[1] ?? 0);
          let deepest = 0;
          for (const child of [node, ...node.querySelectorAll('*')]) {
            for (const rect of lineRects(child, own)) deepest = Math.max(deepest, rect[3]);
          }
          return { item: node.dataset.item ?? null, role: node.dataset.role ?? null,
            row: getComputedStyle(node).gridRow, row_px: rowPx,
            allocated_px: span > 0 ? Math.round(span * rowPx * 10) / 10 : null,
            ink_px: Math.round(deepest * 10) / 10 };
        });
        // Every element on the sheet that owns printed words, with the ancestors that are also on
        // this list, so the findings can tell containment from collision.
        const owners = Array.from(element.querySelectorAll('*')).filter((node) => {
          const computed = getComputedStyle(node);
          if (computed.display === 'none' || computed.visibility === 'hidden') return false;
          return [...node.childNodes].some((child) => child.nodeType === 3 && child.textContent.trim());
        });
        const at = new Map(owners.map((node, index) => [node, index]));
        const entries = owners.map((node) => {
          const ancestors = [];
          for (let parent = node.parentElement; parent; parent = parent.parentElement) {
            if (at.has(parent)) ancestors.push(at.get(parent));
          }
          return { text: node.textContent.trim(), tag: node.tagName.toLowerCase(),
            cls: (node.className || '').toString(), ancestors, rects: lineRects(node, box) };
        }).filter((entry) => entry.rects.length);
        // The heads the page actually draws, one per placement: the only evidence that a page's
        // identity reached the paper rather than stopping in the plan.
        const heads = Array.from(element.querySelectorAll('[data-item]'))
          .map((node) => node.querySelector('.story-headline')?.textContent?.trim() ?? '')
          .filter(Boolean);
        return { drawnColumns: cols, columnLines: lines.map((line) => line.size), overflowPx: Math.max(0, over),
          heads, regions, entries, bounds };
      });
      if (!observation) throw new Error('Sheet has no measurable grid');
      const next = plan.pages[i + 1];
      const continuedOnNextPage = Boolean(next && next.item === planned.item && (next.regions ?? []).some((r) => (r.blocks?.body ?? []).length));
      assessments.push({ ...assessPage({ page: i + 1, plannedColumns: planned.grid?.columns ?? null, ...observation, continuedOnNextPage }),
        heads: observation.heads,
        regions: observation.regions,
        // The page edge the audit compared every rect with, in the sheet's own pixels.
        sheet: observation.bounds,
        planned: { role: planned.role ?? null, used_px: planned.used_px ?? null, break_code: planned.reason?.code ?? null } });
    } catch (error) {
      assessments.push({ page: i + 1, mechanical: 'incomplete', failures: [], editorial: [], heads: null,
        note: `Page could not be measured: ${error instanceof Error ? error.message.split('\n')[0] : String(error)}` });
    }
  }
  const planPath = snapshot ? path.join(snapshot.temp, 'harness-local', 'plan-reader', `${snapshot.name}-${shape}.json`) : pinned;
  if (digest(await readFile(planPath)) !== digest(bytes)) throw new Error('pinned plan changed during the run');
  if (snapshot && !await snapshot.verify()) throw new Error('private renderer snapshot changed during the run');
  const finalRevision = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim();
  if (!snapshot && revision !== finalRevision) throw new Error('Git revision changed during the run');

  const mechanical = checkPlan(plan, {
    name: scopeName,
    shape,
    drawn: { labels: drawn, count: drawn.length },
    drawnPages: assessments.map((row) => ({ heads: row.heads ?? null })),
    reference: referencePlan,
    referenceName
  });
  // A page the browser could not measure is not a page the plan passed.
  const unmeasured = assessments.filter((row) => row.mechanical === 'incomplete')
    .map((row) => ({ page: row.page, note: row.note ?? null, rects: row.unmeasured ?? [] }));
  const failed = assessments.some((row) => row.mechanical === 'fail');
  const result = {
    // This first check cannot yet prove that a whole edition is good.
    overall: `${snapshot ? 'snapshot' : 'historical'}-${mechanical.findings.length || failed ? 'fail' : 'incomplete'}`,
    header: { revision, final_revision: finalRevision, working_tree_dirty: dirty, plan_sha256: digest(bytes), material_sha256: plan.material_sha256 ?? null, shape, pass,
      pass_source: 'caller-supplied, not independently verified', renderer_snapshot_sha256: snapshot?.fingerprint ?? null,
      browser_version: browser.version(), node_version: process.version },
    provenance: { plan: snapshot ? 'caller-supplied-input' : 'historical-input',
      renderer: snapshot ? 'private-source-and-dependencies' : 'unverified', current_build_claim: false },
    scope: snapshot ? 'private reader snapshot; input currentness, external resources and browser executable are not bound' :
      'historical plan observed in an unbound development reader; not evidence about the current build or historical renderer',
    mechanical: { ...mechanical, unmeasured_pages: unmeasured, verdict: verdictOf(mechanical, unmeasured, failed) },
    editorial: editorialReport(plan, { name: scopeName, shape, observations: assessments.map((row) => ({ page: row.page, missing: row.missing === true })) }),
    pages: assessments,
    not_checked: [
      'complete reading order and continuity',
      'missing or duplicated text',
      'block accounting beyond the lead item (the plan publishes only its own segmentation)',
      'image clipping',
      'editorial quality',
      'input currentness',
      'external resources',
      'browser executable binding',
      'renderer revision binding'
    ]
  };
  console.log(JSON.stringify(result, null, 2));
  process.exitCode = result.mechanical.findings.length || failed ? 1 : 2;
} catch (error) {
  console.error(`Reader gap check incomplete: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 2;
} finally {
  await browser?.close();
  await snapshot?.close();
  if (created) await unlink(pinned).catch(() => {});
}

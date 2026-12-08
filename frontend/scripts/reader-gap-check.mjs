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
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { assessPage, unionFindings } from './reader-gap-core.mjs';
import { checkPlan } from './reader-gap-plan.mjs';
import { editorialReport } from './reader-gap-editorial.mjs';
import { startReaderSnapshot } from './reader-audit-snapshot.mjs';
import { agreement, binding, movedSince, runRecord } from './reader-gap-provenance.mjs';
import { FAULTS, describeFaults, parseFaultArgs } from './reader-gap-faults.mjs';

// `--fault=<name>` breaks the page on purpose. It is filtered out before the positional args are
// read, so a run without it takes exactly the path it took before this flag existed.
const argv = process.argv.slice(2);
let faults;
try {
  faults = parseFaultArgs(argv);
} catch (error) {
  console.error(error.message);
  process.exit(2);
}
const [input, shape, pass, origin, mode, reference, ...extraArgs] = argv.filter((arg) => !arg.startsWith('--fault='));
if (!input || !['a4', 'phone'].includes(shape) || !['estimate', 'measured'].includes(pass) || !origin ||
    !(['--historical', '--reference', '--snapshot'].includes(mode)) || (mode === '--reference' ? !reference : Boolean(reference)) || extraArgs.length ||
    (mode === '--snapshot' && origin !== 'private')) {
  console.error('Usage: node scripts/reader-gap-check.mjs PLAN.json <a4|phone> <estimate|measured> (private --snapshot | local-origin --historical | local-origin --reference PLAN.json) [--fault=<name>]');
  console.error(`       faults, one at a time: ${Object.keys(FAULTS).join(', ')}`);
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
function verdictOf(mechanical, unmeasured = [], failedPages = false, moved = null, reloads = 0, faulted = 0) {
  if (mechanical.findings.length || failedPages) return 'fail';
  // A faulted run can report what its fault did, but it can never clear a page: the page it looked
  // at is not the page the plan asked for.
  const blind = unmeasured.length > 0 || moved !== null || reloads > 0 || faulted > 0 ||
    mechanical.notes.some((note) => /unmeasured|unstated/.test(note.code));
  return blind ? 'incomplete' : 'mechanical-clear';
}

/**
 * Wait until the sheet is not moving, before any rect is read.
 *
 * Three things settle a page and nothing else does: its fonts, its images, and a frame in which
 * the layout the fonts and images caused has been painted. The pictures are awaited one by one
 * because `decode()` is the only promise that says the pixels exist — a complete `<img>` with
 * `naturalWidth` 0 is a broken picture, not a settled one.
 */
async function settle(page) {
  // Bounded: a typeface that never arrives must not hang the run. What it left behind is the
  // answer — a face in `error` is a page drawn in a font the paper does not use.
  await page.evaluate((limit) => Promise.race([
    document.fonts.ready.then(() => true),
    new Promise((resolve) => setTimeout(() => resolve(false), limit))
  ]), SETTLE_LIMIT_MS);
  // Bounded, because an image that never arrives would hang the run instead of reporting it. A
  // picture still decoding after the wait is not settled, and the second reading is what says so.
  await page.evaluate((limit) => Promise.race([
    Promise.all([...document.images].filter((image) => !image.complete)
      .map((image) => image.decode().catch(() => null))),
    new Promise((resolve) => setTimeout(resolve, limit))
  ]), SETTLE_LIMIT_MS);
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  return page.evaluate(() => ({ fontsFailed: [...document.fonts].filter((face) => face.status === 'error').length }));
}


/**
 * One reading of one sheet: the browser facts `reader-gap-core.mjs` assesses.
 *
 * A function, not an inline arrow, because the audit reads every sheet twice through this exact
 * code: two readings that ran different code would be two populations, not two samples.
 */
function readSheet(element) {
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
  /**
   * What an ancestor hides is not printed.
   *
   * A line box says where the text was laid out; it does not say whether the reader can see it. An
   * ancestor with `overflow` other than `visible` on either axis (or `contain: paint`) cuts what
   * falls outside it, so each owner's glyph boxes are intersected with the whole chain between the
   * element and the sheet. The sheet itself is not in the chain: a line the sheet cuts is already
   * `reader.rect-not-measured`, and one line must not be two findings.
   *
   * The chain is named by the ancestor that actually reduced the running intersection, not by the
   * nearest one: a wrapper with plenty of room is not the thing doing the clipping.
   */
  const clipChain = (node) => {
    const chain = [];
    for (let parent = node.parentElement; parent && parent !== element; parent = parent.parentElement) {
      const computed = getComputedStyle(parent);
      const clips = computed.overflowX !== 'visible' || computed.overflowY !== 'visible' ||
        computed.contain.includes('paint');
      if (!clips) continue;
      const rect = parent.getBoundingClientRect();
      const cls = String(parent.className ?? '').split(/\s+/).filter(Boolean)[0];
      chain.push({ by: `${parent.tagName.toLowerCase()}${cls ? `.${cls}` : ''}`,
        box: [(rect.left - box.left) / scale, (rect.top - box.top) / scale,
          (rect.right - box.left) / scale, (rect.bottom - box.top) / scale].map((n) => Math.round(n * 10) / 10) });
    }
    return chain;
  };
  const meeting = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
  const span = (r) => [Math.max(0, r[2] - r[0]), Math.max(0, r[3] - r[1])];
  const effective = (chain) => {
    let running = null;
    let cutter = null;
    for (const one of chain) {
      const next = running ? meeting(running, one.box) : one.box;
      if (running && (next[0] > running[0] + 0.5 || next[1] > running[1] + 0.5 ||
          next[2] < running[2] - 0.5 || next[3] < running[3] - 0.5)) cutter = one;
      running = next;
    }
    return { box: running, cutter: cutter ?? chain[0] ?? null };
  };
  /** The lines an ancestor cuts, with the characters whose own box it swallows. */
  const clippedLines = (node, chain) => {
    const { box: clipBox, cutter } = effective(chain);
    if (!clipBox) return [];
    const found = [];
    for (const text of node.childNodes) {
      if (text.nodeType !== 3 || !text.textContent.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(text);
      for (const rect of range.getClientRects()) {
        if (rect.width < 0.5 || rect.height < 0.5) continue;
        const line = [(rect.left - box.left) / scale, (rect.top - box.top) / scale,
          (rect.right - box.left) / scale, (rect.bottom - box.top) / scale];
        const [keptWidth, keptHeight] = span(meeting(line, clipBox));
        const [ownWidth, ownHeight] = span(line);
        const lostX = ownWidth - keptWidth;
        const lostY = ownHeight - keptHeight;
        // A clip that removes no part of a glyph is a clip of leading or of padding: not a fault.
        if (lostX <= 0.5 && lostY <= 0.5) continue;
        let hidden = '';
        for (let i = 0; i < text.textContent.length; i += 1) {
          const one = document.createRange();
          one.setStart(text, i);
          one.setEnd(text, i + 1);
          const glyph = one.getBoundingClientRect();
          if (glyph.width < 0.5 || glyph.height < 0.5) continue;
          const [width, height] = span(meeting([(glyph.left - box.left) / scale, (glyph.top - box.top) / scale,
            (glyph.right - box.left) / scale, (glyph.bottom - box.top) / scale], clipBox));
          if (width < 0.5 || height < 0.5) hidden += text.textContent[i];
        }
        const at = (n) => Math.round(n * 10) / 10;
        found.push({ by: cutter.by, ancestor: cutter.box, line: line.map(at),
          visible: meeting(line, clipBox).map(at), lost_px: { x: at(lostX), y: at(lostY) },
          chars_lost: hidden.replace(/\s+/g, ' ').trim().length,
          hidden: hidden.replace(/\s+/g, ' ').trim().slice(0, 40) });
      }
    }
    return found;
  };
  // What every placement was given, and the lowest line box printed inside it. The ink is
  // the visible text, not `scrollHeight`: a legitimate overhang must not be called a fault.
  const rowPx = parseFloat(style.gridTemplateRows.split(/\s+/)[0]);
  const regions = Array.from(grid.querySelectorAll(':scope > [data-item]')).map((node) => {
    const own = node.getBoundingClientRect();
    const at = (n) => Math.round(n * 10) / 10;
    // The placement's own box, in the sheet's pixels: a second reading compares it, so a row that
    // moved carries a number rather than an impression.
    const boxPx = [at((own.left - box.left) / scale), at((own.top - box.top) / scale),
      at((own.right - box.left) / scale), at((own.bottom - box.top) / scale)];
    const span = Number(/span (\d+)/.exec(getComputedStyle(node).gridRow)?.[1] ?? 0);
    const round1 = (n) => Math.round(n * 10) / 10;
    /**
     * Every line the placement printed, in the placement's own pixels, with the block that carried
     * it. A page total says a placement is short; only the row says which rows carried the ink, and
     * a composer cannot fix a term it cannot see.
     */
    // Which block a line came from. The reader publishes no block index in the DOM, so the block is
    // named by its print order inside the body, its kind and the start of its words — enough for a
    // composer to find the block, and not a claim to be the plan's block index.
    const blockOf = (child) => {
      const body = child.closest('.story-body');
      let carrier = child;
      while (body && carrier.parentElement && carrier.parentElement !== body) carrier = carrier.parentElement;
      const order = body ? [...body.children].indexOf(carrier) + 1 : null;
      const said = carrier.textContent.trim().replace(/\s+/g, ' ').slice(0, 18);
      return `#${order ?? '?'} ${carrier.tagName.toLowerCase()}${said ? ` "${said}"` : ''}`;
    };
    const printed = [];
    for (const child of [node, ...node.querySelectorAll('*')]) {
      const carrier = blockOf(child);
      for (const rect of lineRects(child, own)) printed.push({ top: rect[1], bottom: rect[3], carrier });
    }
    let deepest = 0;
    for (const line of printed) deepest = Math.max(deepest, line.bottom);
    // One entry per allocated row, empty rows included: slack is as much a fact as overflow.
    const rows = Array.from({ length: span }, (_, index) => ({ row: index + 1, lines: 0, ink_px: 0, carried: [] }));
    for (const line of printed) {
      // A line below the last allocated row is not in a row: it is the shortfall, and `rows_needed`
      // is where it is reported. Clamping it into the last row would invent a 370px row.
      const index = Math.floor(line.top / rowPx);
      if (index < 0 || index >= span) continue;
      const cell = rows[index];
      cell.lines += 1;
      cell.ink_px = round1(Math.max(cell.ink_px, line.bottom - index * rowPx));
      if (!cell.carried.includes(line.carrier)) cell.carried.push(line.carrier);
    }
    /**
     * The three boxes a placement owns, each measured on its own: the head the plan reserved, the
     * body, the pictures. A row crossing is not a fault — a headline is meant to span rows — so the
     * question asked here is whether each block's ink fits the box the plan gave it.
     */
    const boxOf = (el) => el.getBoundingClientRect();
    const metrics = (el) => {
      if (!el) return { drawn_px: null, lines: null, measure_px: null };
      const rects = lineRects(el, own);
      if (!rects.length) return { drawn_px: null, lines: 0, measure_px: null };
      const top = Math.min(...rects.map((rect) => rect[1]));
      const bottom = Math.max(...rects.map((rect) => rect[3]));
      return { drawn_px: round1(bottom - top), lines: rects.length,
        measure_px: round1(Math.max(...rects.map((rect) => rect[2] - rect[0]))) };
    };
    const head = metrics(node.querySelector('.story-headline'));
    const bodyNode = node.querySelector('.story-body');
    const body = bodyNode ? { drawn_px: metrics(bodyNode).drawn_px } : { drawn_px: null };
    const figures = [...node.querySelectorAll('figure')].filter((figure) => {
      const rect = boxOf(figure);
      return rect.height > 0;
    });
    const picture = figures.length
      ? { drawn_px: round1(figures.reduce((sum, figure) => sum + boxOf(figure).height / scale, 0)) }
      : { drawn_px: null };
    return { item: node.dataset.item ?? null, role: node.dataset.role ?? null, box: boxPx,
      head, body, picture,
      row: getComputedStyle(node).gridRow, row_px: rowPx,
      allocated_px: span > 0 ? Math.round(span * rowPx * 10) / 10 : null,
      ink_px: round1(deepest),
      // The three terms a composer needs: what the placement was given, what it printed, and the
      // per-row cost that separates a wrong row unit from a wrong measurement.
      rows_allocated: span || null,
      rows_needed: rowPx > 0 ? Math.ceil(round1(deepest) / rowPx) : null,
      // Two decimals: a row unit 1.5px too small must not hide inside a rounded average.
      px_per_row: span > 0 ? Math.round((deepest / span) * 100) / 100 : null,
      rows };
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
    const chain = clipChain(node);
    return { text: node.textContent.trim(), tag: node.tagName.toLowerCase(),
      cls: (node.className || '').toString(), ancestors, rects: lineRects(node, box),
      clips: chain.map((one) => one.by), clipped: chain.length ? clippedLines(node, chain) : [] };
  }).filter((entry) => entry.rects.length);
  // The heads the page actually draws, one per placement: the only evidence that a page's
  // identity reached the paper rather than stopping in the plan.
  const heads = Array.from(element.querySelectorAll('[data-item]'))
    .map((node) => node.querySelector('.story-headline')?.textContent?.trim() ?? '')
    .filter(Boolean);
  return { drawnColumns: cols, columnLines: lines.map((line) => line.size), overflowPx: Math.max(0, over),
    heads, regions, entries, bounds };
}

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const extra = path.join(root, 'harness-local', 'plan-reader');
const name = `audit-${randomBytes(12).toString('hex')}`;
const pinned = path.join(extra, `${name}-${shape}.json`);
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
/** Long enough for a late font, a lazy image or a settled grid to land between the two readings. */
const SECOND_READ_MS = 250;
/** The longest a picture is given to decode before the reading goes ahead without it. */
const SETTLE_LIMIT_MS = 3000;
const scopeName = planScopeName(input);
let browser;
let snapshot;
let created = false;
try {
  // A measurement without its provenance is a sample of an unknown population: record the tree
  // before the first number is read, so a number that moves has a name attached.
  const before = await binding(root);
  const revision = before.head;
  const dirty = before.dirty_paths.length > 0;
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
  // Network-level faults are armed before the first request leaves.
  for (const name of faults) await FAULTS[name].setup?.(page);
  const response = await page.goto(url.href, { waitUntil: 'domcontentloaded' });
  if (!response?.ok()) throw new Error(`reader HTTP ${response?.status() ?? 'no response'}`);
  const fixtureName = snapshot?.name ?? name;
  if (!(await page.locator('body').textContent())?.includes(fixtureName)) throw new Error('reader did not load the pinned fixture');
  await page.locator('article[data-page]').first().waitFor({ state: 'attached', timeout: 15000 });
  await settle(page);
  // One defect at a time, applied to the drawn plan before a single rect is read, and recorded with
  // what it touched: a faulted number must not be mistakable for a clean one.
  const faultEffects = [];
  for (const name of faults) faultEffects.push({ fault: name, touched: await FAULTS[name].apply?.(page) ?? null });
  const pageLabel = (index) => `${String.fromCharCode(65 + Math.floor(index / 26) % 26)}${index % 26 + 1}`;
  /** Every sheet the reader drew, by its own label. The second opinion on the plan's page count. */
  const drawn = await page.locator('article[data-page]').evaluateAll((nodes) =>
    nodes.map((node) => node.getAttribute('data-page')).filter(Boolean));
  /**
   * One sheet, read twice. A dev server reloads under the run whenever a component is edited, and a
   * reload destroys the execution context mid-read; the reload is recorded, the page is re-opened,
   * and the sheet is read again. Three attempts and the page is `incomplete` with the reason — the
   * numbers are never a mix of two loads without the record saying so.
   */
  let reloads = 0;
  const perSheet = [];
  const measure = async (label) => {
    for (let attempt = 1; ; attempt += 1) {
      const sheet = page.locator(`article[data-page="${label}"]`);
      const tab = page.getByRole('button', { name: new RegExp(`^${label}(, current page)?$`) });
      try {
        if (!await sheet.count()) throw new Error('No reader sheet was found');
        if (await tab.count()) await tab.first().click();
        if (!await sheet.isVisible()) throw new Error('The reader did not draw this sheet');
        await sheet.waitFor({ state: 'visible', timeout: 5000 });
        await page.waitForFunction((key) => {
          const node = document.querySelector(`article[data-page="${key}"]`);
          return node && !node.classList.contains('is-off');
        }, label, { timeout: 5000 });
        const settled = await settle(page);
        // A per-sheet fault is written once the sheet has stopped moving and immediately before the
        // rects are read: the reader re-renders a sheet on activation, and a style written into the
        // node it is about to replace would be measured as a clean page.
        for (const name of faults) {
          const touched = await FAULTS[name].touch?.(page, label);
          if (touched) perSheet.push({ fault: name, page: label, touched });
        }
        const observation = await sheet.evaluate(readSheet);
        if (!observation) throw new Error('Sheet has no measurable grid');
        // A second reading, a wait later. One reading is a sample; the pair is the measurement. The
        // page's own numbers must agree within a pixel or the sheet is `incomplete` with both
        // numbers named — an unstable page is not a broken page, it is a page nobody measured.
        await page.waitForTimeout(SECOND_READ_MS);
        await settle(page);
        const again = await sheet.evaluate(readSheet);
        return { observation, again, fontsFailed: settled.fontsFailed };
      } catch (error) {
        const said = error instanceof Error ? error.message.split('\n')[0] : String(error);
        const reloaded = /Execution context|navigat|detached|Target page|No reader sheet/i.test(said);
        if (attempt >= 3 || !reloaded) throw new Error(said);
        reloads += 1;
        await page.goto(url.href, { waitUntil: 'domcontentloaded' }).catch(() => null);
        await page.locator('article[data-page]').first().waitFor({ state: 'attached', timeout: 15000 }).catch(() => null);
        await settle(page);
      }
    }
  };
  const assessments = [];
  for (let i = 0; i < plan.pages.length; i++) {
    const planned = plan.pages[i];
    const label = pageLabel(i);
    try {
      const { observation, again, fontsFailed } = await measure(label);
      // What the plan reserved for each block. A reservation the plan does not state stays `null`
      // and is not checked; absence must not read as a fit.
      const reserved = new Map();
      for (const region of planned.regions ?? []) {
        const rows = region?.blocks?.body ?? [];
        const statedPicture = rows.filter((row) => row?.kind === 'image' && Number.isFinite(row.height_px))
          .reduce((sum, row) => sum + row.height_px, 0);
        const hasPicture = rows.some((row) => row?.kind === 'image');
        reserved.set(region?.item ?? null, {
          head_reserved_px: Number.isFinite(planned.head_px) && region?.blocks?.head ? planned.head_px : null,
          picture: hasPicture ? (Number.isFinite(statedPicture) && statedPicture > 0 ? statedPicture : null) : null,
          hasPicture
        });
      }
      for (const region of observation.regions ?? []) {
        const plan = reserved.get(region.item);
        if (!plan) continue;
        if (plan.head_reserved_px !== null) region.head_reserved_px = plan.head_reserved_px;
        if (plan.picture !== null && region.picture) region.picture.reserved_px = plan.picture;
        // The body gets what the placement was given, less the head and any picture it must hold.
        if (Number.isFinite(region.allocated_px)) {
          region.body.reserved_px = Math.max(0, region.allocated_px - (plan.head_reserved_px ?? 0) -
            (plan.picture ?? 0));
        }
      }
      const next = plan.pages[i + 1];
      const continuedOnNextPage = Boolean(next && next.item === planned.item && (next.regions ?? []).some((r) => (r.blocks?.body ?? []).length));
      assessments.push({ ...assessPage({ page: i + 1, plannedColumns: planned.grid?.columns ?? null, ...observation,
        continuedOnNextPage, fontsFailed, again: again ? { overflowPx: again.overflowPx, regions: again.regions } : null }),
        heads: observation.heads,
        regions: observation.regions,
        // Which tree these numbers came out of, by digest, on the page that holds them.
        tree_sha256: before.tree,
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
  // The tree again, after the numbers were read. A run whose own sources changed under it holds
  // numbers from two populations, so it says which ones moved instead of reporting them as one.
  const after = await binding(root);
  const moved = movedSince(before, after);

  faultEffects.push(...perSheet);
  const planned = checkPlan(plan, {
    name: scopeName,
    shape,
    drawn: { labels: drawn, count: drawn.length },
    drawnPages: assessments.map((row) => ({ heads: row.heads ?? null })),
    reference: referencePlan,
    referenceName
  });
  // A page the browser could not measure is not a page the plan passed.
  const unmeasured = assessments.filter((row) => row.mechanical === 'incomplete')
    .map((row) => ({ page: row.page, note: row.note ?? null,
      rects: (row.unmeasured ?? []).filter((one) => one.code === 'reader.rect-not-measured'),
      fonts: (row.unmeasured ?? []).filter((one) => one.code === 'reader.font-not-loaded'),
      unstable: row.unstable ?? [] }));
  // The report has one list of findings, derived from the plan half and the pages in page order. A
  // page that fails while the summary is empty is two authors on one fact; this is one.
  const findings = unionFindings(planned.findings, assessments);
  const failed = assessments.some((row) => row.mechanical === 'fail');
  const runs = await agreement(root, runRecord({ tree: before.tree, planSha: digest(bytes), shape,
    faults, pages: assessments }));
  const unstable = assessments.filter((row) => (row.unstable ?? []).length > 0)
    .map((row) => ({ page: row.page, readings: row.evidence?.readings ?? null, unstable: row.unstable }));
  const result = {
    // This first check cannot yet prove that a whole edition is good.
    overall: `${snapshot ? 'snapshot' : 'historical'}-${findings.length ? 'fail' : 'incomplete'}`,
    header: { revision, final_revision: after.head, working_tree_dirty: dirty, tree_sha256: before.tree,
      page_reloads: reloads, faults,
      plan_sha256: digest(bytes), material_sha256: plan.material_sha256 ?? null, shape, pass,
      pass_source: 'caller-supplied, not independently verified', renderer_snapshot_sha256: snapshot?.fingerprint ?? null,
      browser_version: browser.version(), node_version: process.version },
    provenance: { plan: snapshot ? 'caller-supplied-input' : 'historical-input',
      renderer: snapshot ? 'private-source-and-dependencies' : 'unverified', current_build_claim: false,
      // What the numbers passed through: the commit, the paths that were dirty, and the digest of
      // every audit module and reader file. The same tree twice, the same record; a moved tree names
      // itself in `moved` instead of leaving the reviewer to notice.
      measured_through: { head: before.head, tree_sha256: before.tree, dirty_paths: before.dirty_paths,
        moving: before.moving, modules: before.modules, moved, page_reloads: reloads, runs_agree: runs },
      // Empty on a clean run. A faulted run names its fault, why it was injected, and what the audit
      // must show because of it — so a reader cannot mistake a broken page for a bad paper.
      faults: describeFaults(faults), fault_effects: faultEffects },
    scope: snapshot ? 'private reader snapshot; input currentness, external resources and browser executable are not bound' :
      'historical plan observed in an unbound development reader; not evidence about the current build or historical renderer',
    mechanical: { ...planned, findings, unmeasured_pages: unmeasured, unstable_measurements: unstable,
      verdict: verdictOf({ ...planned, findings }, unmeasured, failed, moved, reloads, faults.length) },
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
  process.exitCode = result.mechanical.findings.length ? 1 : 2;
} catch (error) {
  console.error(`Reader gap check incomplete: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 2;
} finally {
  await browser?.close();
  await snapshot?.close();
  if (created) await unlink(pinned).catch(() => {});
}

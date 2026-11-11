/**
 * Is this number a measurement, and does it say what it came from? (DK0343 follow-up)
 *
 * Two questions, two channels. `reader.rect-not-measured` says a rect was never an observation;
 * `reader.unstable-measurement` says two readings of the same sheet disagreed, and names both
 * numbers. Neither is a pass, and neither may turn a genuine collision into one.
 *
 * The provenance half is checked without touching the tree: `movedSince` is a pure comparison, so a
 * run whose modules changed under it can be proven to say so without editing a file to prove it.
 *
 * Run with `node --test frontend/scripts/`.
 */
import assert from 'node:assert/strict';
import test from 'node:test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { assessPage, findUnstableMeasurement } from './reader-gap-core.mjs';
import { binding, movedSince } from './reader-gap-provenance.mjs';
import { FAULTS, describeFaults, parseFaultArgs } from './reader-gap-faults.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');

/** One sheet, as the browser read it: a two-column page with one placement 33 rows deep. */
const reading = (over = {}) => ({
  overflowPx: 0,
  regions: [{ item: 'item-12:9', role: 'reading', allocated_px: 742.5, ink_px: 589.5,
    box: [40, 60, 690, 802.5] }],
  ...over
});

const page = (over = {}) => ({
  page: 9,
  plannedColumns: 2,
  drawnColumns: 2,
  columnLines: [12, 11],
  continuedOnNextPage: false,
  overflowPx: 0,
  regions: [{ item: 'item-12:9', allocated_px: 742.5, ink_px: 589.5, box: [40, 60, 690, 802.5] }],
  entries: [{ text: 'A headline', tag: 'h3', cls: 'story-headline', ancestors: [], rects: [[10, 10, 110, 30]] }],
  ...over
});

test('two readings that agree are a measurement, and the page still passes', () => {
  const first = reading();
  const second = reading();
  const result = assessPage({ ...page(), again: second });

  assert.deepEqual(findUnstableMeasurement(9, first, second).findings, []);
  assert.equal(result.mechanical, 'pass');
  assert.equal(result.evidence.readings, 2);
  assert.equal(result.evidence.unstable_measurements, 0);
  assert.deepEqual(result.unstable, []);
});

test('a font swap between the readings is unstable, names both numbers, and does not pass', () => {
  // What a late webfont does: the same lines, re-measured taller, and the placement taller with them.
  const first = reading();
  const second = reading({ regions: [{ item: 'item-12:9', role: 'reading', allocated_px: 742.5,
    ink_px: 959.4, box: [40, 60, 690, 802.5] }] });
  const result = assessPage({ ...page(), again: second });

  assert.notEqual(result.mechanical, 'pass');
  assert.equal(result.mechanical, 'incomplete');
  assert.equal(result.unstable.length, 1);
  const [finding] = result.unstable;
  assert.equal(finding.code, 'reader.unstable-measurement');
  assert.equal(finding.item, 'item-12:9');
  assert.equal(finding.what, 'ink');
  assert.equal(finding.first, 589.5);
  assert.equal(finding.second, 959.4);
  assert.equal(result.evidence.unstable_measurements, 1);
  assert.equal(result.failures.length, 0, 'an unstable reading is not a defect in the paper');
});

test('a page whose own ink moved between the readings is unstable too', () => {
  const first = reading();
  const second = reading({ overflowPx: 12.4 });
  const result = assessPage({ ...page(), again: second });

  assert.equal(result.mechanical, 'incomplete');
  assert.equal(result.unstable[0].what, 'page-ink');
  assert.deepEqual([result.unstable[0].first, result.unstable[0].second], [0, 12.4]);
});

test('a placement that moved without changing its ink is named by its box', () => {
  const first = reading();
  const second = reading({ regions: [{ item: 'item-12:9', role: 'reading', allocated_px: 742.5,
    ink_px: 589.5, box: [40, 61.5, 690, 804] }] });
  const result = assessPage({ ...page(), again: second });

  assert.equal(result.mechanical, 'incomplete');
  assert.equal(result.unstable[0].what, 'box');
  assert.deepEqual(result.unstable[0].first, [40, 60, 690, 802.5]);
  assert.deepEqual(result.unstable[0].second, [40, 61.5, 690, 804]);
});

test('a subpixel of rounding is agreement, not instability', () => {
  const first = reading();
  const second = reading({ regions: [{ item: 'item-12:9', role: 'reading', allocated_px: 742.5,
    ink_px: 590.4, box: [40, 60.5, 690, 802.5] }] });
  const result = assessPage({ ...page(), again: second });

  assert.equal(result.mechanical, 'pass');
  assert.deepEqual(result.unstable, []);
});

test('instability does not hide a genuine collision: the page still fails', () => {
  const collision = { text: 'A second headline', tag: 'h3', cls: 'story-headline', ancestors: [], rects: [[20, 15, 120, 35]] };
  const first = page();
  const second = reading({ regions: [{ item: 'item-12:9', role: 'reading', allocated_px: 742.5,
    ink_px: 959.4, box: [40, 60, 690, 802.5] }] });
  const result = assessPage({ ...first, entries: [...first.entries, collision], again: second });

  assert.equal(result.mechanical, 'fail');
  assert.ok(result.failures.some((finding) => finding.code === 'reader.text-overlap'));
  assert.equal(result.unstable.length, 1, 'and the doubt is still reported beside it');
});

test('one reading makes no stability claim, and says so', () => {
  const result = assessPage(page());

  assert.equal(result.mechanical, 'pass');
  assert.equal(result.evidence.readings, 1);
  assert.equal(result.evidence.unstable_measurements, null);
  assert.deepEqual(result.unstable, []);
});

test('a placement the second reading lost is unstable, not quietly dropped', () => {
  const first = reading();
  const second = reading({ regions: [] });
  const result = assessPage({ ...page(), again: second });

  assert.equal(result.mechanical, 'incomplete');
  assert.equal(result.unstable[0].what, 'placement');
  assert.equal(result.unstable[0].first, 589.5);
  assert.equal(result.unstable[0].second, null);
});

test('the tree is recorded: head, dirty paths and a digest per module', async () => {
  const record = await binding(root);

  assert.match(record.head, /^[0-9a-f]{40}$/);
  assert.ok(Array.isArray(record.dirty_paths));
  assert.ok(Object.keys(record.modules).length > 5, 'the audit and the reader are both named');
  assert.ok(record.modules['frontend/scripts/reader-gap-core.mjs'], 'the module that judged is digestible');
  assert.ok(record.modules['frontend/src/lib/reader/PlacedSheet.svelte'], 'and the component that drew');
  for (const one of Object.values(record.modules)) assert.match(one, /^[0-9a-f]{64}$/);
  assert.match(record.tree, /^[0-9a-f]{64}$/);
});

test('the same tree twice is the same record; a moved module names itself', async () => {
  const before = await binding(root);
  const after = await binding(root);

  assert.equal(before.tree, after.tree);
  assert.deepEqual(movedSince(before, after), { head: null, modules: [] });

  const changed = { ...after, modules: { ...after.modules, 'frontend/scripts/reader-gap-core.mjs': 'f'.repeat(64) } };
  assert.deepEqual(movedSince(before, changed).modules, ['frontend/scripts/reader-gap-core.mjs']);
  const committed = { ...after, head: 'b'.repeat(40) };
  assert.deepEqual(movedSince(before, committed).head, { before: before.head, after: 'b'.repeat(40) });
});

test('a typeface that never arrived is a page nobody measured, and the finding says how many', () => {
  const result = assessPage({ ...page(), fontsFailed: 2 });

  assert.equal(result.mechanical, 'incomplete');
  assert.equal(result.evidence.fonts_failed, 2);
  assert.deepEqual(result.unmeasured.map((one) => one.code), ['reader.font-not-loaded']);
  assert.equal(result.unmeasured[0].fonts_failed, 2);
});

// --- the fault seam: breaking a real page on purpose --------------------------------------------

test('the seam is inert unless a flag asks for it: no fault, no flag, nothing applied', () => {
  assert.deepEqual(parseFaultArgs(['plan.json', 'a4', 'measured', 'http://localhost:5199', '--historical']), []);
  assert.deepEqual(parseFaultArgs([]), []);
  assert.deepEqual(parseFaultArgs(['--fault=overlap-headline', '--fault=overlap-headline']), ['overlap-headline']);
});

test('an unknown fault is refused, because a silently ignored fault reports a clean page', () => {
  assert.throws(() => parseFaultArgs(['--fault=overlap-everything']), /unknown fault 'overlap-everything'/);
});

test('the five faults are named, each states the finding it must cause, and they are distinct', () => {
  const names = Object.keys(FAULTS).sort();
  assert.deepEqual(names, ['clip-ancestor', 'missing-font', 'missing-page', 'overlap-headline', 'region-overflow']);
  const injected = describeFaults(names);
  assert.equal(injected.length, 5);
  for (const fault of injected) {
    assert.ok(fault.why.length > 20, `${fault.name} says what it breaks`);
    assert.ok(Array.isArray(fault.required) && Array.isArray(fault.may));
  }
  // A fault that must be observable names a finding; a fault that hides the page is `incomplete`.
  assert.deepEqual(FAULTS['overlap-headline'].required, ['reader.text-overlap']);
  assert.deepEqual(FAULTS['region-overflow'].required, ['reader.region-overflow']);
  assert.deepEqual(FAULTS['clip-ancestor'].required, ['reader.text-clipped']);
  assert.deepEqual(FAULTS['missing-font'].required, ['reader.font-not-loaded']);
  assert.equal(FAULTS['clip-ancestor'].unobservable, false);
  assert.equal(FAULTS['missing-page'].unobservable, true);
  assert.equal(FAULTS['missing-font'].unobservable, true);
  // Only the faults that hold the page still touch the DOM after load; only the missing font routes.
  assert.equal(typeof FAULTS['missing-font'].setup, 'function');
  assert.equal(FAULTS['overlap-headline'].setup, undefined);
  assert.equal(typeof FAULTS['overlap-headline'].apply, 'function');
});

// --- text an ancestor cuts away ----------------------------------------------------------------

const cut = (over = {}) => ({ by: 'div.story-body', ancestor: [40, 60, 690, 64], line: [44, 60, 400, 82],
  visible: [44, 60, 400, 64], lost_px: { x: 0, y: 18 }, chars_lost: 12, hidden: 'its own words', ...over });
const owned = (over = {}) => ({
  text: 'The second story has its own words.', tag: 'p', cls: 'story-body', ancestors: [], rects: [[44, 60, 400, 82]],
  ...over
});

test('a glyph cut by an inner ancestor is a failure, and it names the ancestor and what it took', () => {
  const result = assessPage({ ...page(), entries: [owned({ clipped: [cut()] })] });

  assert.equal(result.mechanical, 'fail');
  const finding = result.failures.find((one) => one.code === 'reader.text-clipped');
  assert.ok(finding, 'clipped text is a mechanical failure, not a note');
  assert.equal(finding.by, 'div.story-body');
  assert.equal(finding.element, 'p.story-body');
  assert.deepEqual(finding.ancestor, [40, 60, 690, 64]);
  assert.deepEqual(finding.lost_px, { x: 0, y: 18 });
  assert.equal(finding.chars_lost, 12);
  assert.equal(finding.hidden, 'its own words');
});

test('a cut that takes no glyph does not fire: leading and padding are not text', () => {
  const padding = [cut({ lost_px: { x: 0, y: 0.4 } }), cut({ lost_px: { x: 0.5, y: 0 } })];
  const result = assessPage({ ...page(), entries: [owned({ clipped: padding })] });

  assert.equal(result.mechanical, 'pass');
  assert.deepEqual(result.failures, []);
});

test('a line fully inside every ancestor passes, with the clipping ancestors recorded', () => {
  const result = assessPage({ ...page(), entries: [owned({ clips: ['div.placement'], clipped: [] })] });

  assert.equal(result.mechanical, 'pass');
  assert.deepEqual(result.failures, []);
});

test('clipping is judged beside the other checks, not instead of them', () => {
  const collision = { text: 'A second headline', tag: 'h3', cls: 'story-headline', ancestors: [], rects: [[20, 15, 120, 35]] };
  const result = assessPage({ ...page(), entries: [...page().entries, collision] });

  assert.equal(result.mechanical, 'fail');
  assert.deepEqual(result.failures.map((one) => one.code), ['reader.text-overlap']);
});

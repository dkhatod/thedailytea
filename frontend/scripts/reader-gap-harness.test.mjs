/**
 * The harness's own tests: what fails a build, and what only reports (DK0343).
 *
 * Run with `node --test frontend/scripts/`. No plan is read from `harness-local/slice/out`: these
 * plans are built here, because the private snapshot is bound by digest and a test that reads it
 * would fail for the snapshot's reasons, not the harness's.
 */

import assert from 'node:assert/strict';
import test from 'node:test';

import { editorialReport } from './reader-gap-editorial.mjs';
import { checkPlan } from './reader-gap-plan.mjs';

const GEOMETRY = { content_h: 1000, line_px: 20, reserve: { reading: 100, front: 300, close: 100, turn: 200 } };

/** One page that fits its room, with a header block and its used height in px. */
function page(number, { used = 700, role = 'reading', item = 'item-01', opening_refused } = {}) {
  return {
    number,
    role,
    item,
    grid: { columns: 1 },
    reserve_px: GEOMETRY.reserve[role] ?? 100,
    used_px: used,
    overflow_px: 0,
    fits: true,
    ranges: [{ start: 0, end: 1 }],
    regions: [{ item, role: 'continuation', blocks: { title: 'A story', body: [{ block: 0, kind: 'paragraph', text: 'One paragraph.' }] } }],
    ...(opening_refused ? { opening_refused } : {})
  };
}

function plan(pages) {
  return {
    schema: 1,
    label: 'the test plan',
    geometry: GEOMETRY,
    pages,
    accounting: { printed: 1, excluded: 0, held: 0, dropped: 0 },
    lead: { item: 'item-01', title: 'A story' },
    held: []
  };
}

test('a rising sum of free space reports the number and does not fail the run', () => {
  const reference = plan([page(1, { used: 800 })]);
  const mine = plan([page(1, { used: 500 })]); // 400 px free against 100: it rose

  const checked = checkPlan(mine, { reference, referenceName: 'the reference' });

  assert.equal(checked.findings.length, 0, 'advisory: no failure, whatever the Σ free does');
  const note = checked.notes.find((one) => one.code === 'plan.free-space-rose');
  assert.ok(note, 'the rise is reported as a note, not swallowed');
  assert.equal(note.advisory, true);
  assert.equal(note.rose_px, 300);
  assert.ok(note.unit.includes('px'), 'the note states its unit');
  assert.ok(note.scope, 'and its scope');
});

test('a real finding still changes the exit code the runner derives', () => {
  // The runner's exit code is `mechanical.findings.length ? 1 : 2`; a page that prints its block
  // twice is a failure by construction, so the advisory change cannot have widened the exemption.
  const twice = page(1);
  twice.regions = [{ item: 'item-01', role: 'continuation', blocks: { title: 'A story', body: [
    { block: 0, kind: 'paragraph', text: 'One paragraph.' },
    { block: 0, kind: 'paragraph', text: 'One paragraph.' }
  ] } }];
  const checked = checkPlan(plan([twice]), {});

  assert.ok(checked.findings.length > 0, 'a real defect is still a finding');
  assert.deepEqual(checked.findings.map((one) => one.code), ['plan.block-drawn-twice']);
  assert.equal(checked.findings.length ? 1 : 2, 1, 'the exit code the runner derives');
});

const REFUSED = {
  kind: 'page',
  code: 'page.opening-declined',
  params: {
    page: 1,
    next_item: 'item-02',
    why: 'the page had room for a head and no story to carry it',
    needed_px: 180,
    free_px: 96,
    own_last_px: 96,
    own_last_block: 3,
    own_last_whole_px: 240,
    own_last_basis: 'part',
    drawn_px: 700,
    drawn_share: 0.7
  }
};

test('a refused opening renders all six facts and the page as drawn, on both shapes', () => {
  for (const shape of ['a4', 'phone']) {
    const report = editorialReport(plan([page(1, { opening_refused: REFUSED })]), { shape });
    assert.equal(report.pages[0].refused_opening?.lines.length, 6, shape);
    assert.equal(report.asks.openings_declined.answer, '1 refused', shape);
  }
  const report = editorialReport(plan([page(1, { opening_refused: REFUSED })]));

  const refused = report.pages[0].refused_opening;
  assert.ok(refused, 'the page states a refused opening');
  assert.deepEqual(refused.lines.map((line) => line.fact), ['candidate', 'cost', 'room', 'ordering', 'decision', 'drawn']);
  assert.equal(refused.next_item, 'item-02');
  assert.equal(refused.needed_px, 180);
  assert.equal(refused.free_px, 96);
  assert.equal(refused.own_last_basis, 'part');
  assert.equal(refused.why, REFUSED.params.why);
  assert.equal(refused.drawn_share, 0.7);
  assert.match(refused.lines[5].text, /the page as drawn/);
  assert.equal(report.asks.openings_declined.answer, '1 refused');
});

test('a plan with no refused opening renders none and says so', () => {
  const report = editorialReport(plan([page(1)]));

  assert.equal(report.pages[0].refused_opening, null);
  assert.equal(report.asks.openings_declined.answer, 'none');
  assert.match(report.asks.openings_declined.sentence, /no page refused an opening/);
});


// --- the plan reader: a page's second body, and what "opens" means (TASK-DK0349) -------------

const { checkPlan: check } = await import('./reader-gap-plan.mjs');

/** A mixed page: a continuation of one story, then another story's opening. */
function mixedPage(number, { openingTitle = 'Six places open before seven', dropTitle = false } = {}) {
  const body = (block) => ({ block, kind: 'paragraph', text: `Block ${block}.` });
  return {
    number,
    item: 'item-00',
    role: 'reading',
    grid: { columns: 1 },
    reserve_px: 100,
    used_px: 700,
    overflow_px: 0,
    fits: true,
    ranges: [{ start: 40, end: 43 }],
    regions: [
      { item: 'item-00', role: 'continuation', blocks: { title: '', body: [body(40), body(41), body(42)] } },
      {
        item: 'item-09',
        role: 'opening',
        blocks: { title: dropTitle ? '' : openingTitle, body: [body(0), body(1)] }
      }
    ]
  };
}

function mixedPlan() {
  return {
    schema: 1,
    label: 'mixed',
    geometry: GEOMETRY,
    lead: { item: 'item-00', title: 'The lead' },
    accounting: { printed: 5, excluded: 0, held: 0, dropped: 0 },
    pages: [mixedPage(6)]
  };
}

test('a page carrying two bodies reports no reading-order, duplicate or head finding', () => {
  const checked = check(mixedPlan(), { name: 'mixed', shape: 'a4' });

  assert.deepEqual(checked.findings, [], 'the second body is its own body, and a continuation opens nothing');
});

test('a block really drawn twice on one page still reddens', () => {
  const doctored = mixedPlan();
  const rows = doctored.pages[0].regions[0].blocks.body;
  doctored.pages[0].regions[0].blocks.body = [...rows, { ...rows[0] }];

  const codes = check(doctored, { name: 'mixed', shape: 'a4' }).findings.map((one) => one.code);

  assert.ok(codes.includes('plan.block-drawn-twice'), codes);
  assert.ok(codes.includes('plan.reading-order'), codes);
});

test('a page that really opens a piece without a head still reddens', () => {
  const doctored = mixedPlan();
  doctored.pages[0].regions[1].blocks.title = '';

  const codes = check(doctored, { name: 'mixed', shape: 'a4' }).findings.map((one) => one.code);

  assert.ok(codes.includes('plan.head-collapsed'), codes);
});

import { describe, expect, it } from 'vitest';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import {
  checkAccounting,
  checkHeads,
  checkPageCount,
  checkPlan,
  checkReadingOrder,
  freeSpace
} from '../../../scripts/reader-gap-plan.mjs';
import { editorialReport } from '../../../scripts/reader-gap-editorial.mjs';

/**
 * The plan half of the reader gap check, on plans built here.
 *
 * Every invariant gets the same pair: a plan it must pass, and a doctored plan it must fail with
 * the code, the item and the block named. Nothing reads `harness-local/slice/out` — the fixtures
 * are objects in this file, so a mutable shared directory cannot make one of these green.
 */

const SCOPE = 'mixed-day a4';

function paragraph(block: number, part: Record<string, number> | null = null) {
  return { kind: 'paragraph', text: `block ${block}`, block, part, plate: false };
}

/**
 * Three pages: a front that opens the lead, a continuation, and the close.
 *
 * A plan-shaped fixture. The production modules are JavaScript, so the fixture stays loose.
 */
type Fixture = Record<string, any>;

function cleanPlan(overrides: Fixture = {}): Fixture {
  return {
    schema: 1,
    material_sha256: 'material',
    label: 'a4 paper',
    lead: { item: 'item-00', title: 'The gauge and the wall' },
    geometry: {
      format: 'a4',
      page_w: 794,
      page_h: 1123,
      content_w: 658,
      content_h: 880,
      line_px: 22,
      font_px: 15,
      reserve: { front: 300, reading: 130, close: 152 }
    },
    segments: [{ kind: 'lede', start: 0, end: 6, title: 'The gauge and the wall', blocks: 6 }],
    exclusions: [],
    unresolved: [],
    held: [],
    accounting: { lede: { source: 6, printed: 6, excluded: 0 } },
    pages: [
      {
        number: 1,
        item: 'item-00',
        role: 'front',
        folio: { label: 'A1', of: '3' },
        grid: { columns: 1, column_w: 465, gutter: 0, measure_w: 465, characters: 62 },
        reserve_px: 300,
        used_px: 560,
        jump_in: null,
        segment: { kind: 'lede', start: 0, end: 6, title: 'The gauge and the wall' },
        pictures: [],
        regions: [
          {
            role: 'lead',
            span: 12,
            blocks: { title: 'The gauge and the wall', kind: 'lede', body: [paragraph(0), paragraph(1, { index: 1, of: 2, split_after_lines: 5, lines: 5 })] }
          }
        ]
      },
      {
        number: 2,
        item: 'item-00',
        role: 'reading',
        folio: { label: 'A2', of: '3' },
        grid: { columns: 2, column_w: 316, gutter: 24, measure_w: 656, characters: 42 },
        reserve_px: 130,
        used_px: 700,
        jump_in: 'continued from A1',
        segment: { kind: 'lede', start: 0, end: 6, title: 'The gauge and the wall' },
        pictures: [],
        regions: [
          {
            role: 'continuation',
            span: 12,
            blocks: { title: '', kind: 'lede', body: [paragraph(1, { index: 2, of: 2, split_after_lines: 5, lines: 2 }), paragraph(2), paragraph(3), paragraph(4), paragraph(5)] }
          }
        ]
      },
      { number: 3, item: 'item-00', role: 'close', folio: { label: 'A3', of: '3' }, grid: { columns: 1 }, reserve_px: 152, used_px: 0, jump_in: null, segment: null, regions: [] }
    ],
    ...overrides
  };
}

const drawn = { labels: ['A1', 'A2', 'A3'], count: 3 };

describe('invariant 1: every block accounted', () => {
  it('passes a plan whose lead body is printed, excluded or unresolved', () => {
    expect(checkAccounting(cleanPlan(), SCOPE).findings).toEqual([]);
  });

  it('names the item and the block a plan left in none of the three', () => {
    const plan = cleanPlan();
    const body = plan.pages[1].regions[0].blocks.body as { block: number }[];
    plan.pages[1].regions[0].blocks.body = body.filter((row) => row.block !== 4);
    const { findings } = checkAccounting(plan, SCOPE);
    expect(findings.map((row) => row.code)).toEqual(['plan.block-unaccounted']);
    expect(findings[0]).toMatchObject({ item: 'item-00', block: 4, scope: SCOPE });
    expect(findings[0].detail).toContain('item-00 block 4 of 6');
  });

  it('passes an excluded block and an unresolved block, and fails the plan\'s own sums', () => {
    const excluded = cleanPlan();
    (excluded.pages[1].regions[0].blocks.body as { block: number }[]).splice(3, 1);
    excluded.exclusions = [{ kind: 'lede', start: 4, end: 5, blocks: 1 }];
    expect(checkAccounting(excluded, SCOPE).findings).toEqual([]);

    const unresolved = cleanPlan();
    (unresolved.pages[1].regions[0].blocks.body as { block: number }[]).splice(3, 1);
    unresolved.unresolved = [{ at: 4, reason: { kind: 'exclusion', code: 'exclusion.unresolved', params: { block: 4 } } }];
    expect(checkAccounting(unresolved, SCOPE).findings).toEqual([]);

    const short = cleanPlan({ accounting: { lede: { source: 6, printed: 5, excluded: 0 } } });
    const { findings } = checkAccounting(short, SCOPE);
    expect(findings.map((row) => row.code)).toEqual(['plan.accounting-sums']);
    expect(findings[0]).toMatchObject({ kind: 'lede', source: 6, printed: 5 });
  });

  it('reports a hole in an item whose segmentation the plan does not publish as a note, not a loss', () => {
    const plan = cleanPlan();
    // A fourth page carries a second story, which the plan gives no segmentation for.
    plan.pages.push({
      number: 4, item: 'item-09', role: 'reading', folio: { label: 'A4' },
      grid: { columns: 2 }, reserve_px: 130, used_px: 400, jump_in: null,
      segment: null, pictures: [],
      regions: [{ role: 'continuation', blocks: { title: 'Another story', body: [paragraph(2), paragraph(4)] } }]
    });
    const { findings, notes } = checkAccounting(plan, SCOPE);
    expect(findings).toEqual([]);
    const note = notes.find((row) => row.code === 'plan.accounting-headless-item');
    expect(note).toMatchObject({ item: 'item-09', blocks: [0, 1, 3] });
    expect(note?.detail).toContain('publishes no segmentation');
  });
});

describe('invariant 2: reading order, and a continuation drawn once', () => {
  it('passes a plan whose drawn blocks never go backwards', () => {
    expect(checkReadingOrder(cleanPlan(), SCOPE).findings).toEqual([]);
  });

  it('fails a backstep the row does not explain, and records the one it does', () => {
    // Page one prints blocks 0-3 and 6; block 4 was pushed to page two, which is what the paper
    // records on the row itself (`deferred_from_page`).
    const moved = () => {
      const plan = cleanPlan();
      plan.pages[0].regions[0].blocks.body = [paragraph(0), paragraph(1), paragraph(2), paragraph(3), paragraph(6)];
      plan.pages[1].regions[0].blocks.body = [{ ...paragraph(4), deferred_from_page: 1 }, paragraph(5)];
      return plan;
    };
    const stated = moved();
    const recorded = checkReadingOrder(stated, SCOPE);
    expect(recorded.findings).toEqual([]);
    expect(recorded.recorded.map((row) => row.code)).toEqual(['plan.block-deferred']);

    const silent = moved();
    silent.pages[1].regions[0].blocks.body[0] = paragraph(4);
    const { findings } = checkReadingOrder(silent, SCOPE);
    expect(findings.map((row) => row.code)).toEqual(['plan.reading-order']);
    expect(findings[0]).toMatchObject({ item: 'item-00', page: 2, block: 4, after_block: 6 });
  });

  it('fails a block drawn twice and a part that draws nowhere', () => {
    const twice = cleanPlan();
    twice.pages[1].regions[0].blocks.body = [paragraph(1, { index: 2, of: 2 }), paragraph(1, { index: 2, of: 2 }), paragraph(2), paragraph(3), paragraph(4), paragraph(5)];
    expect(checkReadingOrder(twice, SCOPE).findings.map((row) => row.code)).toContain('plan.block-drawn-twice');

    const lost = cleanPlan();
    lost.pages[1].regions[0].blocks.body = [paragraph(2), paragraph(3), paragraph(4), paragraph(5)];
    const { findings } = checkReadingOrder(lost, SCOPE);
    expect(findings.map((row) => row.code)).toContain('plan.block-part-missing');
    expect(findings[0]).toMatchObject({ item: 'item-00', block: 1, of: 2, missing: [2] });
  });
});

describe('invariant 3: page identity', () => {
  it('passes a plan whose opening page draws the piece\'s own head', () => {
    expect(checkHeads(cleanPlan(), SCOPE).findings).toEqual([]);
  });

  it('fails a page that opens a piece and draws no head, and one that draws another piece\'s head', () => {
    const headless = cleanPlan();
    headless.pages[0].regions[0].blocks.title = '';
    expect(checkHeads(headless, SCOPE).findings.map((row) => row.code)).toEqual(['plan.opening-head-missing']);

    const wrong = cleanPlan();
    wrong.pages[0].regions[0].blocks.title = 'Ferry timetable returns';
    const { findings } = checkHeads(wrong, SCOPE);
    expect(findings.map((row) => row.code)).toEqual(['plan.head-names-another']);
    expect(findings[0]).toMatchObject({ page: 1, label: 'A1' });
    expect(findings[0].expected).toEqual(['The gauge and the wall']);
  });

  it('fails a page carrying two placements when both heads name the same piece', () => {
    const one = cleanPlan();
    one.pages[1].regions = [
      { role: 'continuation', span: 12, blocks: { title: 'The gauge and the wall', body: [paragraph(2), paragraph(3)] } },
      { role: 'continuation', span: 6, blocks: { title: 'The gauge and the wall', body: [paragraph(4), paragraph(5)] } }
    ];
    expect(checkHeads(one, SCOPE).findings.map((row) => row.code)).toEqual(['plan.head-collapsed']);

    const two = cleanPlan();
    two.pages[1].regions = [
      { role: 'continuation', span: 12, blocks: { title: 'The gauge and the wall', body: [paragraph(2), paragraph(3)] } },
      { role: 'continuation', span: 6, blocks: { title: 'Ferry timetable returns', body: [paragraph(4), paragraph(5)] } }
    ];
    expect(checkHeads(two, SCOPE).findings).toEqual([]);
  });

  it('reads the drawn heads when the browser supplied them, not the plan\'s own title', () => {
    const plan = cleanPlan();
    plan.pages[0].regions[0].blocks.title = 'The gauge and the wall';
    const findings = checkHeads(plan, SCOPE, [{ heads: [] }, { heads: [] }, { heads: [] }]).findings;
    expect(findings.map((row) => row.code)).toEqual(['plan.opening-head-missing']);
  });
});

describe('invariant 4: the page count and the close page', () => {
  it('passes a plan whose stated pages are the pages the reader drew', () => {
    expect(checkPageCount(cleanPlan(), SCOPE, drawn).findings).toEqual([]);
  });

  it('fails a plan whose pages are not the pages drawn, and a close page with no sheet', () => {
    const short = checkPageCount(cleanPlan(), SCOPE, { labels: ['A1', 'A2'], count: 2 });
    expect(short.findings.map((row) => row.code)).toEqual(expect.arrayContaining(['plan.page-count', 'plan.close-not-drawn']));
    expect(short.findings.find((row) => row.code === 'plan.close-not-drawn')).toMatchObject({ page: 3, label: 'A3' });
    expect(short.close_page).toEqual({ page: 3, label: 'A3' });
  });

  it('is incomplete, not a pass, when no browser said how many pages it drew', () => {
    const { findings, notes } = checkPageCount(cleanPlan(), SCOPE, null);
    expect(findings).toEqual([]);
    expect(notes.map((row) => row.code)).toEqual(['plan.page-count-unmeasured']);
  });
});

describe('invariant 5: the edition\'s free space', () => {
  it('sums capacity minus used over the pages with regions, and states its unit', () => {
    const free = freeSpace(cleanPlan(), SCOPE);
    // front: (880 - 300) * 1 - 560 = 20; reading: (880 - 130) * 2 - 700 = 800; the close page holds no regions.
    expect(free).toMatchObject({ pages: 2, capacity_px: 2080, used_px: 1260, free_px: 820 });
    expect(free.unit).toContain('px');
  });

  it('reports a plan whose free space rose as an advisory note, and never fails it', () => {
    // A rise in Σ free is conserved only under this move's assumptions — same candidate, same
    // constraints, a page that did not fall — so it reports and leaves the exit code alone. The
    // runner's code is `findings.length ? 1 : 2`; no finding here is the whole claim.
    const tighter = cleanPlan();
    tighter.pages[1].used_px = 1400;
    const fuller = checkPlan(tighter, { name: 'mixed-day', shape: 'a4', reference: cleanPlan(), referenceName: 'reference' });
    expect(fuller.findings).toEqual([]);

    const looser = checkPlan(cleanPlan(), { name: 'mixed-day', shape: 'a4', reference: tighter, referenceName: 'reference' });
    expect(looser.findings).toEqual([]);
    expect(looser.findings.length ? 1 : 2).toBe(2);

    const note = looser.notes.find((row) => row.code === 'plan.free-space-rose');
    expect(note).toBeDefined();
    expect(note).toMatchObject({
      advisory: true,
      scope: 'mixed-day a4',
      free_px: 820,
      reference_free_px: 120,
      rose_px: 700
    });
    expect(note?.unit).toContain('px');
    expect(note?.detail).toContain('unit:');
    expect(note?.detail).toContain('did not fall');
  });

  it('still fails a real defect in the same run, so the advisory cannot hide one', () => {
    const broken = cleanPlan();
    const twice = (broken.pages[1].regions?.[0]?.blocks?.body ?? [])[0];
    if (!twice) throw new Error('the fixture states no body row, so this test would be vacuous');
    broken.pages[1].regions[0].blocks.body = [...broken.pages[1].regions[0].blocks.body, { ...twice }];

    const checked = checkPlan(broken, { name: 'mixed-day', shape: 'a4', reference: cleanPlan(), referenceName: 'reference' });

    expect(checked.findings.map((row) => row.code)).toContain('plan.block-drawn-twice');
    expect(checked.findings.length ? 1 : 2).toBe(1);
  });

  it('does not fail free space that rose because the plan lost a page', () => {
    const fewer = cleanPlan();
    fewer.pages = [fewer.pages[0], { ...fewer.pages[2], number: 2, folio: { label: 'A2' } }];
    fewer.segments = [{ kind: 'lede', start: 0, end: 6, title: 'x', blocks: 6 }];
    const result = checkPlan(fewer, { name: 'mixed-day', shape: 'a4', reference: cleanPlan(), referenceName: 'reference' });
    expect(result.findings.map((row) => row.code)).not.toContain('plan.free-space-rose');
  });

  it('is a number without a comparison when no reference was supplied, and incomplete when unmeasurable', () => {
    const alone = checkPlan(cleanPlan(), { name: 'mixed-day', shape: 'a4' });
    expect(alone.notes.map((row) => row.code)).toContain('plan.free-space-no-reference');
    expect(alone.findings).toEqual([]);

    const noGrid = cleanPlan();
    noGrid.pages[1].grid = null;
    const result = checkPlan(noGrid, { name: 'mixed-day', shape: 'a4', reference: cleanPlan(), referenceName: 'reference' });
    expect(result.notes.map((row) => row.code)).toContain('plan.free-space-unmeasured');
    expect(result.findings).toEqual([]);
  });
});

describe('the editorial report', () => {
  const observations = [
    { page: 1, column_lines: [30], drawn_columns: 1 },
    { page: 2, column_lines: [35, 12], drawn_columns: 2 },
    { page: 3, column_lines: [], drawn_columns: 1 }
  ];

  it('never returns a pass, and names the page it is talking about', () => {
    const report = editorialReport(cleanPlan(), { name: 'mixed-day', shape: 'a4', observations });
    expect(report.note).toContain('never fails a build');
    const answers = Object.values(report.asks).map((ask) => ask.answer);
    expect(answers).not.toContain('pass');
    expect(JSON.stringify(report.asks)).not.toMatch(/"pass"/);
    expect(report.pages[1].scope).toBe('page 2 of mixed-day a4');
    expect(report.pages.map((page) => page.movement)).toEqual(['showcase', 'deeper', 'close']);
  });

  it('reads a continuation that stops with room left as a gap, not as a pass', () => {
    const plan = cleanPlan();
    plan.pages[1].used_px = 200;
    const report = editorialReport(plan, { name: 'mixed-day', shape: 'a4', observations });
    expect(report.pages[1].hole).not.toBeNull();
    expect(report.pages[1].hole?.note).toContain('px short of its room');
    expect(report.asks.continuation_reads_as_immersion.answer).toBe('a gap');
    expect(report.asks.continuation_reads_as_immersion.sentence).toContain('page 2 of mixed-day a4');
  });

  it('is incomplete, never a pass, when the browser measured nothing', () => {
    const report = editorialReport(cleanPlan(), { name: 'mixed-day', shape: 'a4' });
    expect(report.pages.every((page) => !page.measured)).toBe(true);
    expect(report.asks.continuation_reads_as_immersion.answer).toBe('incomplete');
    expect(report.asks.edition_ends.answer).toBe('incomplete');
    expect(report.pages[0].note).toContain('no measurement');
  });

  it('says so when the edition has no close page, and when two pages are the same chunk', () => {
    const plan = cleanPlan();
    plan.pages = [plan.pages[0], plan.pages[1], { ...plan.pages[1], number: 3, folio: { label: 'A3' } }];
    const report = editorialReport(plan, { name: 'mixed-day', shape: 'a4', observations });
    expect(report.asks.edition_ends.answer).toBe('no');
    expect(report.asks.same_chunk.answer).toBe('yes');
    expect(report.asks.same_chunk.sentence).toContain('same story the same way');
  });

  it('answers the four questions in a sentence a person could say aloud', () => {
    const report = editorialReport(cleanPlan(), { name: 'mixed-day', shape: 'a4', observations });
    expect(report.asks.opening_invites.sentence).toBe('A1 opens “The gauge and the wall” and uses 97% of its room; the page opens the paper.');
    expect(report.asks.edition_ends.sentence).toContain('the edition ends on A3');
  });
});

describe('the harness reads only what it was handed', () => {
  it('keeps the mutable slice output out of the modules the tests reach', () => {
    for (const file of ['reader-gap-plan.mjs', 'reader-gap-editorial.mjs', 'reader-gap-core.mjs']) {
      const source = readFileSync(new URL(`../../../scripts/${file}`, import.meta.url), 'utf8');
      // No file system, so no mutable directory can become an input: the caller hands the plan in.
      expect(source).not.toMatch(/node:fs|readFile|readdir/);
    }
  });

  it('reports the plan half through the command line, from two files and no browser', () => {
    const dir = mkdtempSync(join(tmpdir(), 'reader-plan-half-'));
    try {
      const broken = cleanPlan();
      broken.pages[1].regions[0].blocks.body = (broken.pages[1].regions[0].blocks.body as { block: number }[])
        .filter((row) => row.block !== 4);
      const input = join(dir, 'plan-a4.json');
      writeFileSync(input, JSON.stringify(broken));
      const result = spawnSync(process.execPath, ['scripts/reader-gap-check.mjs', input, 'a4', 'estimate', 'http://127.0.0.1:1', '--reference', input], { cwd: new URL('../../../', import.meta.url).pathname, encoding: 'utf8' });
      expect(result.status).toBe(1);
      const report = JSON.parse(result.stdout);
      expect(report.mechanical.findings.map((row: { code: string }) => row.code)).toContain('plan.block-unaccounted');
      expect(report.mechanical.verdict).toBe('fail');
      expect(report.pages).toEqual([]);
      expect(report.editorial.asks.edition_ends.answer).toBe('incomplete');
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

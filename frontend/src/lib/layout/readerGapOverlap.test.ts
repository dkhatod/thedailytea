import { describe, expect, it } from 'vitest';
import { assessPage, findRegionOverflow, findTextOverlap } from '../../../scripts/reader-gap-core.mjs';

/**
 * The two invariants the reader audit was missing.
 *
 * The audit compared body text with the *outer sheet*, so a placement that painted its headline and
 * attribution over the placement below it passed by construction: on `mixed-day` A4 the audit
 * reported 0 mechanical findings while `item-01:4` printed 142.5px of ink into the 67.5px it was
 * given and the next placement started where it ended (2026-11-11 reader review). These are the
 * checks that see it, and each one has a test that makes it red **alone**, because a check that
 * fires for both reasons proves neither.
 */

/** The real A4 numbers, as the browser measured them. */
const A4 = [
  { item: 'item-01:4', role: 'reading', row: '1 / span 3', allocated_px: 67.5, ink_px: 142.5 },
  { item: 'item-02:5', role: 'reading', row: '4 / span 6', allocated_px: 135, ink_px: 219 }
];

/** One line of printed words, as a box. */
const line = (left: number, top: number, text: string) => [left, top, left + 200, top + 12];

describe('one placement fits the rows it was given', () => {
  it('names the placement and both numbers when its ink runs past its rows', () => {
    const { failures, measured } = findRegionOverflow(4, A4);
    expect(measured).toBe(2);
    expect(failures.map((row) => row.code)).toEqual(['reader.region-overflow', 'reader.region-overflow']);
    expect(failures[0]).toMatchObject({
      page: 4, item: 'item-01:4', row: '1 / span 3', allocated_px: 67.5, ink_px: 142.5, over_px: 75
    });
    expect(failures[1]).toMatchObject({ item: 'item-02:5', allocated_px: 135, ink_px: 219, over_px: 84 });
  });

  it('passes a placement whose ink ends inside its rows, and forgives a shared rounding pixel', () => {
    expect(findRegionOverflow(1, [{ item: 'a', allocated_px: 90, ink_px: 89 }]).failures).toEqual([]);
    expect(findRegionOverflow(1, [{ item: 'a', allocated_px: 90, ink_px: 90.4 }]).failures).toEqual([]);
  });

  it('is not a statement about two elements sharing one place', () => {
    // The same overflowing placement, and no collision anywhere: one defect is not the other.
    expect(findTextOverlap(4, []).failures).toEqual([]);
  });
});

describe('no two text-bearing elements share one place', () => {
  it('names both elements, their text prefixes and both rects', () => {
    // A1: an entry of the index line, printed inside the lead's own headline.
    const { failures } = findTextOverlap(1, [
      { text: '· Eight minutes of the harbour at first light A6', tag: 'span', cls: 'text-(--muted)', ancestors: [2], rects: [line(68, 274.8, 'entry')] },
      { text: 'The gauge and the wall', tag: 'h3', cls: 'story-headline', ancestors: [2], rects: [line(68, 280, 'head')] }
    ]);
    expect(failures).toHaveLength(1);
    expect(failures[0]).toMatchObject({
      code: 'reader.text-overlap',
      page: 1,
      a: { text: '· Eight minutes of the harbour a…', element: 'span.text-(--muted)',
        rect: { left: 68, top: 274.8, right: 268, bottom: 286.8 } },
      b: { text: 'The gauge and the wall', element: 'h3.story-headline' }
    });
  });

  it('does not count an element against its own ancestor or descendant', () => {
    // The headline and the body it is inside: containment is layout, not collision.
    const nested = [
      { text: 'The gauge and the wall', tag: 'div', cls: 'placement', ancestors: [], rects: [line(0, 0, 'box')] },
      { text: 'The gauge and the wall', tag: 'h3', cls: 'story-headline', ancestors: [0], rects: [line(0, 0, 'head')] }
    ];
    expect(findTextOverlap(1, nested).failures).toEqual([]);
  });

  it('forgives a shared edge, in either direction', () => {
    const touched = [
      { text: 'first', tag: 'p', cls: 'a', ancestors: [], rects: [[0, 0, 300, 20]] },
      { text: 'second', tag: 'p', cls: 'b', ancestors: [], rects: [[0, 20, 300, 40]] }
    ];
    expect(findTextOverlap(1, touched).failures).toEqual([]);
    const nudged = [
      { text: 'first', tag: 'p', cls: 'a', ancestors: [], rects: [[0, 0, 300, 20.5]] },
      { text: 'second', tag: 'p', cls: 'b', ancestors: [], rects: [[0, 21, 300, 40]] }
    ];
    expect(findTextOverlap(1, nudged).failures).toEqual([]);
  });

  it('is not a statement about a placement being too small for its own ink', () => {
    const wellSized = [{ item: 'item-01:4', allocated_px: 500, ink_px: 140 }];
    expect(findRegionOverflow(4, wellSized).failures).toEqual([]);
  });
});

describe('a page is judged on what the browser saw', () => {
  const measured = {
    plannedColumns: 1,
    drawnColumns: 1,
    columnLines: [12],
    continuedOnNextPage: false,
    overflowPx: 0,
    regions: [{ item: 'a', allocated_px: 90, ink_px: 80 }],
    entries: [{ text: 'a headline', tag: 'h3', cls: 'story-headline', ancestors: [], rects: [line(0, 0, 'a')] }]
  };

  it('passes a page whose placements fit and whose elements do not collide', () => {
    expect(assessPage({ page: 1, ...measured }).mechanical).toBe('pass');
  });

  it('fails the real A4 page on both of its overflowing placements', () => {
    const result = assessPage({ page: 4, ...measured, regions: A4 });
    expect(result.mechanical).toBe('fail');
    expect(result.failures.map((row) => row.code)).toEqual(['reader.region-overflow', 'reader.region-overflow']);
    expect(result.evidence.regions_measured).toBe(2);
  });

  it('fails the real A1 page on the index line printed over the lead', () => {
    const result = assessPage({ page: 1, ...measured, entries: [
      { text: '· Six places open before seven A8', tag: 'span', cls: 'entry', ancestors: [], rects: [[68, 100, 400, 112]] },
      { text: 'The gauge and the wall', tag: 'h3', cls: 'story-headline', ancestors: [], rects: [[68, 104, 560, 160]] }
    ] });
    expect(result.mechanical).toBe('fail');
    expect(result.failures.map((row) => row.code)).toEqual(['reader.text-overlap']);
  });

  it('says incomplete, never pass, when a placement was not observed', () => {
    expect(assessPage({ page: 1, ...measured, regions: undefined }).mechanical).toBe('incomplete');
    expect(assessPage({ page: 1, ...measured, regions: [] }).mechanical).toBe('incomplete');
    expect(assessPage({ page: 1, ...measured, entries: undefined }).mechanical).toBe('incomplete');
    // A placement whose numbers the browser did not fill in is not a placement it measured.
    expect(assessPage({ page: 1, ...measured,
      regions: [{ item: 'a', allocated_px: null, ink_px: null }] }).mechanical).toBe('incomplete');
  });
});

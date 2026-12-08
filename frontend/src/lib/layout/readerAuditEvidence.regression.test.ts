import { describe, expect, it } from 'vitest';
import { assessPage } from '../../../scripts/reader-gap-core.mjs';

/**
 * An independent adversarial check of the audit's evidence boundary. The audit must not turn an
 * unreadable geometry observation into a mechanical pass. These fixtures do not prove that the
 * browser collected all the right elements or that a page is visually composed.
 */
const entry = {
  text: 'A headline', tag: 'h3', cls: 'story-headline', ancestors: [] as number[],
  rects: [[10, 10, 110, 30]]
};
const complete = {
  page: 4, plannedColumns: 2, drawnColumns: 2, columnLines: [10, 9],
  continuedOnNextPage: false, overflowPx: 0,
  regions: [{ item: 'item-01:4', allocated_px: 90, ink_px: 80 }],
  entries: [entry]
};

describe('the audit does not pass invalid browser geometry', () => {
  it('passes a genuinely measured, non-overlapping placement', () => {
    expect(assessPage(complete).mechanical).toBe('pass');
  });

  it.each([
    ['a truncated line rectangle', [[10, 10, 110]]],
    ['a non-finite right edge', [[10, 10, Number.NaN, 30]]],
    ['a reversed horizontal rectangle', [[110, 10, 10, 30]]],
    ['a reversed vertical rectangle', [[10, 30, 110, 10]]]
  ])('reports incomplete for %s instead of treating it as measured', (_name, rects) => {
    const result = assessPage({ ...complete, entries: [{ ...entry, rects }] });
    expect(result.mechanical).toBe('incomplete');
  });

  it.each([
    ['unreadable line first', [[10, 10, Number.NaN, 30], [10, 40, 110, 60]]],
    ['unreadable line last', [[10, 40, 110, 60], [10, 10, Number.NaN, 30]]]
  ])('reports incomplete when one of several lines is unreadable: %s', (_name, rects) => {
    const result = assessPage({ ...complete, entries: [{ ...entry, rects }] });
    expect(result.mechanical).toBe('incomplete');
    expect(result.unmeasured).toHaveLength(1);
  });

  it('does not let a broken sibling erase a genuine collision', () => {
    const collision = { ...entry, text: 'A second headline', rects: [[20, 15, 120, 35]] };
    const broken = { ...entry, text: 'Not measured', rects: [[1, 2, Number.NaN, 4]] };
    const result = assessPage({ ...complete, entries: [entry, collision, broken] });
    expect(result.mechanical).toBe('fail');
    expect(result.failures.some((finding) => finding.code === 'reader.text-overlap')).toBe(true);
  });
});

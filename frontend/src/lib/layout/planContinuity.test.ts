import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from './fromPlan';

/**
 * The reader must receive the story once, in order. These fixtures do not read
 * the mutable local slice output or use the adapter to construct expectations.
 */
const first = 'A heron waits beside the quiet harbour.';
const second = 'The ferry returns before the evening rain.';
const paragraph = `${first} ${second}`;
const grid = {
  columns: 2,
  column_w: 316,
  gutter: 24,
  measure_w: 656,
  characters: 42
};

function planWithBodies(bodies: Array<Array<{ kind: string; text: string; block: number; part?: { index: number; of: number; split_after_lines: number; lines: number } }>>): Plan {
  return {
    geometry: { page_w: 794, page_h: 1123, content_w: 658, content_h: 881, line_px: 27, font_px: 18 },
    pages: bodies.map((body, index) => ({
      number: index + 1,
      role: 'reading',
      item: 'story',
      grid,
      regions: [{ continued: index > 0, blocks: { body } }]
    }))
  };
}

function readerText(plan: Plan): string {
  const { edition } = editionFromPlan(plan);
  return edition.items
    .flatMap((item) => item.body ?? [])
    .filter((block) => block.kind === 'paragraph')
    .map((block) => block.text)
    .join(' ');
}

describe('plan-to-reader story continuity', () => {
  it('keeps distinct consecutive paragraphs in order', () => {
    const plan = planWithBodies([
      [{ kind: 'paragraph', block: 0, text: first }],
      [{ kind: 'paragraph', block: 1, text: second }]
    ]);
    expect(readerText(plan)).toBe(paragraph);
  });

  it('prints a paragraph split across two pages once, not twice', () => {
    // surface_plan states the full source text on both pages and identifies
    // the fragments with part metadata. The source is the independent oracle.
    const plan = planWithBodies([
      [{ kind: 'paragraph', block: 0, text: paragraph, part: { index: 1, of: 2, split_after_lines: 1, lines: 1 } }],
      [{ kind: 'paragraph', block: 0, text: paragraph, part: { index: 2, of: 2, split_after_lines: 1, lines: 1 } }]
    ]);
    expect(readerText(plan)).toBe(paragraph);
  });
});

/**
 * The plan → reader adapter: pure, and it refuses rather than invents (TASK-DK0310).
 *
 * Two tests carry the claim. The first builds a plan by hand — two pages, a one-column
 * front and a two-column reading page, the shape Phase B emits — and asserts the DTO the
 * reader receives: one section per story, one item per page that prints, a placement whose
 * columns are the page's own, and lines derived from the page's measure rather than from a
 * number the plan does not have.
 *
 * The second is the refusal: a plan page with no `grid` throws `PlanRefusal` naming the
 * page, because a fabricated grid would draw a paper the plan did not compose. That is the
 * exact shape of the artifacts written before Phase B, so the refusal is a real case.
 */
import { describe, expect, it } from 'vitest';
import { editionFromPlan, pageLabel, PlanRefusal, type Plan } from './fromPlan';
import { pageBox } from './page';

const GRID = (columns: number, columnW: number, gutter: number, measure: number) => ({
  columns,
  column_w: columnW,
  gutter,
  measure_w: measure,
  characters: columns > 1 ? 42.2 : 62,
  span: 12
});

function plan(overrides: Partial<Plan> = {}): Plan {
  return {
    schema: 1,
    title: 'The Daily Tea',
    geometry: {
      format: 'a4',
      page_w: 793.7,
      page_h: 1122.5,
      content_w: 657.64,
      content_h: 880.96,
      line_px: 27,
      font_px: 18,
      columns: 2,
      gutter: 24,
      text_w: 657.64
    },
    lead: { item: 'item-00', title: 'On having zero motion' },
    held: [{ item: 'item-12', title: 'The states come for OpenAI', reason: { kind: 'held', code: 'held.needs-block', params: {} } }],
    pages: [
      {
        number: 1,
        role: 'front',
        item: 'item-00',
        opens: true,
        running_title: 'On having zero motion',
        section: 'The Daily Tea',
        grid: GRID(1, 465, 0, 465) as never,
        regions: [
          {
            role: 'lead',
            span: 12,
            blocks: {
              title: 'On having zero motion',
              label: null,
              kind: 'section',
              source: 'The Harbour Gazette',
              body: [
                { kind: 'paragraph', text: 'A sentence of the story '.repeat(6), block: 0 },
                { kind: 'heading', text: 'Following', block: 1 }
              ]
            }
          }
        ]
      },
      {
        number: 2,
        role: 'reading',
        item: 'item-00',
        continued_from_page: 1,
        running_title: 'On having zero motion',
        section: 'The Daily Tea',
        grid: GRID(2, 316.82, 24, 657.64) as never,
        regions: [
          {
            role: 'continuation',
            span: 12,
            continued: true,
            blocks: {
              title: '',
              label: null,
              kind: 'section',
              source: '',
              body: [{ kind: 'paragraph', text: 'The rest of the story. '.repeat(40), block: 2 }]
            }
          }
        ]
      }
    ],
    ...overrides
  };
}

describe('editionFromPlan', () => {
  it('gives the reader one page per plan page, each with its own grid', () => {
    const { edition, notes } = editionFromPlan(plan());
    expect(edition.pageCount).toBe(2);
    expect(pageLabel(0)).toBe('A1');
    expect(pageLabel(1)).toBe('A2');

    // Falsifier 1: every page's columns, gutter and measure are the plan's own.
    const front = pageBox(edition, 'A1');
    const reading = pageBox(edition, 'A2');
    expect(front).toMatchObject({ columns: 1, gutter_px: 0, content_width_px: 465 });
    expect(reading).toMatchObject({ columns: 2, gutter_px: 24, content_width_px: 657.64 });
    // The edition's own number still answers for a page that states none.
    expect(pageBox(edition)).toMatchObject({ columns: 1 });

    expect(notes.rowsAreEstimated).toBe(true);
    expect(notes.sectionsAreStories).toBe(true);
  });

  it('maps a page to one placed item whose rows are the page it printed', () => {
    const { edition } = editionFromPlan(plan());
    expect(edition.items).toHaveLength(2);
    const [first, second] = edition.items;
    expect(first.placement).toMatchObject({ page: 'A1', col: 0, colSpan: 1, part: 1 });
    expect(first.title).toBe('On having zero motion');
    expect(first.body?.map((block) => block.kind)).toEqual(['paragraph', 'heading']);
    // Lines come from the page's own measure: 1 column at 62 characters.
    expect(first.placement?.lines).toBeGreaterThan(1);
    expect(second.placement).toMatchObject({ page: 'A2', colSpan: 2, part: 2, continuedFromPage: 'A1' });
    expect(second.placement?.lines).toBeGreaterThan(first.placement?.lines ?? 0);
    // One section per story, titled with the story's own running title.
    expect(edition.layout.sections.map((section) => section.title)).toEqual([
      'On having zero motion'
    ]);
    // What the plan held back is stated, not dropped.
    expect(edition.items.some((item) => item.title === 'The states come for OpenAI')).toBe(false);
  });

  it('refuses a page with no grid instead of inventing columns', () => {
    const broken = plan();
    broken.pages[1] = { ...broken.pages[1], grid: null };
    expect(() => editionFromPlan(broken)).toThrow(PlanRefusal);
    try {
      editionFromPlan(broken);
    } catch (error) {
      expect((error as PlanRefusal).code).toBe('grid-missing');
      expect((error as PlanRefusal).message).toContain('page 2 (A2)');
    }
  });

  it('refuses a plan with no pages and a plan with no box', () => {
    expect(() => editionFromPlan(plan({ pages: [] }))).toThrow(/pages-missing/);
    expect(() => editionFromPlan(plan({ geometry: { page_w: 0, page_h: 0, content_w: NaN, content_h: 0, line_px: 0, font_px: 0 } }))).toThrow(
      /geometry-missing/
    );
  });

  it('names the pages that print nothing rather than drawing an empty sheet', () => {
    const sparse = plan();
    sparse.pages[1] = { ...sparse.pages[1], regions: [] };
    const { notes } = editionFromPlan(sparse);
    expect(notes.emptyPages).toEqual([2]);
  });

  it('carries the box the plan charged for a picture, and its plate', () => {
    // A picture the plan charged 350.8 x 350.8 printed at 105.6 x 132.0: nothing read `height_px`
    // (docs/studies/image-and-masthead-evidence.md §3, §4). The row states both numbers, so the
    // row is the one author of the box; a row that states none carries no box and keeps the old
    // float rather than inventing a height.
    const charged = plan();
    charged.pages[0] = {
      ...charged.pages[0],
      regions: [
        {
          ...charged.pages[0].regions![0],
          blocks: {
            ...charged.pages[0].regions![0].blocks!,
            body: [
              { kind: 'image', url: 'https://example.test/plate.jpg', block: 0, plate: true, height_px: 350.8, width_px: 350.8 },
              { kind: 'image', url: 'https://example.test/bare.jpg', block: 1 }
            ]
          }
        }
      ]
    };
    const { edition } = editionFromPlan(charged);
    const [plate, bare] = edition.items[0].body ?? [];
    expect(plate).toMatchObject({ kind: 'image', box: { width: 350.8, height: 350.8 }, plate: true });
    expect(bare).toMatchObject({ kind: 'image', box: undefined, plate: false });
  });

  it('states no date when the plan states none', () => {
    // No plan carries a date, so the dateline said `THURSDAY, JANUARY 1, 1970` on every plan edition
    // (docs/studies/image-and-masthead-evidence.md §4). A stored edition still passes its own.
    expect(editionFromPlan(plan()).edition.localDate).toBe('');
  });
});

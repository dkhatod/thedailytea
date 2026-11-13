/**
 * Plate cost mismatch: the rows a declared plan plate box is charged (TASK-DK0360, RED
 * characterization, test-only — the source is not fixed here).
 *
 * The plan states the box it charged each picture in page pixels (`width_px`/`height_px`,
 * `fromPlan.ts:PlanRow`); the reader draws that box (`PlacedSheet.svelte` StoryPlate/figure:
 * "the box the plan charged", `types.ts` BodyBlock.box: "The sheet draws it."). So a plate's
 * drawn height is its declared box height. The adapter's cost model (`fromPlan.ts:linesOf`,
 * image branch) ignores the box and charges the width-based fallback instead: a 4:5 cut at a
 * third of the column width, in rows. When the declared box is taller than that cut, the sheet
 * reserves fewer rows than the plate draws, and the plate spills past its reserved space
 * (clipping on the A1/A13 probes: drawn 484.5px, charged 135px on the real reading grid).
 *
 * Units throughout: `width_px`, `height_px`, `line_px` are page pixels; rows are the sheet's
 * row unit, one row = `line_px` px. The fixture grid is the real A4 reading page of
 * `fromPlan.test.ts`: 2 columns, column_w 316.82px, line_px 27px — where the width-based
 * fallback is 5 rows = 135px.
 *
 * The sound claim asserted: a declared plate box must be charged at least the rows its drawn
 * height occupies — a minimum, not an equality, because drawn rows never must equal reserved
 * rows (unused space is valid, and the fix's resizing policy is not decided). The controls:
 * a declared box *shorter* than the fallback (the overcharge direction, valid air — must hold
 * now and after the fix; if it fails, the assertion itself is unsound) and a plate with no
 * declared box (the fallback is both the draw and the only model — pinned so the fix does not
 * move the legacy path).
 *
 * What this file does NOT claim: no browser, no slice surface, no stored plan (the
 * 2aa0f6f8/25ed6e73 probes ran on dirty trees; this is a synthetic clean-checkout regression),
 * no owner resizing threshold is encoded (bounded resizing is permitted, no bounds chosen),
 * and a larger charged row alone does not prove the sheet fits — that needs a same-surface
 * reader measurement.
 *
 * Each body holds exactly one block on purpose: the adapter divides its line estimate by the
 * column count only for a body of more than one block (`fromPlan.ts`), so a lone plate isolates
 * the plate branch from the column division.
 */
import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from './fromPlan';

/** The real A4 reading geometry and 2-column grid, from `fromPlan.test.ts`. */
const LINE_PX = 27;
const COLUMN_W = 316.82;

/**
 * The width-based fallback `linesOf` charges when the plan states no box (4:5 cut at a third
 * of the column width). On the real grid: round((316.82/3 * 1.25) / 27) = 5 rows = 135px.
 */
function widthBasedFallbackRows(columnW: number, linePx: number): number {
  return Math.max(1, Math.round(((columnW / 3) * 1.25) / linePx));
}

/** One reading page, one placement, the body rows in the order given. */
function planWithBodyRows(rows: Record<string, unknown>[]): Plan {
  return {
    schema: 1,
    title: 'The Daily Tea',
    geometry: {
      format: 'a4',
      page_w: 793.7,
      page_h: 1122.5,
      content_w: 657.64,
      content_h: 880.96,
      line_px: LINE_PX,
      font_px: 18,
      columns: 2,
      gutter: 24,
      text_w: 657.64
    },
    lead: { item: 'item-00', title: 'Plate cost' },
    pages: [
      {
        number: 1,
        role: 'reading',
        item: 'item-00',
        running_title: 'Plate cost',
        section: 'The Daily Tea',
        grid: {
          columns: 2,
          column_w: COLUMN_W,
          gutter: 24,
          measure_w: 657.64,
          characters: 42.2,
          span: 12
        } as never,
        regions: [
          {
            role: 'lead',
            span: 12,
            blocks: {
              // No title: the head prices as the attribution alone, so the placement box is
              // head row + the plate's own charged rows + the paragraph gap — nothing else.
              title: '',
              label: null,
              kind: 'section',
              source: '',
              body: rows as never
            }
          }
        ]
      }
    ]
  };
}
/** The single-plate body the first three cases price. */
function planWithPlateRow(row: Record<string, unknown>): Plan {
  return planWithBodyRows([row]);
}

describe('plan plate cost (declared box vs width-based charge)', () => {
  it('charges a declared plate box at least the rows its drawn height occupies', () => {
    // Defect case. The declared box is 484.5px tall — the height the A1 probe plate actually
    // drew — while the width-based fallback charges 5 rows = 135px on this grid. The reader
    // draws the 484.5px box inside the reserved space, so the reservation must cover it.
    const drawnPx = 484.5;
    const { edition } = editionFromPlan(
      planWithPlateRow({
        kind: 'image',
        url: 'https://example.test/tall-plate.jpg',
        block: 0,
        plate: true,
        width_px: 386.6,
        height_px: drawnPx
      })
    );
    const [item] = edition.items;
    // Fixture self-check: the row's declared box reached the reader model as a box, not a float.
    expect(item.body?.[0]).toMatchObject({
      kind: 'image',
      box: { width: 386.6, height: drawnPx }
    });
    const placement = item.placement;
    expect(placement).toBeDefined();
    // The body rows are the plate branch's own charge, in rows (1 row = LINE_PX px).
    const chargedRows = placement!.lines ?? 0;
    // 484.5 / 27 = 17.94 -> 18 rows needed; the width-based fallback charges 5 (135px) here.
    const neededRows = Math.ceil(drawnPx / LINE_PX);
    expect(chargedRows).toBeGreaterThanOrEqual(neededRows);
    // The placement box the sheet allocates prices the same plate in px.
    expect((placement!.rowSpan ?? 0) * LINE_PX).toBeGreaterThanOrEqual(drawnPx);
  });

  it('a declared box shorter than the fallback is covered by the charge (control)', () => {
    // Control, must hold now and after the fix. The declared box is 90px, shorter than the
    // 135px fallback cut, so the width-based charge over-covers: that is valid air, not a
    // defect. If this case failed, the coverage assertion itself would be unsound, not the
    // adapter. (Smaller declared height, same grid, same row unit: px over rows.)
    const drawnPx = 90;
    const { edition } = editionFromPlan(
      planWithPlateRow({
        kind: 'image',
        url: 'https://example.test/small-figure.jpg',
        block: 0,
        plate: true,
        width_px: 72,
        height_px: drawnPx
      })
    );
    const [item] = edition.items;
    expect(item.body?.[0]).toMatchObject({ kind: 'image', box: { width: 72, height: drawnPx } });
    const placement = item.placement!;
    expect(placement.lines).toBeGreaterThanOrEqual(Math.ceil(drawnPx / LINE_PX)); // 90/27 -> 4
    expect(placement.rowSpan * LINE_PX).toBeGreaterThanOrEqual(drawnPx);
    // And the over-charge stays within the fallback's own price, not a fabricated height.
    expect(placement.lines).toBeLessThanOrEqual(widthBasedFallbackRows(COLUMN_W, LINE_PX));
  });

  it('a declared plate box is not divided by the columns it spans (plate + text)', () => {
    // The A1 shape: a picture and text in one two-column body. The reader lifts the plate
    // above the columns (`plateAndCuts`) and draws the whole box there; only the text is
    // set into the columns. Dividing the plate's rows by the column count (the adapter's
    // multicol rule for `linesOf`) would reserve a fraction of the figure the sheet must
    // cover: on this grid the fallback is 5 rows, halved to 3 (81px) against 484.5px drawn.
    // The plate's charged rows must hold its full drawn height in a mixed body too.
    const drawnPx = 484.5;
    const { edition } = editionFromPlan(
      planWithBodyRows([
        {
          kind: 'image',
          url: 'https://example.test/tall-plate.jpg',
          block: 0,
          plate: true,
          width_px: 386.6,
          height_px: drawnPx
        },
        {
          kind: 'paragraph',
          text: 'The story runs on beside and beneath the figure it opens with, and the sheet reserves the rows the two of them draw. It keeps printing the story the plan opened, line after line, until the page it set ends where the plan set it to end.',
          block: 1
        }
      ])
    );
    const [item] = edition.items;
    expect(item.body?.[0]).toMatchObject({
      kind: 'image',
      box: { width: 386.6, height: drawnPx }
    });
    const placement = item.placement!;
    const chargedRows = placement.lines ?? 0;
    // The plate alone needs 18 rows; the text adds rows on top, never replaces them.
    expect(chargedRows).toBeGreaterThanOrEqual(Math.ceil(drawnPx / LINE_PX) + 1);
    expect(placement.rowSpan * LINE_PX).toBeGreaterThanOrEqual(drawnPx);
  });
  it('a plate the plan states no box for keeps the width-based fallback (control)', () => {
    // Control, must hold now and after the fix: with no declared box there is no box to draw
    // — the reader draws the legacy float, the 4:5 cut at a third of the column width — and
    // that same draw is the only model the price can use. Pin the fallback the adapter
    // implements so the declared-box fix does not move the no-box path.
    const { edition } = editionFromPlan(
      planWithPlateRow({ kind: 'image', url: 'https://example.test/bare.jpg', block: 0 })
    );
    const [item] = edition.items;
    expect(item.body?.[0]).toMatchObject({ kind: 'image', box: undefined });
    expect(item.placement?.lines).toBe(widthBasedFallbackRows(COLUMN_W, LINE_PX)); // 5 rows
  });
});

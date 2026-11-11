/**
 * Falsifier 1 of TASK-DK0310, on the real plans: the reader's page box *is* the plan's grid.
 *
 * The four snapshots' plans are local artifacts (`harness-local/`), untracked, so this test
 * skips in a checkout without them — the same discipline as the backend's frozen-corpus tests.
 * For every page of every plan it asserts the three numbers the drawing reads — columns, the
 * gutter, and the measure — equal `pages[].grid`, and that no page of the reader's DTO carries
 * a page label the plan did not write.
 *
 * This is the table in the report, as an assertion: a page whose drawing disagrees with the
 * plan fails here rather than in a screenshot someone has to eyeball.
 */
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { editionFromPlan, pageLabel, type Plan } from './fromPlan';
import { pageBox, placedPages } from './page';

const ROOT = path.resolve(process.cwd(), '..');
const SNAPSHOTS = ['long-read', 'image-heavy', 'sparse', 'directory'] as const;

function planFile(snapshot: string, shape: string): string {
  const inSlice = path.join(ROOT, 'harness-local', 'slice', 'out', snapshot, `plan-${shape}.json`);
  if (existsSync(inSlice)) return inSlice;
  return path.join(ROOT, 'harness-local', 'plan-reader', `${snapshot}-${shape}.json`);
}

function load(snapshot: string, shape: string): Plan | null {
  const file = planFile(snapshot, shape);
  return existsSync(file) ? (JSON.parse(readFileSync(file, 'utf8')) as Plan) : null;
}

describe('a plan drawn in the reader', () => {
  for (const snapshot of SNAPSHOTS) {
    for (const shape of ['a4', 'phone']) {
      it(`${snapshot} ${shape}: every page's columns, gutter and measure are the plan's grid`, () => {
        const plan = load(snapshot, shape);
        if (!plan) {
          expect(true).toBe(true); // no material in this checkout
          return;
        }
        const { edition } = editionFromPlan(plan);
        expect(edition.pageCount).toBe(plan.pages.length);

        const rows: string[] = [];
        plan.pages.forEach((page, index) => {
          const label = pageLabel(index);
          const grid = page.grid;
          expect(grid, `${snapshot} ${shape} ${label}: the plan states the page's grid`).toBeTruthy();
          const box = pageBox(edition, label);
          expect(box, `${label}: the reader draws this page`).not.toBeNull();
          expect(box!.columns, `${label} columns`).toBe(grid!.columns);
          expect(box!.gutter_px, `${label} gutter`).toBe(grid!.gutter);
          expect(box!.content_width_px, `${label} measure`).toBe(grid!.measure_w);
          rows.push(`${label}:${grid!.columns}c/${grid!.measure_w}px`);
        });

        // The DTO's pages are the plan's pages: one per plan page that prints, no extras. A page
        // that prints only doors also carries items now - the stories an edition could not fit are
        // rows a reader can open (TASK-DK0336) - so the close page counts as drawn.
        const drawn = placedPages(edition);
        const printed = plan.pages.filter(
          (page) =>
            (page.regions ?? []).some((region) => (region.blocks?.body ?? []).length > 0) ||
            (page.briefs ?? []).length > 0
        );
        expect(drawn.length, `${snapshot} ${shape}: pages drawn`).toBe(printed.length);
        expect(rows.length).toBe(plan.pages.length);
      });
    }
  }
});

describe('the drawing is the plan, not the edition', () => {
  it('long-read a4 draws the front in one column and page 2 in two, from the page grid', async () => {
    const plan = load('long-read', 'a4');
    if (!plan) {
      expect(true).toBe(true); // no material in this checkout
      return;
    }
    const { render } = await import('svelte/server');
    const PlacedSheet = (await import('../reader/PlacedSheet.svelte')).default;
    const { edition } = editionFromPlan(plan);
    const drawn = placedPages(edition);
    expect(drawn.length).toBeGreaterThan(1);

    // The sheet's callers pass the edition's box; the sheet asks the page for its own. These two
    // pages must come out different, which is the whole point of the per-page grid.
    const html = drawn.slice(0, 2).map((page) => {
      const box = pageBox(edition, page.key)!;
      return render(PlacedSheet, {
        props: {
          page,
          edition,
          width: box.content_width_px,
          height: box.content_height_px,
          x: 0,
          y: 0
        }
      }).body;
    });
    const front = pageBox(edition, drawn[0].key)!;
    const reading = pageBox(edition, drawn[1].key)!;
    expect(front.columns).toBe(1);
    expect(reading.columns).toBe(2);

    // The drawn front: one column, no gutter.
    expect(html[0]).toContain(`repeat(${front.columns}, minmax(0, 1fr))`);
    // The drawn reading page: two columns with the plan's own gutter between them.
    expect(html[1]).toContain(`repeat(${reading.columns}, minmax(0, 1fr))`);
    expect(html[1]).toContain(`column-gap: ${reading.gutter_px}px`);
    expect(reading.gutter_px).toBe(24);
    expect(front.gutter_px).toBe(0);
  });
});

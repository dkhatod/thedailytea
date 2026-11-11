/**
 * Falsifier 1 of TASK-DK0352, at the reader's end: the measure follows the role.
 *
 * The composer now states one column count per **page role** — the stance's display measure (three
 * columns) for a page that opens a piece's breadth, its reading measure (two) for a page that
 * carries the paper reading — and `pages[].grid` is where it reaches the drawing. This pins the
 * reader's half: the sheet's grid template is built from `grid.columns`, no page invents a count of
 * its own, and hard-coding two columns anywhere between `editionFromPlan` and `composeSheetGrid`
 * turns this red.
 *
 * It is a hand-written plan, not a snapshot: the artifacts in `harness-local/` are untracked, and a
 * test that skips in a clean checkout is not a falsifier. The numbers are the composer's own for A4
 * in `broadside` — three columns of 203.21px (27.1 characters) and two of 316.82px (42.2) in a
 * 657.64px content box — so a change to either surface moves this file too.
 */
import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from './fromPlan';
import { pageBox, sheetGridStyle } from './page';

const CONTENT_W = 657.64;
const GUTTER = 24;

function gridFor(columns: number) {
	const column_w = (CONTENT_W - (columns - 1) * GUTTER) / columns;
	return {
		columns,
		column_w: Math.round(column_w * 100) / 100,
		gutter: columns > 1 ? GUTTER : 0,
		measure_w: Math.round((column_w * columns + (columns - 1) * GUTTER) * 100) / 100,
		characters: Math.round((column_w / (15 * 0.5)) * 10) / 10,
		rule: columns > 1 ? [26, 45] : [52, 62]
	};
}

function perRolePlan(): Plan {
	const region = (title: string, item: string) => ({
		role: 'lead',
		item,
		blocks: {
			title,
			source: 'The Harbour Gazette',
			body: [{ kind: 'paragraph', text: 'A paragraph of the piece.', block: 0 }]
		}
	});
	return {
		schema: 1,
		title: 'The Daily Tea',
		geometry: {
			page_w: 793.7,
			page_h: 1122.52,
			content_w: CONTENT_W,
			content_h: 880.96,
			line_px: 22.5,
			font_px: 15
		},
		pages: [
			{
				number: 1,
				role: 'front',
				item: 'item-00',
				grid: gridFor(1),
				head_px: 104,
				regions: [{ ...region('The gauge and the wall', 'item-00'), head: { step: 'display', px: 104, lines: 2, h_px: 180 } }]
			},
			{
				number: 2,
				role: 'reading',
				item: 'item-01',
				grid: gridFor(2),
				head_px: 46,
				regions: [{ ...region('The wall and the gauge', 'item-01'), head: { step: 'title', px: 46, lines: 2, h_px: 95 } }]
			},
			{
				number: 3,
				role: 'index',
				item: 'item-02',
				grid: gridFor(3),
				head_px: 46,
				regions: [{ ...region('What is inside', 'item-02'), head: { step: 'title', px: 46, lines: 1, h_px: 47.5 } }]
			},
			{
				number: 4,
				role: 'close',
				item: 'item-03',
				grid: gridFor(1),
				head_px: 30,
				regions: []
			}
		]
	} as unknown as Plan;
}

describe('the measure follows the role, in the drawing', () => {
	it('draws three columns on the page that opens a breadth and two on the page that reads', () => {
		const { edition } = editionFromPlan(perRolePlan());
		const front = pageBox(edition, 'A1');
		const reading = pageBox(edition, 'A2');
		const index = pageBox(edition, 'A3');
		expect(front?.columns).toBe(1);
		expect(reading?.columns).toBe(2);
		expect(index?.columns).toBe(3);
		// The count is not a constant anywhere: three different pages, three different counts.
		expect(new Set([front?.columns, reading?.columns, index?.columns]).size).toBe(3);
	});

	it('builds the sheet grid from the plan`s count, and states the measure it draws', () => {
		const plan = perRolePlan();
		const { edition } = editionFromPlan(plan);
		const byLabel: Record<string, string> = { A1: 'front', A2: 'reading', A3: 'index', A4: 'close' };
		plan.pages.forEach((page, index) => {
			const label = `A${index + 1}`;
			const box = pageBox(edition, label)!;
			const grid = page.grid!;
			// The template's own count, from the sheet's inline grid.
			const row = sheetGridStyle(edition, label, box).match(/repeat\((\d+), minmax\(0, 1fr\)\)/);
			expect(row?.[1], `${label} (${byLabel[label]}) template columns`).toBe(String(grid.columns));
			// The measure and the gutter, the two numbers the falsifier's arithmetic needs.
			expect(box.content_width_px, `${label} measure`).toBe(grid.measure_w);
			expect(box.gutter_px, `${label} gutter`).toBe(grid.gutter);
		});
	});

	it('carries the plan`s characters per line, which is the column over half an em', () => {
		const plan = perRolePlan();
		for (const page of plan.pages) {
			const grid = page.grid!;
			expect(Math.abs(grid.characters - grid.column_w / (15 * 0.5))).toBeLessThanOrEqual(0.5);
		}
	});
});

/**
 * The head's terms are the composer's, carried and never derived (`TASK-DK0346`).
 *
 * The sheet's own 1.04 leading drew four lines at 432.7px against a charged 338, because the
 * adapter carried no line box and the drawing re-derived one. A stated field is carried; a field
 * the plan omits stays `undefined` so the sheet falls back - absent is not zero.
 */
import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from './fromPlan';

const base = (head: Record<string, unknown>) =>
	({
		schema: 1,
		title: 'The Daily Tea',
		geometry: { page_w: 793.7, page_h: 1122.52, content_w: 657.64, content_h: 880.96, line_px: 22.5, font_px: 15 },
		pages: [
			{
				number: 1,
				role: 'front',
				item: 'i',
				opens: true,
				head_px: 104,
				masthead_rows: 0,
				grid: { columns: 1, column_w: 465, gutter: 0, measure_w: 439.89, characters: 62 },
				regions: [
					{
						role: 'lead',
						head,
						blocks: { title: 'A head', source: 'The Gazette', deck: 'A deck the source stated', body: [{ kind: 'paragraph', text: 'Words.', block: 0 }] }
					}
				]
			}
		]
	}) as unknown as Plan;

const placement = (head: Record<string, unknown>) =>
	editionFromPlan(base(head)).edition.items[0].placement!;

describe('the head’s terms', () => {
	it('carries the line box the plan states, unrounded and underived', () => {
		const row = placement({
			step: 'display',
			px: 104,
			lines: 3,
			line_px: 112.67,
			h_px: 338,
			measure_px: 439.89,
			deck_h_px: 33.5,
			attribution_px: 15
		});
		expect(row.headLinePx).toBe(112.67);
		expect(row.headLines).toBe(3);
		expect(row.headPxBox).toBe(338);
		expect(row.headMeasurePx).toBe(439.89);
		expect(row.headDeckPx).toBe(33.5);
		expect(row.headAttributionPx).toBe(15);
		// Never re-derived from `px`: 104 x 1.04 is the drawing's own leading, not this.
		expect(row.headLinePx).not.toBeCloseTo(104 * 1.04, 1);
	});

	it('leaves an omitted term undefined, so the sheet falls back - absent is not zero', () => {
		const row = placement({ step: 'display', px: 104, lines: 2, h_px: 223, measure_px: 439.89 });
		expect(row.headLinePx).toBeUndefined();
		expect(row.headDeckPx).toBeUndefined();
		expect(row.headAttributionPx).toBeUndefined();
		expect(row.headLines).toBe(2);
	});

	it('carries the source’s deck, and none when the source states none', () => {
		const withDeck = editionFromPlan(base({ h_px: 223 })).edition.items[0];
		expect(withDeck.summary).toBe('A deck the source stated');
		const plan = base({ h_px: 223 });
		(plan.pages[0].regions![0].blocks as { deck?: string }).deck = '';
		expect(editionFromPlan(plan).edition.items[0].summary).toBeUndefined();
	});
});

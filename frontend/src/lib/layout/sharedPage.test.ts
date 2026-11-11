/**
 * A page can carry more than one placement (`DK0341`), and each placement's blocks belong to its
 * own item.
 *
 * `collectParts` keyed every region's block parts by `page.item`, and the per-region resolution
 * looked them up the same way - so a second placement (`role: "opening"`, its own `item`, its own
 * body) resolved its rows against the *first* item's body and dropped them. The plan said the page
 * carried two placements; the reader drew one. No plan on disk has such a page yet, so the fixture
 * below is hand-written: a shared page whose second placement is a different item with its own text.
 */
import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from './fromPlan';
import { placedPages } from './page';
import type { EditionItem } from './types';

const SECOND = 'The second placement has its own words and they are not the first item’s.';

/** A drawn item's text rows, in order: what a reader would see. */
const words = (placed: { item: EditionItem } | undefined) =>
	(placed?.item.body ?? []).map((block) => ('text' in block ? block.text : ''));

const SHARED: Plan = {
	schema: 1,
	title: 'The Daily Tea',
	geometry: { page_w: 793.7, page_h: 1122.52, content_w: 657.64, content_h: 880.96, line_px: 22.5, font_px: 15 },
	pages: [
		{
			number: 1,
			role: 'reading',
			item: 'item-00',
			grid: { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 },
			regions: [
				{
					role: 'continuation',
					blocks: {
						title: 'The first item',
						source: 'The Harbour Gazette',
						body: [{ kind: 'paragraph', text: 'The first item’s own paragraph.', block: 0 }]
					}
				},
				{
					role: 'opening',
					item: 'item-09',
					blocks: {
						title: 'The second item',
						source: 'The Quay',
						body: [{ kind: 'paragraph', text: SECOND, block: 4 }]
					}
				}
			]
		},
		{
			number: 2,
			role: 'reading',
			item: 'item-00',
			grid: { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 },
			regions: [
				{
					role: 'continuation',
					blocks: {
						title: '',
						source: 'The Harbour Gazette',
						body: [{ kind: 'paragraph', text: 'A page with one placement.', block: 1 }]
					}
				}
			]
		}
	]
} as unknown as Plan;

describe('a shared page', () => {
	it('draws both placements, each with its own item and its own words', () => {
		const edition = editionFromPlan(SHARED).edition;
		const page = placedPages(edition)[0];
		expect(page.items).toHaveLength(2);
		expect(page.items.map((row) => row.item.sectionKey)).toEqual(['item-00', 'item-09']);
		// Each head names its own item, and the second placement's row is its own text.
		expect(page.items[0]?.item.title).toBe('The first item');
		expect(page.items[1]?.item.title).toBe('The second item');
		expect(words(page.items[1])).toEqual([SECOND]);
		expect(words(page.items[0])).toEqual(['The first item’s own paragraph.']);
	});

	it('leaves a one-placement page exactly as it was', () => {
		const edition = editionFromPlan(SHARED).edition;
		const page = placedPages(edition)[1];
		expect(page.items).toHaveLength(1);
		expect(page.items[0]?.item.sectionKey).toBe('item-00');
		expect(words(page.items[0])).toEqual(['A page with one placement.']);
		// And nothing leaks onto it from the shared page above.
		expect(page.items[0]?.item.title).toBeFalsy();
	});
});

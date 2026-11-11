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
import { placedPages, showsTitle } from './page';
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

/**
 * The three-page case (TASK-DK0343): A on p1, A continued **and B opened** on p2, B continued on
 * p3. B's opening is part 1 of B - the reader shows a title only on part 1, so a page-level part
 * hid B's headline on the page the shared-page model exists for.
 */
const THREE_PAGES = {
	schema: 1,
	title: 'The Daily Tea',
	geometry: { page_w: 793.7, page_h: 1122.52, content_w: 657.64, content_h: 880.96, line_px: 22.5, font_px: 15 },
	pages: [
		{
			number: 1,
			role: 'front',
			item: 'A',
			opens: true,
			grid: { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 },
			regions: [
				{
					role: 'lead',
					continued: false,
					blocks: { title: 'Story A', source: 'The Gazette', body: [{ kind: 'paragraph', text: 'A opens here.', block: 0 }] }
				}
			]
		},
		{
			number: 2,
			role: 'reading',
			item: 'A',
			grid: { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 },
			regions: [
				{ role: 'continuation', continued: true, blocks: { title: '', source: 'The Gazette', body: [{ kind: 'paragraph', text: 'A continues here.', block: 1 }] } },
				{
					role: 'opening',
					item: 'B',
					continued: false,
					blocks: { title: 'Story B', source: 'The Quay', body: [{ kind: 'paragraph', text: 'B opens here.', block: 0 }] }
				}
			]
		},
		{
			number: 3,
			role: 'reading',
			item: 'B',
			grid: { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 },
			regions: [
				{ role: 'continuation', continued: true, item: 'B', blocks: { title: '', source: 'The Quay', body: [{ kind: 'paragraph', text: 'B continues here.', block: 1 }] } }
			]
		}
	]
} as unknown as Plan;

describe('the three-page case', () => {
	const edition = editionFromPlan(THREE_PAGES).edition;
	const pages = placedPages(edition);
	const byPage = (key: string) => pages.find((page) => page.key === key)?.items ?? [];

	it('opens B on page 2 as part 1 of B, and continues A as part 2 of A', () => {
		const second = byPage('A2');
		expect(second.map((row) => [row.item.sectionKey, row.placement.part, row.placement.parts])).toEqual([
			['A', 2, 2],
			['B', 1, 2]
		]);
		// Page 3 continues B, and says so as B's part 2 - not A's.
		const third = byPage('A3');
		expect(third.map((row) => [row.item.sectionKey, row.placement.part, row.placement.parts])).toEqual([
			['B', 2, 2]
		]);
	});

	it('shows B’s headline and source exactly once, on page 2', () => {
		const heads = pages.flatMap((page) =>
			page.items.filter((row) => showsTitle(row.item)).map((row) => [page.key, row.item.title, row.item.source])
		);
		expect(heads.filter((row) => row[1] === 'Story B')).toEqual([['A2', 'Story B', 'The Quay']]);
		// And no text or attribution crosses: A's words carry A's source, B's carry B's.
		for (const page of pages) {
			for (const row of page.items) {
				const text = words(row).join(' ');
				expect(text).not.toBe('');
				expect(row.item.source).toBe(row.item.sectionKey === 'B' ? 'The Quay' : 'The Gazette');
				expect(text.includes('Story')).toBe(false);
			}
		}
	});
});

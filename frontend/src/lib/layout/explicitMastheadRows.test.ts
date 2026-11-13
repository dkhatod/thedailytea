/**
 * The first page masthead, from an opt-in per-page plan.
 *
 * A page can state `edition.geometry.pages[key].mastheadRows`. Explicit `0`
 * means the first page carries no nameplate rows and must be honored; an absent
 * value keeps the legacy contract fallback (`6`), and a positive value is
 * unchanged (TASK-DK0360).
 *
 * Every case here puts a block on row 6 or lower, so the first page always has
 * positive available head rows. That keeps the explicit `0` honest:
 * `Math.min(0, headRows)` reaches 0 only when the plan states 0, not because
 * there were no rows to fill.
 */
import { describe, expect, it } from 'vitest';
import { placedPages } from './page';
import type { Edition, EditionItem, PageGeometry, Placement } from './types';

const GEOMETRY: PageGeometry = {
	page: 'a4',
	columns: 12,
	gutterPx: 12,
	widthPx: 794,
	heightPx: 1123,
	contentWidthPx: 674,
	contentHeightPx: 987
};

function placed(over: Partial<Placement> = {}, item: Partial<EditionItem> = {}): EditionItem {
	return {
		sectionKey: 'front',
		position: 0,
		type: 'article',
		title: 'A headline',
		url: null,
		publishedAt: null,
		source: 'alpha',
		reasons: [],
		placement: {
			page: 'A1',
			row: 6,
			col: 0,
			colSpan: 12,
			rowSpan: 6,
			lines: 6,
			blockKey: 'lead',
			role: 'main',
			part: 1,
			parts: 1,
			blockStart: 0,
			blockEnd: 1,
			continuesOnPage: null,
			continuedFromPage: null,
			...over
		},
		...item
	} as EditionItem;
}

function paper(items: EditionItem[], over: Partial<Edition> = {}): Edition {
	return {
		paperName: 'The Daily Tea',
		number: 42,
		localDate: '2026-10-18',
		composedAt: '2026-10-18T06:00:00Z',
		timezone: 'UTC',
		status: 'ready',
		layout: { schema: 1, name: 'The Daily', sections: [] },
		items,
		pageCount: 1,
		geometry: GEOMETRY,
		...over
	} as Edition;
}

const perPage = (mastheadRows: number) => ({
	geometry: { ...GEOMETRY, pages: { A1: { ...GEOMETRY, mastheadRows } } }
});

function firstMastheadRows(over: Partial<Edition> = {}, placement: Partial<Placement> = {}) {
	return placedPages(paper([placed({ page: 'A1', row: 6, ...placement })], over))[0].mastheadRows;
}

describe('the first page masthead rows', () => {
	it('honors an explicit zero from the per-page plan', () => {
		// row: 6 leaves 6 available head rows, so Math.min(0, 6) = 0 only when the
		// plan truly states 0; the fallback 6 would give 6 here.
		expect(firstMastheadRows(perPage(0))).toBe(0);
	});

	it('keeps the legacy fallback when the page states none', () => {
		expect(firstMastheadRows()).toBe(6);
	});

	it('keeps a positive value the plan states', () => {
		// The block sits on row 8, so Math.min(8, 8) = 8 under any rule.
		expect(firstMastheadRows(perPage(8), { row: 8 })).toBe(8);
	});
});

describe('pages other than the first', () => {
	it('leaves a reading page at zero, unaffected by the opt-in zero', () => {
		const pages = placedPages(
			paper(
				[
					placed({ page: 'A1', row: 6 }),
					placed({ page: 'B1', row: 0 }, { sectionKey: 'more' })
				],
				{
					geometry: {
						...GEOMETRY,
						pages: {
							A1: { ...GEOMETRY, mastheadRows: 0 },
							// A reading page that also states rows is still not the first page.
							B1: { ...GEOMETRY, mastheadRows: 5 }
						}
					}
				}
			)
		);
		expect(pages[0].mastheadRows).toBe(0);
		expect(pages[1].mastheadRows).toBe(0);
	});
});

/**
 * The stored placement is the page (docs/composer-design.md §5.1, §11).
 *
 * **Written before `page.ts` exists** (TDD, TASK-DK0021). These are the rules
 * the browser is not allowed to guess:
 *
 *  - a page is the string the composer wrote ("A1"), not a computed index;
 *  - a block's grid position is the stored row and column, 1-based in CSS;
 *  - the page box comes from the frozen geometry, so no page-size table is
 *    needed in TypeScript and no line count can drift;
 *  - a part prints only its own body-block range, and only the first part
 *    prints the title (ADR-0013 §11).
 */
import { describe, expect, it } from 'vitest';
import {
	columnPx,
	gridStyle,
	jumpLine,
	pageBox,
	pageOrder,
	partBlocks,
	placedPages,
	showsTitle
} from './page';
import type { BodyBlock, Edition, EditionItem, PageGeometry, Placement, TypeSpec } from './types';

const GEOMETRY: PageGeometry = {
	page: 'a4',
	columns: 12,
	gutterPx: 12,
	widthPx: 794,
	heightPx: 1123,
	contentWidthPx: 674,
	contentHeightPx: 987
};

const TYPE_SPEC: TypeSpec = { family: 'source-serif-4', weight: 400, sizePx: 17, leadingPx: 26, columnPx: 320 };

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
	};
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
		pageCount: 2,
		geometry: GEOMETRY,
		typeSpec: TYPE_SPEC,
		...over
	};
}

const PARAGRAPHS: BodyBlock[] = [
	{ kind: 'paragraph', text: 'one' },
	{ kind: 'paragraph', text: 'two' },
	{ kind: 'paragraph', text: 'three' }
];

describe('the pages the composer froze', () => {
	it('groups items by the stored page, in reading order', () => {
		const pages = placedPages(
			paper([
				placed({ page: 'B1', row: 0 }, { sectionKey: 'more' }),
				placed({ page: 'A1', row: 18 }),
				placed({ page: 'A1', row: 6 })
			])
		);
		expect(pages.map((p) => p.key)).toEqual(['A1', 'B1']);
		expect(pages[0].items.map((i) => i.placement.row)).toEqual([6, 18]);
	});

	it('orders pages by letter, then number, not by insertion order', () => {
		const pages = placedPages(
			paper([
				placed({ page: 'B1' }),
				placed({ page: 'A10' }),
				placed({ page: 'A2' }),
				placed({ page: 'A1' })
			])
		);
		expect(pages.map((p) => p.key)).toEqual(['A1', 'A2', 'A10', 'B1']);
	});

	it('puts side-by-side blocks in column order', () => {
		const pages = placedPages(paper([placed({ row: 6, col: 8 }), placed({ row: 6, col: 0 })]));
		expect(pages[0].items.map((i) => i.placement.col)).toEqual([0, 8]);
	});

	it('returns nothing for an edition composed before schema 3', () => {
		// The reader still has the flow layout for these; that is the fallback.
		expect(placedPages(paper([{ ...placed(), placement: undefined }]))).toEqual([]);
	});

	it('leaves the masthead band free above the first block of the first page', () => {
		const pages = placedPages(paper([placed({ page: 'A1', row: 6 })]));
		expect(pages[0].mastheadRows).toBe(6);
		// Only the page the paper starts on carries the nameplate.
		const more = placedPages(paper([placed({ page: 'B1', row: 0 })]));
		expect(more[0].mastheadRows).toBe(0);
	});

	it('reads A1 before A2 and B1', () => {
		expect(pageOrder('A1')).toBeLessThan(pageOrder('A2'));
		expect(pageOrder('A2')).toBeLessThan(pageOrder('B1'));
		expect(pageOrder('Z9')).toBeLessThan(pageOrder('AA1'));
		expect(pageOrder('nonsense')).toBe(Number.MAX_SAFE_INTEGER);
	});
});

describe('the page box', () => {
	it('comes from the frozen geometry, not a page-size table', () => {
		const box = pageBox(paper([placed()]));
		expect(box?.columns).toBe(12);
		expect(box?.content_width_px).toBe(674);
		expect(box?.row_px).toBe(26);
		// 987 px of content height at a 26 px leading holds 37 lines of type.
		expect(box?.rows).toBe(37);
	});

	it('divides into columns whose spans match the composer exactly', () => {
		const box = pageBox(paper([placed()]));
		expect(box).not.toBeNull();
		const width = box!.content_width_px;
		const gutter = box!.gutter_px;
		const col = columnPx(box!);
		for (let span = 1; span <= 12; span += 1) {
			// Python: span_px = (width + gutter) * span // columns - gutter.
			const composer = ((width + gutter) * span) / 12 - gutter;
			const css = span * col + (span - 1) * gutter;
			expect(css).toBeCloseTo(composer, 9);
		}
		// A full-width block is the whole content width, not one column short.
		expect(12 * col + 11 * gutter).toBeCloseTo(width, 9);
		expect(columnPx(box!)).toBeCloseTo((674 - 11 * 12) / 12, 9);
	});

	it('is null when there is no placement to draw', () => {
		expect(pageBox(paper([placed({ page: 'B1' })]))).not.toBeNull();
		expect(pageBox(paper([{ ...placed(), placement: undefined }]))).toBeNull();
	});
});

describe('grid placement', () => {
	it('is 1-based in CSS, so row 6 is line 7', () => {
		expect(gridStyle(placed({ row: 6, col: 0, colSpan: 12, rowSpan: 6 }).placement!)).toBe(
			'grid-row: 7 / span 6; grid-column: 1 / span 12'
		);
	});

	it('puts the second block of an 8+4 band beside the first', () => {
		expect(gridStyle(placed({ row: 6, col: 8, colSpan: 4, rowSpan: 6 }).placement!)).toBe(
			'grid-row: 7 / span 6; grid-column: 9 / span 4'
		);
	});
});

describe('the part a row prints', () => {
	it('prints the stored block range, inclusive', () => {
		const item = placed({ blockStart: 1, blockEnd: 1 }, { body: PARAGRAPHS });
		expect(partBlocks(item)).toEqual([{ kind: 'paragraph', text: 'two' }]);
	});

	it('prints the whole body when the row names no range', () => {
		const item = placed({ blockStart: null, blockEnd: null }, { body: PARAGRAPHS });
		expect(partBlocks(item)).toEqual(PARAGRAPHS);
	});

	it('prints nothing rather than guessing when the range runs past the body', () => {
		const item = placed({ blockStart: 7, blockEnd: 9 }, { body: PARAGRAPHS });
		expect(partBlocks(item)).toEqual([]);
	});

	it('prints the title once, with the first part', () => {
		expect(showsTitle(placed({ part: 1 }))).toBe(true);
		expect(showsTitle(placed({ part: 2, parts: 2 }))).toBe(false);
		expect(showsTitle({ ...placed(), placement: undefined })).toBe(true);
	});
});

describe('the jump line', () => {
	it('says where the story continues, from the stored pointer', () => {
		expect(jumpLine(placed({ continuesOnPage: 'A3', part: 1, parts: 2 }))).toBe(
			'Continued on page A3'
		);
	});

	it('says where a continuation came from', () => {
		expect(jumpLine(placed({ continuedFromPage: 'A1', part: 2, parts: 2 }))).toBe(
			'Continued from page A1'
		);
	});

	it('says nothing when the story ends on this page', () => {
		expect(jumpLine(placed())).toBeNull();
	});
});

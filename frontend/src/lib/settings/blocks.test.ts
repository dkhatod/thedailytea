import { describe, expect, it } from 'vitest';
import { blockId, blockRects, rectStyle } from './blocks';
import type { DrawnPage, PlacedItem } from '../layout/page';
import type { Placement } from '../layout/types';

const placement = (over: Partial<Placement>): Placement => ({
	page: 'A2',
	row: 0,
	col: 0,
	colSpan: 12,
	rowSpan: 1,
	lines: 1,
	sectionKey: 'front',
	blockKey: 'lead',
	role: 'main',
	part: 1,
	parts: 1,
	blockStart: null,
	blockEnd: null,
	continuesOnPage: null,
	continuedFromPage: null,
	...over
});

const item = (over: Partial<Placement>) => ({ placement: placement(over) }) as PlacedItem;

const page = (items: PlacedItem[]): DrawnPage => ({
	key: 'A2',
	sectionKey: 'front',
	items,
	mastheadRows: 0,
	sectionStart: false
});

describe('the blocks a drawn page shows', () => {
	it('is the union of a block’s entries, not one box per entry', () => {
		const rects = blockRects(
			page([
				item({ row: 2, col: 0, colSpan: 6, rowSpan: 4 }),
				item({ row: 6, col: 0, colSpan: 6, rowSpan: 3 }),
				item({ blockKey: 'side', row: 2, col: 6, colSpan: 6, rowSpan: 2 })
			])
		);
		expect(rects).toHaveLength(2);
		expect(rects[0]).toMatchObject({ blockKey: 'lead', row: 2, col: 0, rowSpan: 7, colSpan: 6, count: 2 });
		expect(rects[1]).toMatchObject({ blockKey: 'side', row: 2, col: 6, colSpan: 6, count: 1 });
	});

	it('keeps two blocks of one section apart', () => {
		const rects = blockRects(
			page([
				item({ blockKey: 'lead', row: 0, colSpan: 8 }),
				item({ blockKey: 'briefs', row: 0, col: 8, colSpan: 4 })
			])
		);
		expect(rects.map(blockId)).toEqual(['front:lead', 'front:briefs']);
	});

	it('groups by section when the edition placed no block key', () => {
		const rects = blockRects(page([item({ blockKey: null, sectionKey: 'listen', row: 3 })]));
		expect(rects).toHaveLength(1);
		expect(rects[0].sectionKey).toBe('listen');
		expect(blockId(rects[0])).toBe('listen:');
	});

	it('reads top to bottom, then left to right', () => {
		const rects = blockRects(
			page([
				item({ blockKey: 'left', row: 4, col: 0, colSpan: 6 }),
				item({ blockKey: 'top', row: 1, col: 0, colSpan: 6 }),
				item({ blockKey: 'right', row: 4, col: 6, colSpan: 6 })
			])
		);
		expect(rects.map(blockId)).toEqual(['front:top', 'front:left', 'front:right']);
	});

	it('draws a box in the sheet’s own grid lines', () => {
		const [rect] = blockRects(page([item({ row: 2, col: 3, rowSpan: 5, colSpan: 6 })]));
		expect(rectStyle(rect)).toBe('grid-row: 3 / span 5; grid-column: 4 / span 6');
	});

	it('gives a page with no placement no boxes', () => {
		expect(blockRects(page([]))).toEqual([]);
	});
});

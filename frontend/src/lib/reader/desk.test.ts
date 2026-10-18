import { describe, expect, it } from 'vitest';
import { deskLayout } from './desk';

const PAGE = { w: 700, h: 990 };
const FIVE = ['A1', 'A2', 'B1', 'C1', 'D1'];

describe('the desk', () => {
	it('lays sheets in reading order across two columns with a gap', () => {
		const desk = deskLayout(FIVE, PAGE, 2, { gap: 64 });
		expect(desk.sheets.map((s) => [s.key, s.x, s.y])).toEqual([
			['A1', 0, 0],
			['A2', 764, 0],
			['B1', 0, 1054],
			['C1', 764, 1054],
			['D1', 0, 2108]
		]);
	});

	it('joins a magazine pair edge to edge', () => {
		const desk = deskLayout(FIVE, PAGE, 2, { joinPairs: true });
		expect(desk.sheets.map((s) => [s.x, s.y])).toEqual([
			[0, 0],
			[700, 0],
			[0, 990],
			[700, 990],
			[0, 1980]
		]);
	});

	it('frames each group as the box of its own sheets', () => {
		const desk = deskLayout(FIVE, PAGE, 2, { gap: 64 });
		expect(desk.groupBoxes).toEqual([
			{ x: 0, y: 0, w: 1464, h: 990 },
			{ x: 0, y: 1054, w: 1464, h: 990 },
			{ x: 0, y: 2108, w: 700, h: 990 }
		]);
	});

	it('frames a lone tail page alone', () => {
		const desk = deskLayout(FIVE, PAGE, 2, { gap: 64 });
		expect(desk.groups[2].keys).toEqual(['D1']);
		expect(desk.groupBoxes[2].w).toBe(700);
	});

	it('covers every sheet with the desk bounds', () => {
		const desk = deskLayout(FIVE, PAGE, 2, { gap: 64 });
		expect(desk.bounds).toEqual({ x: 0, y: 0, w: 1464, h: 3098 });
	});

	it('gives a single-page reader one group per page', () => {
		const desk = deskLayout(FIVE, PAGE, 1, { gap: 64 });
		expect(desk.groups.map((g) => g.keys)).toEqual([['A1'], ['A2'], ['B1'], ['C1'], ['D1']]);
		expect(desk.groupBoxes[0]).toEqual({ x: 0, y: 0, w: 700, h: 990 });
	});

	it('handles a paper with no pages', () => {
		const desk = deskLayout([], PAGE, 2, {});
		expect(desk.sheets).toEqual([]);
		expect(desk.bounds).toEqual({ x: 0, y: 0, w: PAGE.w, h: PAGE.h });
	});
});

describe('magazine is a run, not a grid', () => {
	const page = { w: 100, h: 150 };

	it('lays every sheet in one row so the reader goes left to right', () => {
		const desk = deskLayout(['A1', 'A2', 'B1'], page, 2, { columns: 3, gap: 0, joinPairs: true });
		expect(desk.sheets.map((sheet) => sheet.y)).toEqual([0, 0, 0]);
		expect(desk.sheets.map((sheet) => sheet.x)).toEqual([0, 100, 200]);
	});

	it('keeps one page per stop horizontal, instead of collapsing to a column', () => {
		const desk = deskLayout(['A1', 'A2', 'B1'], page, 1, { columns: 3, gap: 0 });
		expect(desk.sheets.map((sheet) => sheet.y)).toEqual([0, 0, 0]);
		expect(desk.groups).toHaveLength(3);
	});
});

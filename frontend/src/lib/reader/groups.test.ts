import { describe, expect, it } from 'vitest';
import { groupLabel, groupPages, lettersOf, neighbourIndex, stepTarget } from './groups';

const FIVE = ['A1', 'A2', 'B1', 'C1', 'D1'];

describe('grouping pages', () => {
	it('pairs consecutive pages and leaves an odd tail alone', () => {
		expect(groupPages(FIVE, 2).map((g) => g.keys)).toEqual([['A1', 'A2'], ['B1', 'C1'], ['D1']]);
	});

	it('walks one page at a time', () => {
		expect(groupPages(FIVE, 1).map((g) => g.keys)).toEqual([['A1'], ['A2'], ['B1'], ['C1'], ['D1']]);
	});

	it('handles a seven page paper without an even count', () => {
		const seven = ['A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'C1'];
		expect(groupPages(seven, 2).map((g) => g.keys.length)).toEqual([2, 2, 2, 1]);
	});

	it('handles an empty paper', () => {
		expect(groupPages([], 2)).toEqual([]);
	});

	it('indexes groups in reading order', () => {
		expect(groupPages(FIVE, 2).map((g) => g.index)).toEqual([0, 1, 2]);
	});
});

describe('the letters a group touches', () => {
	it('names both sections of a spread', () => {
		expect(lettersOf(['B1', 'C1'])).toEqual(['B', 'C']);
	});

	it('names one letter when both pages share a section', () => {
		expect(lettersOf(['A1', 'A2'])).toEqual(['A']);
	});

	it('keeps multi-letter sections whole', () => {
		expect(lettersOf(['AA1', 'AB2'])).toEqual(['AA', 'AB']);
	});

	it('labels a spread as a range and a single page as itself', () => {
		expect(groupLabel(['B1', 'C1'])).toBe('B1\u2013C1');
		expect(groupLabel(['D1'])).toBe('D1');
	});
});

describe('spatial navigation', () => {
	// groups of two: A1|A2, B1|C1, D1
	const spread = [
		{ x: 0, y: 0, w: 1400, h: 990 },
		{ x: 0, y: 1050, w: 1400, h: 990 },
		{ x: 0, y: 2100, w: 700, h: 990 }
	];

	it('goes to the group below, never a far diagonal', () => {
		expect(neighbourIndex(spread, 0, 0, 1)).toBe(1);
	});

	it('finds nothing when the direction is empty', () => {
		expect(neighbourIndex(spread, 0, -1, 0)).toBeNull();
		expect(neighbourIndex(spread, 0, 1, 0)).toBeNull();
	});

	it('moves right along a row of single pages', () => {
		const single = [
			{ x: 0, y: 0, w: 700, h: 990 },
			{ x: 700, y: 0, w: 700, h: 990 },
			{ x: 0, y: 1050, w: 700, h: 990 },
			{ x: 700, y: 1050, w: 700, h: 990 }
		];
		expect(neighbourIndex(single, 0, 1, 0)).toBe(1);
		expect(neighbourIndex(single, 0, 0, 1)).toBe(2);
	});
});

describe('stepping with a reading-order fallback', () => {
	const spread = [
		{ x: 0, y: 0, w: 1400, h: 990 },
		{ x: 0, y: 1050, w: 1400, h: 990 },
		{ x: 0, y: 2100, w: 700, h: 990 }
	];
	const single = [
		{ x: 0, y: 0, w: 700, h: 990 },
		{ x: 700, y: 0, w: 700, h: 990 },
		{ x: 0, y: 1050, w: 700, h: 990 },
		{ x: 700, y: 1050, w: 700, h: 990 },
		{ x: 0, y: 2100, w: 700, h: 990 }
	];

	it('continues in reading order when nothing sits to the right', () => {
		// C1 is the last page of its row; right has no neighbour, so it goes on
		expect(neighbourIndex(single, 3, 1, 0)).toBeNull();
		expect(stepTarget(5, single, 3, 1, 0)).toBe(4);
	});

	it('walks a spread paper in reading order when the direction is empty', () => {
		expect(stepTarget(3, spread, 2, 0, 1)).toBeNull();
	});

	it('prefers the spatial neighbour over reading order', () => {
		expect(stepTarget(3, spread, 1, 0, -1)).toBe(0);
	});

	it('stops at the first group going back', () => {
		expect(stepTarget(3, spread, 0, 0, -1)).toBeNull();
	});
});

import { describe, expect, it } from 'vitest';
import { anchorOffset, layoutMargin, type MarginAnchor } from './marginLayout';

const anchor = (id: string, top: number, height = 40): MarginAnchor => ({ id, top, height });

describe('laying out margin comments', () => {
	it('keeps each card at its anchor when there is room', () => {
		const { placed } = layoutMargin([anchor('a', 0), anchor('b', 100), anchor('c', 200)]);
		expect(placed.map((card) => card.top)).toEqual([0, 100, 200]);
		expect(placed.every((card) => !card.pushed)).toBe(true);
	});

	it('pushes a colliding card below the one before it, never on top of it', () => {
		// Two anchors a line apart, but the first card is 40 tall.
		const { placed } = layoutMargin([anchor('a', 0, 40), anchor('b', 14, 40)], 10);
		expect(placed[0].top).toBe(0);
		expect(placed[1].top).toBe(50);
		expect(placed[1].pushed).toBe(true);
	});

	it('never lets one card overlap the next, however tight the anchors', () => {
		const tight = [anchor('a', 0, 60), anchor('b', 5, 60), anchor('c', 10, 60)];
		const { placed } = layoutMargin(tight, 8);
		for (let index = 1; index < placed.length; index += 1) {
			expect(placed[index].top).toBeGreaterThanOrEqual(placed[index - 1].top + 60 + 8);
		}
	});

	it('orders by anchor even when the input is unsorted', () => {
		const { placed } = layoutMargin([anchor('late', 300), anchor('early', 0), anchor('middle', 150)]);
		expect(placed.map((card) => card.id)).toEqual(['early', 'middle', 'late']);
	});

	it('reports the height the column must reserve', () => {
		const { height } = layoutMargin([anchor('a', 0, 50), anchor('b', 40, 50)], 10);
		// Second card is pushed to 60, so the content ends at 110.
		expect(height).toBe(110);
	});

	it('handles an empty margin', () => {
		expect(layoutMargin([])).toEqual({ placed: [], height: 0 });
	});

	it('never places a card above the top of the column', () => {
		const { placed } = layoutMargin([anchor('a', -30)]);
		expect(placed[0].top).toBe(0);
	});

	it('converts a measured anchor into a column offset', () => {
		expect(anchorOffset(500, 100)).toBe(400);
		expect(anchorOffset(500, 100, 40)).toBe(440);
	});
});

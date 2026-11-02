import { describe, expect, it } from 'vitest';

import { blockCap, fillLine } from './fill';
import type { SectionFill } from './preview';

function row(over: Partial<SectionFill> = {}): SectionFill {
	return {
		sectionKey: 'latest',
		title: 'Latest',
		allowance: 10,
		used: 1,
		placed: 5,
		available: 9,
		quiet: false,
		...over
	};
}

describe('blockCap', () => {
	it('adds the caps, and says nothing when one block is unbounded', () => {
		expect(blockCap([{ max: 1 }, { max: 4 }])).toBe(5);
		expect(blockCap([{ max: 1 }, {}])).toBeNull();
		expect(blockCap([])).toBeNull();
		expect(blockCap(undefined)).toBeNull();
	});
});

describe('fillLine', () => {
	it('names the blocks when they, not the allowance, stopped the section', () => {
		// Ten pages of allowance, five stories in the blocks, nine held: the paper
		// did not under-fill, and it is not broken. The blocks are full.
		expect(fillLine(row(), true, 5)).toBe(
			'Latest · 1 of 10 pages · 5 of 9 items held, window off — its blocks take 5 at most'
		);
	});

	it('says nothing about the blocks when the pool was the limit', () => {
		expect(fillLine(row({ placed: 3, available: 3 }), true, 5)).toBe(
			'Latest · 1 of 10 pages · 3 of 3 items held, window off'
		);
		expect(fillLine(row({ placed: 3, available: 4 }), true, 5)).toBe(
			'Latest · 1 of 10 pages · 3 of 4 items held, window off'
		);
	});

	it('keeps "as needed" and the quiet sentence', () => {
		expect(fillLine(row({ allowance: null, placed: 2, available: 2 }), false, 5)).toBe(
			'Latest · as many pages as it needs · 2 of 2 items in this window'
		);
		expect(fillLine(row({ quiet: true, placed: 0, used: 0, available: 0 }), true, 5)).toBe(
			'Latest · 0 of 10 pages · nothing held, window off — check the source if you expected news'
		);
	});
});

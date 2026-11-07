import { describe, expect, it } from 'vitest';

import { blockCap, fillLine } from './fill';
import type { SectionFill } from './preview';

function row(over: Partial<SectionFill> = {}): SectionFill {
	return {
		sectionKey: 'latest',
		title: 'Latest',
		allowance: 10,
		used: 1,
		startsOn: null,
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
		expect(fillLine(row(), 'fullest', 5)).toBe(
			'Latest · 1 of 10 pages · 5 of 9 items held, window off — its blocks take 5 at most'
		);
	});

	it('says nothing about the blocks when the pool was the limit', () => {
		expect(fillLine(row({ placed: 3, available: 3 }), 'fullest', 5)).toBe(
			'Latest · 1 of 10 pages · 3 of 3 items held, window off'
		);
		expect(fillLine(row({ placed: 3, available: 4 }), 'fullest', 5)).toBe(
			'Latest · 1 of 10 pages · 3 of 4 items held, window off'
		);
	});

	it('keeps "as needed" and the quiet sentence', () => {
		expect(fillLine(row({ allowance: null, placed: 2, available: 2 }), 'today', 5)).toBe(
			'Latest · as many pages as it needs · 2 of 2 items in this window'
		);
		expect(fillLine(row({ quiet: true, placed: 0, used: 0, available: 0 }), 'fullest', 5)).toBe(
			'Latest · 0 of 10 pages · nothing held, window off — check the source if you expected news'
		);
	});

	it('says a sketch is made of samples, not of what the sources hold', () => {
		// A sketch copies the reader's items, so "held" would claim supply that
		// does not exist. The line names the samples for what they are.
		expect(fillLine(row({ placed: 9, available: 60 }), 'sketch', 60)).toBe(
			'Latest · 1 of 10 pages · 9 of 60 items as samples'
		);
		expect(fillLine(row({ quiet: true, placed: 0, used: 0, available: 0 }), 'sketch', 5)).toBe(
			'Latest · 0 of 10 pages · nothing to sketch from — add a source that carries it'
		);
	});

	it('names the letter the composer gave the section, not the one expected', () => {
		// The letter is derived after the page is solved, so it moves when a
		// section above spends less. The line repeats the composer's answer.
		expect(fillLine(row({ startsOn: 'B3', placed: 3, available: 3 }), 'today', 5)).toBe(
			'Latest · starts B3 · 1 of 10 pages · 3 of 3 items in this window'
		);
		// A quiet section has no letter to give, so the sentence names none.
		expect(
			fillLine(row({ quiet: true, startsOn: null, placed: 0, used: 0, available: 0 }), 'today', 5)
		).not.toContain('starts');
	});

});

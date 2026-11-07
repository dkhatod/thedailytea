import { describe, expect, it } from 'vitest';

import { blockCap, ceilingShortfall, fillLine, pagesAsked, sketchNote } from './fill';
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

	it('says how much paper a shape asked for, and what it left off', () => {
		// The sketch stops at the ceiling instead of failing. The numbers alone
		// ("30 of 24 pages") read as a misprint, so the sentence carries them.
		expect(sketchNote(30, 24, 26)).toContain('ask for 30 pages');
		expect(sketchNote(30, 24, 26)).toContain('the paper holds 24 pages');
		expect(sketchNote(30, 24, 26)).toContain('leaves 26 stories off');
		expect(sketchNote(4, 24, 1)).toContain('leaves 1 story off');
		// A shape that fits says nothing: there is no shortfall to explain.
		expect(sketchNote(4, 24, 0)).toBeNull();
		// An older API does not send the ceiling, so there is nothing to claim.
		expect(sketchNote(4, null, 3)).toBeNull();
	});

	it('counts the pages the sections asked for, and admits "as needed"', () => {
		expect(pagesAsked([row({ allowance: 4 }), row({ sectionKey: 'front', allowance: 2 })])).toBe(6);
		// "As needed" has no number to add, so the total would be a guess.
		expect(pagesAsked([row({ allowance: 4 }), row({ allowance: null })])).toBe(0);
	});

	it('states the paper shortfall from the layout alone', () => {
		// A draft that asks for more pages than the paper holds is a fact about
		// the layout. The reader needs it while typing, not after a compose.
		expect(ceilingShortfall(30, 24)).toEqual({ asked: 30, ceiling: 24 });
		// A draft that fits says nothing, a missing ceiling says nothing, and one
		// unlimited section leaves no total to compare.
		expect(ceilingShortfall(24, 24)).toBeNull();
		expect(ceilingShortfall(30, null)).toBeNull();
		expect(ceilingShortfall(0, 24)).toBeNull();
	});
});

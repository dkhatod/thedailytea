import { describe, expect, it } from 'vitest';
import { arrivalLine, changeCount, memoryLine, receipt, treatmentLabel } from './summary';
import type { LibrarySource, MemoryReport } from './types';

const source = (id: string, over: Partial<LibrarySource> = {}): LibrarySource => ({
	id, name: id, alias: null, in_paper: true, desk: null, treatment: null,
	muted: false, kinds: [], tags: [], health: 'ok', failing: false, quiet: false,
	changed: false, ...over
});

describe('the settings statements', () => {
	it('reads an arrival in days and a clock, with no invented minutes', () => {
		expect(arrivalLine([1, 2, 3, 4, 5], '07:00')).toBe('Weekdays · 07:00');
		expect(arrivalLine([6, 7], '09:30')).toBe('Weekends · 09:30');
	});

	it('names the three engine treatments', () => {
		expect(treatmentLabel(null)).toBe('Paper decides');
		expect(treatmentLabel('always_feature')).toBe('Always feature');
		expect(treatmentLabel('list_only')).toBe('List only');
	});

	it('counts one change per source and one for each half of arrival', () => {
		expect(changeCount({ a: { treatment: 'list_only' } }, false, false)).toBe(1);
		expect(changeCount({ a: { remove: true } }, true, true)).toBe(3);
	});

	it('the receipt names only what is written', () => {
		const lines = receipt(
			{ a: { treatment: 'list_only' }, b: { desk: 'news' }, c: { remove: true } },
			[1],
			'08:00'
		);
		expect(lines[0]).toBe('Arrival: Mon · 08:00');
		expect(lines.join(' ')).toContain('a: treatment List only');
		expect(lines.join(' ')).toContain('b: desk news');
		expect(lines.join(' ')).toContain('c: removed from this paper');
		expect(lines.join(' ')).not.toContain('not saved');
	});

	it('states memory counts from the report alone', () => {
		const memory: MemoryReport = { placed: 41, opened: 6, editions: 14 };
		expect(memoryLine(memory)).toBe(
			'This paper remembers 41 stories from its last 14 editions. You opened 6.'
		);
	});

	it('uses singular words for one story and one edition', () => {
		expect(memoryLine({ placed: 1, opened: 0, editions: 1 })).toBe(
			'This paper remembers 1 story from its last 1 edition. You opened 0.'
		);
	});
});

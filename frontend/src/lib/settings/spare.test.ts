import { describe, expect, it } from 'vitest';

import type { SectionFill } from './preview';
import { spareSheets } from './spare';

function row(over: Partial<SectionFill> = {}): SectionFill {
	return {
		sectionKey: 'latest',
		title: 'Latest',
		allowance: 10,
		used: 2,
		startsOn: 'B1',
		placed: 5,
		available: 5,
		quiet: false,
		...over
	};
}

describe('spareSheets', () => {
	it('draws the unspent allowance, page by page', () => {
		// The owner's case: ten pages of allowance, two pages of stories. The
		// other eight are still part of the layout they are designing.
		expect(spareSheets([row()], true)).toEqual([
			{ sectionKey: 'latest', title: 'Latest', at: 3, of: 10 },
			{ sectionKey: 'latest', title: 'Latest', at: 4, of: 10 },
			{ sectionKey: 'latest', title: 'Latest', at: 5, of: 10 },
			{ sectionKey: 'latest', title: 'Latest', at: 6, of: 10 },
			{ sectionKey: 'latest', title: 'Latest', at: 7, of: 10 },
			{ sectionKey: 'latest', title: 'Latest', at: 8, of: 10 },
			{ sectionKey: 'latest', title: 'Latest', at: 9, of: 10 },
			{ sectionKey: 'latest', title: 'Latest', at: 10, of: 10 }
		]);
	});

	it('draws none for today, for a full section, or for "as needed"', () => {
		expect(spareSheets([row()], false)).toEqual([]);
		expect(spareSheets([row({ used: 10 })], true)).toEqual([]);
		expect(spareSheets([row({ allowance: null, used: 1 })], true)).toEqual([]);
	});

	it('keeps the sections in order, and counts each one alone', () => {
		const spares = spareSheets(
			[row({ sectionKey: 'front', title: 'Front', allowance: 2, used: 1 }), row({ used: 10 })],
			true
		);
		expect(spares).toEqual([{ sectionKey: 'front', title: 'Front', at: 2, of: 2 }]);
	});
});

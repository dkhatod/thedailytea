import { describe, expect, it } from 'vitest';
import { PLACED } from '../server/fixtures';
import { ReaderState } from './state.svelte';
import type { EditionPageData } from '../layout/types';

const DATA: EditionPageData = {
	slug: 'placed',
	edition: PLACED,
	previous: null,
	next: null,
	editions: [],
	hasMore: false
} as EditionPageData;

/**
 * The model, without a browser. This is what the split bought: the reader's
 * state and geometry can be built and driven directly, so a rung change is a
 * unit test instead of a Playwright round trip.
 */
function reader() {
	const state = new ReaderState(DATA, null);
	state.load({ matches: false }, 1440);
	return state;
}

describe('the reader model', () => {
	it('puts every page on the desk and pairs them in reading order', () => {
		const r = reader();
		expect(r.pages.map((page) => page.key)).toEqual(['A1', 'A2', 'B1', 'C1', 'D1']);
		expect(r.desk.groups.map((group) => group.keys)).toEqual([
			['A1', 'A2'],
			['B1', 'C1'],
			['D1']
		]);
	});

	it('treats the magazine cover as the gallery rung, and the shelf as the other modes', () => {
		const r = reader();
		expect(r.mode).toBe('newspaper');
		r.stop = 'shelf';
		expect(r.gallery).toBe(true);
		r.stop = 'group';
		r.settings = r.settingsForMode('magazine');
		expect(r.mode).toBe('magazine');
		expect(r.gallery).toBe(false);
		r.cover = true;
		expect(r.gallery).toBe(true);
	});

	it('re-flows the desk to one page per turn on a phone', () => {
		const r = reader();
		r.settings = r.settingsForMode('magazine');
		expect(r.narrow).toBe(false);
		expect(r.spreadKeys(1)).toHaveLength(2);
		r.viewport = { w: 390, h: 844 };
		expect(r.narrow).toBe(true);
		expect(r.spreadKeys(1)).toHaveLength(1);
	});

	it('reads stillness from the saved setting as well as the system', () => {
		const r = reader();
		expect(r.reduced).toBe(false);
		r.systemStill = true;
		expect(r.reduced).toBe(true);
		r.systemStill = false;
		r.setMotion('reduce');
		expect(r.reduced).toBe(true);
	});

	it('names the rung, and the section a sheet is in', () => {
		const r = reader();
		expect(r.rangeLabel).toBe('A1–A2');
		expect(r.sectionOf(r.pages[0])).toBe(r.sectionTitles.get(r.pages[0].sectionKey));
		r.stop = 'shelf';
		expect(r.rangeLabel).toBe('All pages');
	});

	it('owns its timers, so teardown can stop the paper', () => {
		const r = reader();
		let fired = false;
		r.after('probe', 10, () => (fired = true));
		r.stopMotion();
		return new Promise((resolve) =>
			setTimeout(() => {
				expect(fired).toBe(false);
				resolve(null);
			}, 30)
		);
	});
});

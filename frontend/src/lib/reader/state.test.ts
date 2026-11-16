import { describe, expect, it, vi } from 'vitest';
import { PLACED } from '../server/fixtures';
import { ReaderState } from './state.svelte';
import type { PagePlan, Palette } from '../curated/page-plan';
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

/** The plan the reader fetches after it mounts: two pages, and nothing drawn on them. */
const PALETTE: Palette = {
	stock: '#ffffff',
	accent: '#111111',
	paper: '#ffffff',
	ink: '#111111',
	chalk: '#f4f4f4',
	soft: '#777777'
};
const PLAN: PagePlan = {
	schema_version: '1',
	edition_id: 'placed',
	frame_id: 'a4',
	palette: PALETTE,
	pages: [
		{ n: 1, role: 'cover', slack_px: 0, primitives: [] },
		{ n: 2, role: 'body', section: 'read', slack_px: 0, primitives: [] }
	]
};
const PLAN_URL = '/api/editions/abc/plan/a4';

/** A reader for a curated edition: the payload names the plan's url and no plan. */
function curated() {
	const state = new ReaderState(
		{
			...DATA,
			edition: { ...PLACED, composerVersion: 'curated/1', planUrl: PLAN_URL }
		} as EditionPageData,
		null
	);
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

	it('draws the pages of the plan it reads after it was built', async () => {
		// The plan left the page payload for a url (ADR-0089 §7): the read lands after the
		// model exists, so the derived pages must see it. They did not, twice, and the paper
		// drew its reading-order fallback forever.
		const asked: string[] = [];
		vi.stubGlobal('fetch', async (url: string) => {
			asked.push(url);
			return new Response(JSON.stringify(PLAN), { status: 200 });
		});
		const r = curated();
		// Before the read lands, the reader draws what its payload names, as a legacy one does.
		expect(r.pages.map((page) => page.key)).toEqual(['A1', 'A2', 'B1', 'C1', 'D1']);
		await r.planRead;
		expect(asked).toEqual([PLAN_URL]);
		expect(r.pages.map((page) => page.key)).toEqual(['P1', 'P2']);
		expect(r.pageSize).toEqual({ w: 794, h: 1123 });
		vi.unstubAllGlobals();
	});

	it('keeps the pages it has when the plan read fails', async () => {
		// A sheet drawn from the placements is a worse paper than the plan, and a better
		// paper than an error: a failed read leaves the reader exactly where it was.
		vi.stubGlobal('fetch', async () => new Response('nope', { status: 502 }));
		const r = curated();
		await r.planRead;
		expect(r.pages.map((page) => page.key)).toEqual(['A1', 'A2', 'B1', 'C1', 'D1']);
		vi.unstubAllGlobals();
	});

	it('asks for no plan when the payload names none', async () => {
		// A legacy edition never pays for a request it cannot use.
		const asked: string[] = [];
		vi.stubGlobal('fetch', async (url: string) => {
			asked.push(url);
			return new Response(JSON.stringify(PLAN), { status: 200 });
		});
		await reader().planRead;
		expect(asked).toEqual([]);
		vi.unstubAllGlobals();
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

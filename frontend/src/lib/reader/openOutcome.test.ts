/**
 * An open is an outcome (ADR-0096 §3c), and the visit around it is the memory the paper reads
 * back (amendment 1 §2). Opening the full article from a paper records it once; the deepest
 * point reached, the quick leave that overrides it, the page seen unopened and the reader's
 * "Not this one" are the acts that widen the same row.
 *
 * The record is the measure the paper's memory is checked against, so the failure modes are
 * worth pinning: one call per item per visit for the open and for the page seen, a depth
 * sampled by the decile (never one write per scroll event), and no call at all from a reader
 * that belongs to no edition — an open from search, from the Library, or from a sample is not
 * an outcome from the paper.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { PLACED } from '../server/fixtures';
import type { EditionPageData } from '../layout/types';
import { ReaderState } from './state.svelte';

const EDITION = '00000000-0000-4000-8000-0000000000e1';
const STORY = '00000000-0000-4000-8000-0000000000a1';

function reader(page: Partial<EditionPageData>): ReaderState {
	return new ReaderState({ slug: 'x', edition: PLACED, ...page } as EditionPageData, null);
}

/** `openArticle` reads the focused control; the model must build where there is no DOM. */
function stubDom() {
	vi.stubGlobal('document', { activeElement: null });
}

afterEach(() => {
	vi.unstubAllGlobals();
	vi.useRealTimers();
});

/** A bodyless `{ itemId }`, so the open posts nothing but the id. */
function item() {
	return { ...PLACED.items[0], itemId: STORY, itemVersionId: undefined };
}

/** A reader that answers 204 to every write, and the calls it was handed. */
function recording() {
	const fetchSpy = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
	vi.stubGlobal('fetch', fetchSpy);
	return fetchSpy;
}

/** The acts the reader wrote, in order: a `POST` origin for the open, the `PUT` body otherwise. */
function acts(fetchSpy: ReturnType<typeof recording>) {
	return fetchSpy.mock.calls.map(([url, init]) => {
		const request = init as RequestInit;
		return request.method === 'POST'
			? { path: String(url), act: { opened: true } }
			: { path: String(url), act: JSON.parse(request.body as string) as Record<string, unknown> };
	});
}

describe('the reader records an open as an outcome', () => {
	it('posts one open for an item opened from the paper, and no second call for a re-open', async () => {
		vi.useFakeTimers();
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		// A reading of twelve seconds: it is not a pass, so the close adds no write.
		vi.advanceTimersByTime(12_000);
		await state.closeArticle();
		await state.openArticle(item());

		// The pinned shape is unchanged: the open is one `POST` of the id, once per visit. The
		// second open adds nothing. (A close inside ten seconds now writes a pass — the case
		// below proves it — so this test reads a twelve-second visit.)
		const writes = acts(fetchSpy).filter((write) => write.act.opened === true && !('depth_bp' in write.act));
		expect(writes).toHaveLength(1);
		const [url, init] = fetchSpy.mock.calls[0] as [string, RequestInit];
		expect(url).toBe(`/api/editions/${EDITION}/reads`);
		expect(init.method).toBe('POST');
		expect(JSON.parse(init.body as string)).toEqual({ item_id: STORY });
	});

	it('posts nothing when the reader belongs to no edition', async () => {
		stubDom();
		const fetchSpy = recording();
		// A sample paper and the Library's article view carry no edition id.
		const state = reader({});

		await state.openArticle(item());

		expect(fetchSpy).not.toHaveBeenCalled();
	});

	it('opens the article even when the record cannot be written', async () => {
		stubDom();
		vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());

		expect(state.openItem?.itemId).toBe(STORY);
	});
});

describe('the visit measures how far the reader read', () => {
	it('sends one write per rising decile, and no more than ten in a visit', async () => {
		vi.useFakeTimers();
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		for (let depth = 1000; depth <= 10_000; depth += 1000) state.noteDepth(depth);
		// A scroll that stays inside the last decile adds no write.
		state.noteDepth(10_000);
		state.noteDepth(9_400);

		const depths = acts(fetchSpy)
			.map((write) => write.act.depth_bp)
			.filter((depth): depth is number => typeof depth === 'number');
		expect(depths).toEqual([1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10_000]);
		// Every depth write restates the open: the record accepts a depth only on a row whose
		// open the same statement states (`repositories/reads.py` `_RECORD`).
		expect(acts(fetchSpy).slice(1).every((write) => write.act.opened === true)).toBe(true);
	});

	it('sends the final depth when the article closes, even inside the last decile', async () => {
		vi.useFakeTimers();
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		state.noteDepth(4300);
		state.noteDepth(4900);
		vi.advanceTimersByTime(20_000);
		await state.closeArticle();

		const depths = acts(fetchSpy)
			.map((write) => write.act.depth_bp)
			.filter((depth): depth is number => typeof depth === 'number');
		expect(depths).toEqual([4300, 4900]);
	});

	it('a four-second open sends a pass', async () => {
		vi.useFakeTimers();
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		state.noteDepth(10_000);
		vi.advanceTimersByTime(4000);
		await state.closeArticle();

		// Ten seconds beats 100%: the reader left, so the row is a pass whatever the depth says.
		expect(acts(fetchSpy)).toContainEqual({
			path: `/api/editions/${EDITION}/reads/${STORY}`,
			act: { opened: true, passed: true }
		});
	});

	it('a twelve-second open sends no pass', async () => {
		vi.useFakeTimers();
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		vi.advanceTimersByTime(12_000);
		await state.closeArticle();

		expect(acts(fetchSpy).filter((write) => 'passed' in write.act)).toEqual([]);
	});

	it('a second visit measures its own deciles, from its own open', async () => {
		vi.useFakeTimers();
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		state.noteDepth(2000);
		vi.advanceTimersByTime(20_000);
		await state.closeArticle();

		await state.openArticle(item());
		state.noteDepth(2000);
		vi.advanceTimersByTime(20_000);
		await state.closeArticle();

		const depths = acts(fetchSpy)
			.map((write) => write.act.depth_bp)
			.filter((depth): depth is number => typeof depth === 'number');
		// The second visit is a new reading: its decile is sent again, and the record keeps the
		// maximum, so a repeat costs a statement and never a fact.
		expect(depths).toEqual([2000, 2000]);
	});
});

describe('a page seen unopened', () => {
	it('sends one seen per item, once, and none for an item the reader opened', async () => {
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		await state.closeArticle();
		const opened = STORY;
		state.recordSeen([opened, 'item-b', 'item-c']);
		state.recordSeen(['item-b']);

		const seen = acts(fetchSpy).filter((write) => write.act.seen === true);
		expect(seen.map((write) => write.path)).toEqual([
			`/api/editions/${EDITION}/reads/item-b`,
			`/api/editions/${EDITION}/reads/item-c`
		]);
	});

	it('sends nothing when the reader belongs to no edition', () => {
		stubDom();
		const fetchSpy = recording();
		const state = reader({});

		state.recordSeen(['item-b']);

		expect(fetchSpy).not.toHaveBeenCalled();
	});
});

describe('"Not this one"', () => {
	it('records one dismissal for the piece the reader set aside', async () => {
		stubDom();
		const fetchSpy = recording();
		const state = reader({ editionId: EDITION });

		state.dismiss(STORY);

		expect(acts(fetchSpy)).toEqual([
			{ path: `/api/editions/${EDITION}/reads/${STORY}`, act: { dismissed: true } }
		]);
	});

	it('records nothing from a reader that belongs to no edition', () => {
		stubDom();
		const fetchSpy = recording();
		const state = reader({});

		state.dismiss(STORY);

		expect(fetchSpy).not.toHaveBeenCalled();
	});
});

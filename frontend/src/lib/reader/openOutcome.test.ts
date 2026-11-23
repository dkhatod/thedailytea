/**
 * An open is an outcome (ADR-0096 §3c): opening the full article from a paper records it once.
 *
 * The record is the measure the paper's memory is checked against, so the two failure modes are
 * worth pinning: opening from a paper must post exactly one call per item and visit, and a reader
 * that belongs to no edition (a sample paper, or the Library's own article view) must post none —
 * an open from search is not an outcome from the paper.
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

afterEach(() => vi.unstubAllGlobals());

/** A bodyless `{ itemId }`, so the open posts nothing but the id. */
function item() {
	return { ...PLACED.items[0], itemId: STORY, itemVersionId: undefined };
}

describe('the reader records an open as an outcome', () => {
	it('posts one open for an item opened from the paper, and no second call for a re-open', async () => {
		stubDom();
		const fetchSpy = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
		vi.stubGlobal('fetch', fetchSpy);
		const state = reader({ editionId: EDITION });

		await state.openArticle(item());
		await state.closeArticle();
		await state.openArticle(item());

		expect(fetchSpy).toHaveBeenCalledTimes(1);
		const [url, init] = fetchSpy.mock.calls[0] as [string, RequestInit];
		expect(url).toBe(`/api/editions/${EDITION}/reads`);
		expect(init.method).toBe('POST');
		expect(JSON.parse(init.body as string)).toEqual({ item_id: STORY });
	});

	it('posts nothing when the reader belongs to no edition', async () => {
		stubDom();
		const fetchSpy = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
		vi.stubGlobal('fetch', fetchSpy);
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

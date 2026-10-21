import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { EditionDetailDto, EditionListDto, EditionSummaryDto } from '../api/editions';
import { editionReaderPath, loadEdition } from './editions';

const PROFILE = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

function summary(number: number, composed = `2026-10-${10 + number}T10:00:00Z`): EditionSummaryDto {
	return {
		id: `edition-${number}`,
		number,
		composed_at: composed,
		status: 'ready',
		item_count: 1,
		cut_window_count: 0,
		cut_seen_count: 0,
		cut_count: 0
	};
}

function detail(number: number): EditionDetailDto {
	return {
		id: `edition-${number}`,
		profile_id: PROFILE,
		number,
		composed_at: `2026-10-${10 + number}T10:00:00Z`,
		status: 'ready',
		frozen_layout: { schema: 1, name: 'x', sections: [{ key: 'a', title: 'A', span: 12, style: 'list' }] },
		frozen_sources: { feed: { name: 'The Feed', priority: 3, fresh: true } },
		cut_window_count: 0,
		cut_seen_count: 0,
		items: [
			{
				section_key: 'a',
				position: 0,
				title: `Story ${number}`,
				url: 'https://example.com/s',
				reasons: [{ kind: 'included', code: 'matched_feed', params: { alias: 'feed' } }]
			}
		]
	};
}

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

const SCHEDULE = {
	days: [1, 2, 3, 4, 5],
	time: '07:00',
	timezone: 'America/New_York',
	next_compose_at: '2026-10-13T11:00:00Z'
};

/**
 * A fake API: list pages keyed by cursor, details keyed by edition id, and the
 * paper's schedule (`schedule: null` answers 500).
 */
function api(
	pages: Record<string, EditionListDto>,
	details: Record<string, EditionDetailDto>,
	schedule: unknown = SCHEDULE
) {
	return vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
		const url = new URL(String(input));
		if (url.pathname === `/v1/profiles/${PROFILE}/schedule`) {
			return schedule ? json(schedule) : json({ code: 'error' }, 500);
		}
		if (url.pathname === `/v1/profiles/${PROFILE}/editions`) {
			const page = pages[url.searchParams.get('cursor') ?? ''];
			return page ? json(page) : json({ code: 'not_found' }, 404);
		}
		const match = url.pathname.match(/^\/v1\/editions\/(.+)$/);
		const found = match ? details[match[1]] : undefined;
		return found ? json(found) : json({ code: 'not_found' }, 404);
	});
}

/** `token: null` means no session cookie at all. */
function reader(fetchFn: unknown, token: string | null = 'session-token') {
	return { fetch: fetchFn as typeof fetch, cookies: { get: () => token ?? undefined } };
}

beforeEach(() => {
	vi.stubEnv('SAMPLE_EDITIONS', '');
	vi.stubEnv('INTERNAL_API_URL', 'http://api.test');
});

afterEach(() => {
	vi.unstubAllEnvs();
});

describe('loadEdition against the API', () => {
	it('forwards the session cookie on every request', async () => {		const fetchFn = api({ '': { items: [summary(1)], next_cursor: null } }, { 'edition-1': detail(1) });
		await loadEdition(reader(fetchFn), PROFILE, 1);

		// the list, the detail and the schedule
		expect(fetchFn).toHaveBeenCalledTimes(3);
		for (const call of fetchFn.mock.calls) {
			const init = call[1] as RequestInit;
			expect(init.headers).toEqual({ cookie: 'tdt_session=session-token' });
		}
	});

	it('loads the detail of the edition it found, by id', async () => {
		const fetchFn = api(
			{ '': { items: [summary(2), summary(1)], next_cursor: null } },
			{ 'edition-1': detail(1), 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.edition.number).toBe(1);
		expect(data.edition.items[0].title).toBe('Story 1');
		expect(data.edition.items[0].source).toBe('The Feed');
		expect(data.slug).toBe(PROFILE);
	});

	it('sets previous and next from the neighbouring editions', async () => {
		const fetchFn = api(
			{ '': { items: [summary(3), summary(2), summary(1)], next_cursor: null } },
			{ 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.previous?.number).toBe(1);
		expect(data.next?.number).toBe(3);
	});

	it('returns the newest page of editions for the reader sidebar', async () => {
		const fetchFn = api(
			{ '': { items: [summary(3), summary(2), summary(1)], next_cursor: null } },
			{ 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.editions.map((e) => e.number)).toEqual([3, 2, 1]);
		expect(data.hasMore).toBe(false);
	});

	it('flags that the sidebar leaves older editions out', async () => {
		const fetchFn = api(
			{
				'': { items: [summary(3), summary(2)], next_cursor: 'p2' },
				p2: { items: [summary(1)], next_cursor: null }
			},
			{ 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.editions.map((e) => e.number)).toEqual([3, 2]);
		expect(data.hasMore).toBe(true);
	});

	it('reads one page further when the match is the last row of its page', async () => {
		// Edition 2 ends page 1; its older neighbour, 1, is only on page 2.
		const fetchFn = api(
			{
				'': { items: [summary(3), summary(2)], next_cursor: 'p2' },
				p2: { items: [summary(1)], next_cursor: null }
			},
			{ 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.previous?.number).toBe(1);
		expect(data.next?.number).toBe(3);
	});

	it('does not read an extra page when the older neighbour is already known', async () => {
		const fetchFn = api(
			{
				'': { items: [summary(3), summary(2), summary(1)], next_cursor: 'p2' },
				p2: { items: [summary(0)], next_cursor: null }
			},
			{ 'edition-2': detail(2) }
		);
		await loadEdition(reader(fetchFn), PROFILE, 2);
		// one list page, one detail and the schedule
		expect(fetchFn).toHaveBeenCalledTimes(3);
	});

	it('follows the cursor to find an older edition', async () => {
		const fetchFn = api(
			{
				'': { items: [summary(3)], next_cursor: 'p2' },
				p2: { items: [summary(2)], next_cursor: 'p3' },
				p3: { items: [summary(1)], next_cursor: null }
			},
			{ 'edition-1': detail(1) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.edition.number).toBe(1);
		// three list pages, one detail and the schedule
		expect(fetchFn).toHaveBeenCalledTimes(5);
	});

	it('stops paging once the list is older than the number asked for', async () => {
		const fetchFn = api(
			{ '': { items: [summary(9), summary(8)], next_cursor: 'p2' }, p2: { items: [summary(1)], next_cursor: null } },
			{}
		);
		// Number 20 is newer than everything: it can never appear on a later page.
		await expect(loadEdition(reader(fetchFn), PROFILE, 20)).rejects.toMatchObject({ status: 404 });
		// It still reads page 1, because the list is newest first and 20 > 9.
		expect(fetchFn.mock.calls.length).toBeLessThanOrEqual(2);
	});

	it('gives up after a bounded number of pages', async () => {
		const endless = vi.fn(async () =>
			json({ items: [summary(100)], next_cursor: 'again' } satisfies EditionListDto)
		);
		await expect(loadEdition(reader(endless), PROFILE, 1)).rejects.toMatchObject({ status: 404 });
		expect(endless.mock.calls.length).toBeLessThanOrEqual(5);
	});

	it("carries the paper's next scheduled edition", async () => {
		const fetchFn = api({ '': { items: [summary(1)], next_cursor: null } }, { 'edition-1': detail(1) });
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.nextEdition).toEqual({ at: '2026-10-13T11:00:00Z', timezone: 'America/New_York' });
	});

	it('leaves the next edition out when the schedule cannot be read', async () => {
		const fetchFn = api(
			{ '': { items: [summary(1)], next_cursor: null } },
			{ 'edition-1': detail(1) },
			null
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.edition.number).toBe(1);
		expect(data.nextEdition).toBeNull();
	});

	it('leaves the next edition out when none is scheduled', async () => {
		const fetchFn = api(
			{ '': { items: [summary(1)], next_cursor: null } },
			{ 'edition-1': detail(1) },
			{ ...SCHEDULE, next_compose_at: null }
		);
		expect((await loadEdition(reader(fetchFn), PROFILE, 1)).nextEdition).toBeNull();
	});

	it('answers 404 for a number that does not exist', async () => {
		const fetchFn = api({ '': { items: [summary(2), summary(1)], next_cursor: null } }, {});
		await expect(loadEdition(reader(fetchFn), PROFILE, 7)).rejects.toMatchObject({ status: 404 });
	});
});

describe('loadEdition failure mapping', () => {
	it('redirects to /login when the API says the session is not valid', async () => {
		const fetchFn = vi.fn(async () => json({ code: 'authentication_required' }, 401));
		await expect(loadEdition(reader(fetchFn), PROFILE, 1)).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
	});

	it('redirects to /login without calling the API when there is no cookie', async () => {
		const fetchFn = vi.fn();
		await expect(loadEdition(reader(fetchFn, null), PROFILE, 1)).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		expect(fetchFn).not.toHaveBeenCalled();
	});

	it('maps a missing paper to 404', async () => {
		const fetchFn = vi.fn(async () => json({ code: 'not_found' }, 404));
		await expect(loadEdition(reader(fetchFn), PROFILE, 1)).rejects.toMatchObject({ status: 404 });
	});

	it('maps a server error to 502', async () => {
		const fetchFn = vi.fn(async () => json({ code: 'boom' }, 500));
		await expect(loadEdition(reader(fetchFn), PROFILE, 1)).rejects.toMatchObject({ status: 502 });
	});

	it('maps an unreachable API to 503', async () => {
		const fetchFn = vi.fn(async () => {
			throw new TypeError('fetch failed');
		});
		await expect(loadEdition(reader(fetchFn), PROFILE, 1)).rejects.toMatchObject({ status: 503 });
	});

	it('maps a vanished detail to 404', async () => {
		const fetchFn = api({ '': { items: [summary(1)], next_cursor: null } }, {});
		await expect(loadEdition(reader(fetchFn), PROFILE, 1)).rejects.toMatchObject({ status: 404 });
	});
});

describe('loadEdition in sample mode', () => {
	beforeEach(() => vi.stubEnv('SAMPLE_EDITIONS', '1'));
	it('serves a sample edition without calling the API', async () => {
		const fetchFn = vi.fn();
		const data = await loadEdition(reader(fetchFn), 'demo', 42);

		expect(data.edition.number).toBe(42);
		expect(data.previous?.number).toBe(41);
		expect(fetchFn).not.toHaveBeenCalled();
	});

	it('answers 404, not a network error, for a sample paper with an unknown number', async () => {
		const fetchFn = vi.fn();
		await expect(loadEdition(reader(fetchFn), 'demo', 999)).rejects.toMatchObject({ status: 404 });
		expect(fetchFn).not.toHaveBeenCalled();
	});

	it('reads the API for a slug that is not a sample', async () => {
		const fetchFn = vi.fn(async () => {
			throw new TypeError('fetch failed');
		});
		await expect(loadEdition(reader(fetchFn), 'not-a-sample', 1)).rejects.toMatchObject({
			status: 503
		});
		expect(fetchFn).toHaveBeenCalled();
	});
});

describe('editionReaderPath', () => {
	it('builds the reader path from the edition detail', async () => {
		const fetchFn = api({}, { 'edition-2': detail(2) });
		await expect(editionReaderPath(reader(fetchFn), 'edition-2')).resolves.toBe(
			`/papers/${PROFILE}/editions/2`
		);
	});

	it('redirects to /login without calling the API when there is no cookie', async () => {
		const fetchFn = vi.fn();
		await expect(editionReaderPath(reader(fetchFn, null), 'edition-2')).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		expect(fetchFn).not.toHaveBeenCalled();
	});

	it('maps a missing edition to 404', async () => {
		const fetchFn = api({}, {});
		await expect(editionReaderPath(reader(fetchFn), 'nope')).rejects.toMatchObject({ status: 404 });
	});
});

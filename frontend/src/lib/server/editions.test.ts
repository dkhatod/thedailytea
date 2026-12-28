import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { components } from '../api/generated/client';
import { loadEdition } from './editions';

const PROFILE = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

type Lookup = components['schemas']['EditionLookupResponse'];
type LookupSummary = components['schemas']['EditionSummary'];
type EditionDetailResponse = components['schemas']['EditionDetailResponse'];

function summary(number: number, composed = `2026-10-${10 + number}T10:00:00Z`): LookupSummary {
	return {
		id: `edition-${number}`,
		number,
		local_date: composed.slice(0, 10),
		composed_at: composed,
		status: 'ready',
		item_count: 1,
		cut_window_count: 0,
		cut_seen_count: 0,
		cut_count: 0
	};
}

function detail(number: number): EditionDetailResponse {
	return {
		id: `edition-${number}`,
		paper_id: PROFILE,
		number,
		local_date: `2026-10-${10 + number}`,
		composed_at: `2026-10-${10 + number}T10:00:00Z`,
		status: 'ready',
		frozen_layout: { schema: 1, name: 'x', sections: [{ key: 'a', title: 'A', span: 12, style: 'list' }] },
		frozen_sources: { feed: { name: 'The Feed', priority: 3, fresh: true } },
		cut_window_count: 0,
		cut_seen_count: 0,
		owed_pictures: 0,
		paper_generation: 0,
		items: [
			{
				section_key: 'a',
				position: 0,
				title: `Story ${number}`,
				url: 'https://example.com/s',
				open_at: 'reader',
				reasons: [{ kind: 'included', code: 'matched_feed', params: { alias: 'feed' } }]
			}
		]
	};
}

function lookup(editions: LookupSummary[], number: number, hasMore = false): Lookup | null {
	const edition = editions.find((row) => row.number === number);
	if (!edition) return null;
	const older = editions.filter((row) => row.number < number).sort((a, b) => b.number - a.number);
	const newer = editions.filter((row) => row.number > number).sort((a, b) => a.number - b.number);
	return {
		edition,
		previous: older[0] ?? null,
		next: newer[0] ?? null,
		recent: editions,
		has_more: hasMore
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
const RENDER_RECEIPT = {
	receipt_version: 1,
	level: 'render',
	status: 'match',
	complete: true,
	scope: { selection_ran: false, ranking_ran: false, layout_ran: 'none' },
	identity_digest: null,
	recipe_recorded: false,
	checks: [{ name: 'plan', state: 'pass' }],
	stages: [{ name: 'artifacts', state: 'pass' }],
	reasons: [
		{ kind: 'replay', code: 'scope_render_only' },
		{ kind: 'replay', code: 'recipe_unrecorded' }
	]
};

function api(
	editions: LookupSummary[],
	details: Record<string, EditionDetailResponse>,
	schedule: unknown = SCHEDULE,
	hasMore = false,
	replay: unknown = RENDER_RECEIPT
) {
	return vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
		const url = new URL(String(input));
		if (url.pathname === `/v1/papers/${PROFILE}/schedule`) {
			return schedule ? json(schedule) : json({ code: 'error' }, 500);
		}
		const byNumber = url.pathname.match(
			new RegExp(`^/v1/papers/${PROFILE}/editions/by-number/(\\d+)$`)
		);
		if (byNumber) {
			const found = lookup(editions, Number(byNumber[1]), hasMore);
			return found ? json(found) : json({ code: 'not_found' }, 404);
		}
		if (url.pathname.endsWith('/replay')) {
			return typeof replay === 'number' ? json({ code: 'error' }, replay) : json(replay);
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
	vi.stubEnv('INTERNAL_API_URL', 'http://api.test');
});

afterEach(() => {
	vi.unstubAllEnvs();
});

describe('loadEdition against the API', () => {
	it('resolves the edition by number in one call, never scanning the list', async () => {
		const fetchFn = api([summary(3), summary(2), summary(1)], { 'edition-2': detail(2) });
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.edition.number).toBe(2);
		expect(fetchFn).toHaveBeenCalledTimes(4);
		const paths = fetchFn.mock.calls.map((call) => new URL(String(call[0])).pathname);
		expect(paths).toContain(`/v1/papers/${PROFILE}/editions/by-number/2`);
		expect(paths).toContain('/v1/editions/edition-2/replay');
		expect(paths).not.toContain(`/v1/papers/${PROFILE}/editions`);
		for (const call of fetchFn.mock.calls) {
			const init = call[1] as RequestInit;
			expect(init.headers).toEqual({ cookie: 'tdt_session=session-token' });
		}
	});

	it('loads the detail of the edition it found, by id', async () => {
		const fetchFn = api(
			[summary(2), summary(1)],
			{ 'edition-1': detail(1), 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.edition.number).toBe(1);
		expect(data.edition.items[0].title).toBe('Story 1');
		expect(data.edition.items[0].source).toBe('The Feed');
		expect(data.slug).toBe(PROFILE);
		expect(data.edition.planUrl).toBe('/api/editions/edition-1/plan/a4');
	});

	it('sets previous and next from the neighbours the lookup names', async () => {
		const fetchFn = api(
			[summary(3), summary(2), summary(1)],
			{ 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.previous?.number).toBe(1);
		expect(data.next?.number).toBe(3);
	});

	it('returns the newest page of editions for the reader sidebar', async () => {
		const fetchFn = api(
			[summary(3), summary(2), summary(1)],
			{ 'edition-2': detail(2) }
		);
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.editions.map((e) => e.number)).toEqual([3, 2, 1]);
		expect(data.hasMore).toBe(false);
	});

	it('flags that the sidebar leaves older editions out', async () => {
		const fetchFn = api([summary(3), summary(2)], { 'edition-2': detail(2) }, SCHEDULE, true);
		const data = await loadEdition(reader(fetchFn), PROFILE, 2);

		expect(data.editions.map((e) => e.number)).toEqual([3, 2]);
		expect(data.hasMore).toBe(true);
	});

	it('finds an old edition in the same one call as a recent one', async () => {
		const fetchFn = api([summary(3), summary(2), summary(1)], { 'edition-1': detail(1) });
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.edition.number).toBe(1);
		expect(data.previous).toBeNull();
		expect(data.next?.number).toBe(2);
		expect(fetchFn).toHaveBeenCalledTimes(4);
	});

	it('carries the server-bound render stamp with the edition', async () => {
		const fetchFn = api([summary(1)], { 'edition-1': detail(1) });
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);
		expect(data.editionStamp).toMatchObject({
			status: 'match',
			complete: true,
			recipeRecorded: false,
			local: false
		});
		expect(data.editionStamp?.reasons.map((reason) => reason.code)).toEqual([
			'scope_render_only',
			'recipe_unrecorded'
		]);
		const replay = fetchFn.mock.calls.find((call) => String(call[0]).includes('/replay?level=render'));
		expect(String(replay?.[0])).toBe('http://api.test/v1/editions/edition-1/replay?level=render');
	});

	it('keeps the edition readable with a local unavailable stamp when the replay read fails', async () => {
		const fetchFn = api([summary(1)], { 'edition-1': detail(1) }, SCHEDULE, false, 404);
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);
		expect(data.edition.number).toBe(1);
		expect(data.edition.items[0].title).toBe('Story 1');
		expect(data.editionStamp).toMatchObject({ status: 'unavailable', local: true });
		expect(data.editionStamp?.reasons[0]).toMatchObject({ kind: 'local', code: 'receipt_unavailable' });
	});

	it('redirects to login when the replay read says the session expired', async () => {
		const fetchFn = api([summary(1)], { 'edition-1': detail(1) }, SCHEDULE, false, 401);
		await expect(loadEdition(reader(fetchFn), PROFILE, 1)).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
	});

	it("carries the paper's next scheduled edition", async () => {
		const fetchFn = api([summary(1)], { 'edition-1': detail(1) });
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.nextEdition).toEqual({ at: '2026-10-13T11:00:00Z', timezone: 'America/New_York' });
	});

	it('leaves the next edition out when the schedule cannot be read', async () => {
		const fetchFn = api([summary(1)], { 'edition-1': detail(1) }, null);
		const data = await loadEdition(reader(fetchFn), PROFILE, 1);

		expect(data.edition.number).toBe(1);
		expect(data.nextEdition).toBeNull();
	});

	it('leaves the next edition out when none is scheduled', async () => {
		const fetchFn = api(
			[summary(1)],
			{ 'edition-1': detail(1) },
			{ ...SCHEDULE, next_compose_at: null }
		);
		expect((await loadEdition(reader(fetchFn), PROFILE, 1)).nextEdition).toBeNull();
	});

	it('answers 404 for a number that does not exist', async () => {
		const fetchFn = api([summary(2), summary(1)], {});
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
		const fetchFn = api([summary(1)], {});
		await expect(loadEdition(reader(fetchFn), PROFILE, 1)).rejects.toMatchObject({ status: 404 });
	});
});

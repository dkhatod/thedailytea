import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { components } from '../../../../../../lib/api/generated/client';
import type { ReaderPagePlan } from '../../../../../../lib/curated/page-plan';
import { load as loadEditionPage } from '../+page.server';
import { load as loadPrint } from './+page.server';

const PROFILE = '00000000-0000-4000-8000-000000000001';
const EDITION_ID = '10000000-0000-4000-8000-000000000003';
const SCHEDULE = {
	days: [1, 2, 3, 4, 5],
	time: '07:00',
	timezone: 'America/New_York',
	next_compose_at: '2026-10-13T11:00:00Z'
};
const PALETTE = {
	stock: '#f5efe3',
	accent: '#7a2a18',
	paper: '#f5efe3',
	ink: '#1f1a14',
	chalk: '#f5efe3',
	soft: '#6f6656'
};
const PRINT_PALETTE = { ...PALETTE, stock: '#fff', paper: '#fff', ink: '#000', chalk: '#fff' };
const PLAN: ReaderPagePlan = {
	schema_version: '1',
	edition_id: EDITION_ID,
	frame_id: 'a4',
	palette: PALETTE,
	print_palette: PRINT_PALETTE,
	pages: [{ n: 1, role: 'body', primitives: [] }]
};
type EditionDetailResponse = components['schemas']['EditionDetailResponse'];

const DETAIL: EditionDetailResponse = {
	id: EDITION_ID,
	paper_id: PROFILE,
	number: 3,
	local_date: '2026-10-12',
	composed_at: '2026-10-12T10:00:00Z',
	status: 'ready',
	frozen_layout: {
		schema: 1,
		name: 'x',
		sections: [{ key: 'a', title: 'A', span: 12, style: 'list' }]
	},
	frozen_sources: { feed: { name: 'The Feed', priority: 3, fresh: true } },
	cut_window_count: 0,
	cut_seen_count: 0,
	owed_pictures: 0,
	paper_generation: 0,
	items: [
		{
			section_key: 'a',
			position: 0,
			title: 'Story 3',
			url: 'https://example.com/s',
			open_at: 'reader',
			reasons: [{ kind: 'included', code: 'matched_feed', params: { alias: 'feed' } }]
		}
	]
};

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

function signature() {
	return {
		id: EDITION_ID,
		number: 3,
		local_date: '2026-10-12',
		composed_at: '2026-10-12T10:00:00Z',
		status: 'ready',
		item_count: 1,
		cut_window_count: 0,
		cut_seen_count: 0,
		cut_count: 0
	};
}

interface PlanOptions {
	plan?: unknown;
	planStatus?: number;
	planThrows?: boolean;
	editionStatus?: number;
	replay?: unknown;
	replayStatus?: number;
}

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

function api(options: PlanOptions = {}) {
	return vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
		const url = new URL(String(input));
		if (url.pathname === `/v1/papers/${PROFILE}/schedule`) return json(SCHEDULE);
		if (url.pathname === `/v1/papers/${PROFILE}/editions/by-number/3`) {
			if (options.editionStatus) return json({ code: 'not_found' }, options.editionStatus);
			const edition = signature();
			return json({
				edition,
				previous: null,
				next: null,
				recent: [edition],
				has_more: false
			});
		}
		if (/^\/v1\/papers\/[^/]+\/editions\/by-number\/\d+$/.test(url.pathname)) {
			return json({ code: 'not_found' }, 404);
		}
		if (url.pathname === `/v1/editions/${EDITION_ID}`) return json(DETAIL);
		if (url.pathname === `/v1/editions/${EDITION_ID}/replay`) {
			if (options.replayStatus && options.replayStatus !== 200) {
				return json({ code: 'error' }, options.replayStatus);
			}
			return json(options.replay ?? RENDER_RECEIPT);
		}
		if (url.pathname === `/v1/editions/${EDITION_ID}/plan/wire`) {
			if (options.planThrows) throw new TypeError('fetch failed');
			if (options.planStatus && options.planStatus !== 200) {
				return json({ code: 'error' }, options.planStatus);
			}
			return json(options.plan ?? PLAN);
		}
		if (url.pathname === '/v1/reader/prefs') return json({});
		if (url.pathname === '/v1/jobs/failures') return json({ items: [] });
		return json({ code: 'not_found' }, 404);
	});
}

function event(fetchFn: unknown, options: { number?: string; slug?: string; token?: string | null } = {}) {
	const slug = options.slug ?? PROFILE;
	const number = options.number ?? '3';
	const url = new URL(`http://paper.test/papers/${slug}/editions/${number}/print`);
	return {
		params: { slug, number },
		url,
		request: new Request(url),
		cookies: { get: () => (options.token === null ? undefined : (options.token ?? 'session-token')) },
		fetch: fetchFn as typeof fetch,
		setHeaders: vi.fn()
	} as unknown as Parameters<typeof loadPrint>[0];
}

beforeEach(() => {
	vi.stubEnv('INTERNAL_API_URL', 'http://api.test');
});

describe('the static print route load', () => {
	it('returns the edition with its typed A4 plan read once from the wire', async () => {
		const fetchFn = api();
		const result = (await loadPrint(event(fetchFn))) as {
			printPlan: ReaderPagePlan | null;
			edition: { number: number };
		};
		expect(result.printPlan).toEqual(PLAN);
		expect(result.edition.number).toBe(3);
		const planCall = fetchFn.mock.calls.find((call) =>
			String(call[0]).includes('/plan/wire')
		);
		expect(String(planCall?.[0])).toBe(
			`http://api.test/v1/editions/${EDITION_ID}/plan/wire?frame=a4&encoding=identity`
		);
		expect((planCall?.[1] as RequestInit).headers).toEqual({
			cookie: 'tdt_session=session-token',
			'accept-encoding': 'identity'
		});
	});

	it('redirects to login before calling the API without a session', async () => {
		const fetchFn = api();
		await expect(loadPrint(event(fetchFn, { token: null }))).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		expect(fetchFn).not.toHaveBeenCalled();
	});

	it('answers 404 for an invalid edition number', async () => {
		const fetchFn = api();
		await expect(loadPrint(event(fetchFn, { number: '0' }))).rejects.toMatchObject({
			status: 404
		});
		await expect(loadPrint(event(fetchFn, { number: 'abc' }))).rejects.toMatchObject({
			status: 404
		});
		expect(fetchFn).not.toHaveBeenCalled();
	});

	it('answers 404 for an unknown or foreign edition', async () => {
		const fetchFn = api();
		await expect(loadPrint(event(fetchFn, { number: '7' }))).rejects.toMatchObject({
			status: 404
		});
	});

	it('returns no plan when the owned edition has no A4 print output', async () => {
		const fetchFn = api({ planStatus: 404 });
		const result = (await loadPrint(event(fetchFn))) as {
			printPlan: ReaderPagePlan | null;
			edition: { number: number };
		};
		expect(result.printPlan).toBeNull();
		expect(result.edition.number).toBe(3);
	});

	it('redirects to login when the plan read says the session expired', async () => {
		const fetchFn = api({ planStatus: 401 });
		await expect(loadPrint(event(fetchFn))).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
	});

	it('maps a plan server error or unreachable API to 502', async () => {
		await expect(loadPrint(event(api({ planStatus: 500 })))).rejects.toMatchObject({
			status: 502
		});
		await expect(loadPrint(event(api({ planThrows: true })))).rejects.toMatchObject({
			status: 502
		});
	});

	it('rejects a plan that is not this edition\'s A4 sheet', async () => {
		for (const bad of [
			{ ...PLAN, frame_id: 'phone' },
			{ ...PLAN, edition_id: 'another-edition' },
			{ ...PLAN, pages: [] }
		]) {
			await expect(loadPrint(event(api({ plan: bad })))).rejects.toMatchObject({
				status: 502
			});
		}
	});

	it('returns the home zine mode from the query without another plan read', async () => {
		const fetchFn = api();
		const url = new URL(`http://paper.test/papers/${PROFILE}/editions/3/print?home=1`);
		const result = (await loadPrint({
			params: { slug: PROFILE, number: '3' },
			url,
			request: new Request(url),
			cookies: { get: () => 'session-token' },
			fetch: fetchFn as typeof fetch,
			setHeaders: vi.fn()
		} as unknown as Parameters<typeof loadPrint>[0])) as {
			printPlan: ReaderPagePlan | null;
			homePrint: boolean;
		};
		expect(result.homePrint).toBe(true);
		expect(result.printPlan).toEqual(PLAN);
		expect(
			fetchFn.mock.calls.filter((call) => String(call[0]).includes('/plan/wire'))
		).toHaveLength(1);
	});

	it('defaults to the standard A4 print mode', async () => {
		const result = (await loadPrint(event(api()))) as { homePrint: boolean };
		expect(result.homePrint).toBe(false);
	});

	it('carries the server-bound render stamp on the print route', async () => {
		const fetchFn = api();
		const result = (await loadPrint(event(fetchFn))) as {
			editionStamp: { status: string; recipeRecorded: boolean; local: boolean; reasons: { code: string }[] };
		};
		expect(result.editionStamp).toMatchObject({
			status: 'match',
			recipeRecorded: false,
			local: false
		});
		expect(result.editionStamp.reasons.map((reason) => reason.code)).toEqual([
			'scope_render_only',
			'recipe_unrecorded'
		]);
		const replay = fetchFn.mock.calls.find((call) => String(call[0]).endsWith('/replay?level=render'));
		expect(String(replay?.[0])).toBe(
			`http://api.test/v1/editions/${EDITION_ID}/replay?level=render`
		);
	});

	it('keeps the print edition when the replay read fails and stamps it unavailable', async () => {
		const fetchFn = api({ replayStatus: 404 });
		const result = (await loadPrint(event(fetchFn))) as {
			printPlan: ReaderPagePlan | null;
			editionStamp: { status: string; local: boolean; reasons: { code: string }[] };
		};
		expect(result.printPlan).toEqual(PLAN);
		expect(result.editionStamp).toMatchObject({ status: 'unavailable', local: true });
		expect(result.editionStamp.reasons[0].code).toBe('receipt_unavailable');
	});

	it('redirects to login when the replay read says the session expired', async () => {
		await expect(loadPrint(event(api({ replayStatus: 401 })))).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
	});

	it('leaves the normal edition route free of any plan request', async () => {
		const fetchFn = api();
		const result = await loadEditionPage(
			event(fetchFn) as unknown as Parameters<typeof loadEditionPage>[0]
		);
		expect(result?.edition.number).toBe(3);
		expect(result).not.toHaveProperty('printPlan');
		const urls = fetchFn.mock.calls.map((call) => String(call[0]));
		expect(urls.some((url) => url.includes('/plan'))).toBe(false);
	});
});

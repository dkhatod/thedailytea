import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { components } from '../../../../../../lib/api/generated/client';
import { REPLAY_CHECK_NAMES, REPLAY_STAGE_NAMES } from '../../../../../../lib/layout/replayLab';
import { load } from './+page.server';

type Receipt = components['schemas']['EditionReplayResponse'];
const PROFILE = '00000000-0000-4000-8000-000000000001';
const EDITION_ID = '10000000-0000-4000-8000-000000000003';

const SUMMARY = {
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

function receipt(over: Partial<Receipt> = {}): Receipt {
	const level = over.level ?? 'render';
	return {
		receipt_version: 1,
		level,
		status: 'match',
		complete: true,
		scope: {
			selection_ran: level === 'recipe',
			ranking_ran: level === 'recipe',
			layout_ran: level === 'recipe' ? 'replay' : 'none'
		},
		identity_digest: level === 'recipe' ? 'sha256:0123456789abcdef' : null,
		recipe_recorded: level === 'recipe',
		checks: REPLAY_CHECK_NAMES.map((name) => ({ name, state: 'skipped' })),
		stages: REPLAY_STAGE_NAMES.map((name) => ({ name, state: 'skipped' })),
		reasons: level === 'render' ? [{ kind: 'replay', code: 'scope_render_only' }] : [],
		...over
	};
}

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

interface ApiOptions {
	lookupStatus?: number;
	render?: () => Response;
	recipe?: () => Response;
	editionId?: string;
}

function api(options: ApiOptions = {}) {
	const id = options.editionId ?? EDITION_ID;
	return vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
		const url = new URL(String(input));
		if (url.pathname === `/v1/papers/${PROFILE}/editions/by-number/3`) {
			if (options.lookupStatus) return json({ code: 'not_found' }, options.lookupStatus);
			return json({ edition: { ...SUMMARY, id }, previous: null, next: null, recent: [], has_more: false });
		}
		if (url.pathname === `/v1/editions/${id}/replay`) {
			const level = url.searchParams.get('level');
			const bound = id === EDITION_ID ? id : EDITION_ID;
			if (level === 'render') return options.render ? options.render() : json({ ...receipt(), edition_id: bound });
			if (level === 'recipe')
				return options.recipe ? options.recipe() : json({ ...receipt({ level: 'recipe' }), edition_id: bound });
		}
		return json({ code: 'not_found' }, 404);
	});
}

function event(fetchFn: unknown, options: { number?: string; slug?: string; token?: string | null; check?: string } = {}) {
	const slug = options.slug ?? PROFILE;
	const number = options.number ?? '3';
	const query = options.check === undefined ? '' : `?check=${options.check}`;
	const url = new URL(`http://paper.test/papers/${slug}/editions/${number}/replay${query}`);
	const setHeaders = vi.fn();
	return {
		params: { slug, number },
		url,
		request: new Request(url),
		cookies: { get: () => (options.token === null ? undefined : (options.token ?? 'session-token')) },
		fetch: fetchFn as typeof fetch,
		setHeaders
	} as unknown as Parameters<typeof load>[0] & { setHeaders: ReturnType<typeof vi.fn> };
}

beforeEach(() => {
	vi.stubEnv('INTERNAL_API_URL', 'http://api.test');
});

afterEach(() => {
	vi.unstubAllEnvs();
});

describe('the replay lab route load', () => {
	it('loads only the render receipt by default and never runs the recipe', async () => {
		const fetchFn = api();
		const result = (await load(event(fetchFn))) as {
			renderReceipt: { level: string; status: string; statusWord: string };
			recipeReceipt: unknown;
			recipeChecked: boolean;
			edition: { id: string; number: number };
		};
		expect(result.renderReceipt).toMatchObject({
			level: 'render',
			status: 'match',
			statusWord: 'Stored pages verified'
		});
		expect(result.recipeReceipt).toBeNull();
		expect(result.recipeChecked).toBe(false);
		expect(result.edition).toMatchObject({ id: EDITION_ID, number: 3 });
		const urls = fetchFn.mock.calls.map((call) => String(call[0]));
		expect(urls).toEqual([
			`http://api.test/v1/papers/${PROFILE}/editions/by-number/3?limit=100`,
			`http://api.test/v1/editions/${EDITION_ID}/replay?level=render`
		]);
		expect(urls.some((url) => url.includes('level=recipe'))).toBe(false);
		for (const call of fetchFn.mock.calls) {
			expect((call[1] as RequestInit).headers).toEqual({ cookie: 'tdt_session=session-token' });
		}
	});

	it('sends private, no-store for the lab page on every load', async () => {
		const withoutRecipe = event(api());
		await load(withoutRecipe);
		expect(withoutRecipe.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
		const withRecipe = event(api(), { check: 'recipe' });
		await load(withRecipe);
		expect(withRecipe.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
	});

	it('runs render and recipe once each only on an explicit check=recipe request', async () => {
		const fetchFn = api();
		const result = (await load(event(fetchFn, { check: 'recipe' }))) as {
			renderReceipt: { status: string };
			recipeReceipt: { level: string; status: string; statusWord: string } | null;
			recipeChecked: boolean;
		};
		expect(result.recipeChecked).toBe(true);
		expect(result.renderReceipt.status).toBe('match');
		expect(result.recipeReceipt).toMatchObject({
			level: 'recipe',
			status: 'match',
			statusWord: 'Recomposed pages matched'
		});
		const replayCalls = fetchFn.mock.calls.filter((call) => String(call[0]).includes('/replay'));
		expect(replayCalls.map((call) => String(call[0])).sort()).toEqual([
			`http://api.test/v1/editions/${EDITION_ID}/replay?level=recipe`,
			`http://api.test/v1/editions/${EDITION_ID}/replay?level=render`
		]);
		expect(replayCalls).toHaveLength(2);
		for (const call of replayCalls) {
			expect((call[1] as RequestInit).headers).toEqual({ cookie: 'tdt_session=session-token' });
		}
	});

	it('shows an old NULL recipe as render match, recipe not recorded and recipe unavailable on request', async () => {
		const fetchFn = api({
			render: () =>
				json(
					receipt({
						recipe_recorded: false,
						reasons: [
							{ kind: 'replay', code: 'scope_render_only' },
							{ kind: 'replay', code: 'recipe_unrecorded' }
						]
					})
				),
			recipe: () =>
				json(
					receipt({
						level: 'recipe',
						status: 'unavailable',
						complete: false,
						recipe_recorded: false,
						reasons: [{ kind: 'replay', code: 'recipe_unrecorded' }]
					})
				)
		});
		const result = (await load(event(fetchFn, { check: 'recipe' }))) as {
			renderReceipt: { status: string; recipeRecorded: boolean; reasons: { code: string }[] };
			recipeReceipt: { status: string; statusWord: string; reasons: { code: string; label: string }[] };
		};
		expect(result.renderReceipt).toMatchObject({ status: 'match', recipeRecorded: false });
		expect(result.renderReceipt.reasons.map((reason) => reason.code)).toEqual([
			'scope_render_only',
			'recipe_unrecorded'
		]);
		expect(result.recipeReceipt).toMatchObject({
			status: 'unavailable',
			statusWord: 'Recomposed pages unavailable'
		});
		expect(result.recipeReceipt.reasons[0]).toMatchObject({
			code: 'recipe_unrecorded',
			label: 'Recipe not recorded'
		});
	});

	it('answers 404 for an invalid number and for an unknown or foreign edition without a replay read', async () => {
		for (const number of ['0', 'abc', '1.5']) {
			const fetchFn = api();
			await expect(load(event(fetchFn, { number }))).rejects.toMatchObject({ status: 404 });
			expect(fetchFn).not.toHaveBeenCalled();
		}
		const fetchFn = api({ lookupStatus: 404 });
		await expect(load(event(fetchFn))).rejects.toMatchObject({ status: 404 });
		const urls = fetchFn.mock.calls.map((call) => String(call[0]));
		expect(urls.some((url) => url.includes('/replay'))).toBe(false);
	});

	it('redirects to login without a cookie or when lookup or a replay read says the session expired', async () => {
		const unused = api();
		await expect(load(event(unused, { token: null }))).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		expect(unused).not.toHaveBeenCalled();
		await expect(load(event(api({ lookupStatus: 401 })))).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		await expect(load(event(api({ render: () => json({ code: 'authentication_required' }, 401) })))).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		await expect(
			load(event(api({ recipe: () => json({ code: 'authentication_required' }, 401) }), { check: 'recipe' }))
		).rejects.toMatchObject({ status: 303, location: '/login' });
	});

	it('keeps the other card when one level fails, is malformed, wrong-level or names another edition', async () => {
		const renderFails = [
			() => json({ code: 'boom' }, 502),
			() => new Response('not json', { status: 200 }),
			() => json(receipt({ level: 'recipe' })),
			() => json({ ...receipt(), edition_id: 'another-edition' })
		];
		for (const render of renderFails) {
			const result = (await load(event(api({ render }), { check: 'recipe' }))) as {
				renderReceipt: { level: string; status: string; local: boolean; reasons: { code: string; label: string }[] };
				recipeReceipt: { status: string; local: boolean };
			};
			expect(result.renderReceipt).toMatchObject({
				level: 'render',
				status: 'unavailable',
				local: true
			});
			expect(result.renderReceipt.reasons[0]).toMatchObject({
				code: 'receipt_unavailable',
				label: 'Render check unavailable'
			});
			expect(result.recipeReceipt).toMatchObject({ status: 'match', local: false });
		}
		const recipeFails = [
			() => json({ code: 'boom' }, 502),
			() => new Response('not json', { status: 200 }),
			() => json(receipt({ level: 'render' })),
			() => json({ ...receipt({ level: 'recipe' }), edition_id: 'another-edition' })
		];
		for (const recipe of recipeFails) {
			const result = (await load(event(api({ recipe }), { check: 'recipe' }))) as {
				renderReceipt: { status: string; local: boolean };
				recipeReceipt: { level: string; status: string; local: boolean; reasons: { code: string; label: string }[] };
			};
			expect(result.renderReceipt).toMatchObject({ status: 'match', local: false });
			expect(result.recipeReceipt).toMatchObject({
				level: 'recipe',
				status: 'unavailable',
				local: true
			});
			expect(result.recipeReceipt.reasons[0]).toMatchObject({
				code: 'receipt_unavailable',
				label: 'Recipe check unavailable'
			});
		}
	});

	it('ties both receipts to the edition id resolved by the owner lookup', async () => {
		const otherId = '10000000-0000-4000-8000-000000000099';
		const fetchFn = api({ editionId: otherId });
		const result = (await load(event(fetchFn, { check: 'recipe' }))) as {
			edition: { id: string };
			renderReceipt: { status: string; local: boolean };
			recipeReceipt: { status: string; local: boolean };
		};
		expect(result.edition.id).toBe(otherId);
		expect(result.renderReceipt).toMatchObject({ status: 'unavailable', local: true });
		expect(result.recipeReceipt).toMatchObject({ status: 'unavailable', local: true });
	});
});

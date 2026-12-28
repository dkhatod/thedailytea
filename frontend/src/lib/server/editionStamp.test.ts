import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { components } from '../api/generated/client';
import { STAMP_REASON_WORDS } from '../layout/editionStamp';
import { loadEditionStamp, parseRenderReceipt } from './editionStamp';

type Receipt = components['schemas']['EditionReplayResponse'];
const EDITION_ID = '10000000-0000-4000-8000-000000000003';
const CHECK_NAMES = [
	'recipe',
	'recipe_digest',
	'engine',
	'style',
	'presentation',
	'inputs',
	'sections',
	'materials',
	'picture_facts',
	'strategy',
	'proposal',
	'plan',
	'wire',
	'manifest',
	'assets',
	'inclusions',
	'shipped'
] as const;
const STAGE_NAMES = ['inputs', 'compose', 'fit', 'artifacts', 'verify'] as const;

function receipt(over: Partial<Receipt> = {}): Receipt {
	return {
		receipt_version: 1,
		level: 'render',
		status: 'match',
		complete: true,
		scope: { selection_ran: false, ranking_ran: false, layout_ran: 'none' },
		identity_digest: null,
		recipe_recorded: false,
		checks: CHECK_NAMES.map((name) => ({ name, state: 'skipped' })),
		stages: STAGE_NAMES.map((name) => ({ name, state: 'skipped' })),
		reasons: [
			{ kind: 'replay', code: 'scope_render_only' },
			{ kind: 'replay', code: 'recipe_unrecorded' }
		],
		...over
	};
}

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

function reader(fetchFn: unknown, token: string | null = 'session-token') {
	return { fetch: fetchFn as typeof fetch, cookies: { get: () => token ?? undefined } };
}

beforeEach(() => {
	vi.stubEnv('INTERNAL_API_URL', 'http://api.test');
});

afterEach(() => {
	vi.unstubAllEnvs();
});

describe('the server render receipt read', () => {
	it('asks the owner-scoped render route with the session cookie and never the recipe level', async () => {
		const fetchFn = vi.fn(async () => json(receipt()));
		const view = await loadEditionStamp(reader(fetchFn), EDITION_ID);
		expect(view.status).toBe('match');
		expect(view.recipeRecorded).toBe(false);
		expect(fetchFn).toHaveBeenCalledTimes(1);
		const [url, init] = fetchFn.mock.calls[0] as unknown as [string, RequestInit];
		expect(url).toBe('http://api.test/v1/editions/' + EDITION_ID + '/replay?level=render');
		expect(url).not.toContain('level=recipe');
		expect(init.headers).toEqual({ cookie: 'tdt_session=session-token' });
	});

	it('redirects to login when the replay read says the session expired', async () => {
		const fetchFn = vi.fn(async () => json({ code: 'authentication_required' }, 401));
		await expect(loadEditionStamp(reader(fetchFn), EDITION_ID)).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
	});

	it('redirects to login without a session cookie', async () => {
		const fetchFn = vi.fn();
		await expect(loadEditionStamp(reader(fetchFn, null), EDITION_ID)).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		expect(fetchFn).not.toHaveBeenCalled();
	});

	it('maps replay 404, server errors, network failure and malformed bodies to the local unavailable view', async () => {
		const cases = [
			vi.fn(async () => json({ code: 'not_found' }, 404)),
			vi.fn(async () => json({ code: 'boom' }, 502)),
			vi.fn(async () => {
				throw new TypeError('fetch failed');
			}),
			vi.fn(async () => new Response('not json', { status: 200 })),
			vi.fn(async () => json({ receipt_version: 1, level: 'render' }))
		];
		for (const fetchFn of cases) {
			const view = await loadEditionStamp(reader(fetchFn), EDITION_ID);
			expect(view.status).toBe('unavailable');
			expect(view.local).toBe(true);
			expect(view.reasons[0]).toMatchObject({
				kind: 'local',
				code: 'receipt_unavailable',
				label: STAMP_REASON_WORDS.receipt_unavailable
			});
		}
	});
});

describe('render receipt parsing', () => {
	it('accepts the generated render receipt shape', () => {
		expect(parseRenderReceipt(receipt(), EDITION_ID)).toEqual(receipt());
	});

	it('rejects a recipe-level receipt for the reader stamp', () => {
		expect(parseRenderReceipt(receipt({ level: 'recipe' }), EDITION_ID)).toBeNull();
	});

	it('rejects a receipt that names another edition', () => {
		const foreign = { ...receipt(), edition_id: 'another-edition' };
		expect(parseRenderReceipt(foreign, EDITION_ID)).toBeNull();
	});

	it('rejects unknown status, non-boolean flags, malformed checks, stages and reasons', () => {
		const bad = [
			{ ...receipt(), status: 'maybe' },
			{ ...receipt(), complete: 'yes' },
			{ ...receipt(), recipe_recorded: 1 },
			{ ...receipt(), checks: [{ name: 'recipe', state: 'unknown' }] },
			{ ...receipt(), stages: 'none' },
			{ ...receipt(), reasons: [{ kind: 'other', code: 'scope_render_only' }] },
			{ ...receipt(), reasons: [{ kind: 'replay', code: 'plan_differs', params: { bad: [1] } }] }
		];
		for (const body of bad) expect(parseRenderReceipt(body, EDITION_ID)).toBeNull();
	});
});

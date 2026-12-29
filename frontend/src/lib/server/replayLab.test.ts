import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { components } from '../api/generated/client';
import { STAMP_REASON_WORDS } from '../layout/editionStamp';
import { REPLAY_CHECK_NAMES, REPLAY_STAGE_NAMES } from '../layout/replayLab';
import { parseReplayReceipt } from './editionStamp';
import { loadReplayReceipt } from './replayLab';

type Receipt = components['schemas']['EditionReplayResponse'];
const EDITION_ID = '10000000-0000-4000-8000-000000000003';

function receipt(over: Partial<Receipt> = {}): Receipt {
	const level = over.level ?? 'render';
	return {
		receipt_version: 1,
		level,
		status: 'match',
		complete: true,
		scope: { selection_ran: false, ranking_ran: false, layout_ran: 'none' },
		identity_digest: null,
		recipe_recorded: false,
		checks: REPLAY_CHECK_NAMES.map((name) => ({ name, state: 'skipped' })),
		stages: REPLAY_STAGE_NAMES.map((name) => ({ name, state: 'skipped' })),
		reasons: [{ kind: 'replay', code: 'scope_render_only' }],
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

describe('the server replay receipt read', () => {
	it('asks the render level with the session cookie and only that level', async () => {
		const fetchFn = vi.fn(async () => json(receipt()));
		const view = await loadReplayReceipt(reader(fetchFn), EDITION_ID, 'render');
		expect(view.level).toBe('render');
		expect(view.status).toBe('match');
		expect(view.statusWord).toBe('Stored pages verified');
		expect(fetchFn).toHaveBeenCalledTimes(1);
		const [url, init] = fetchFn.mock.calls[0] as unknown as [string, RequestInit];
		expect(url).toBe('http://api.test/v1/editions/' + EDITION_ID + '/replay?level=render');
		expect(url).not.toContain('level=recipe');
		expect(init.headers).toEqual({ cookie: 'tdt_session=session-token' });
	});

	it('asks the recipe level only when explicitly requested and reads the recipe receipt', async () => {
		const fetchFn = vi.fn(async () => json(receipt({ level: 'recipe', recipe_recorded: true })));
		const view = await loadReplayReceipt(reader(fetchFn), EDITION_ID, 'recipe');
		expect(view.level).toBe('recipe');
		expect(view.statusWord).toBe('Recomposed pages matched');
		expect(fetchFn).toHaveBeenCalledTimes(1);
		const [url, init] = fetchFn.mock.calls[0] as unknown as [string, RequestInit];
		expect(url).toBe('http://api.test/v1/editions/' + EDITION_ID + '/replay?level=recipe');
		expect(init.headers).toEqual({ cookie: 'tdt_session=session-token' });
	});

	it('redirects to login without a cookie and when the API says the session expired', async () => {
		const unused = vi.fn();
		await expect(loadReplayReceipt(reader(unused, null), EDITION_ID, 'render')).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		expect(unused).not.toHaveBeenCalled();
		const expired = vi.fn(async () => json({ code: 'authentication_required' }, 401));
		await expect(loadReplayReceipt(reader(expired), EDITION_ID, 'recipe')).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
	});

	it('makes a failed or malformed read unavailable for that level only', async () => {
		const cases = [
			vi.fn(async () => json({ code: 'not_found' }, 404)),
			vi.fn(async () => json({ code: 'boom' }, 502)),
			vi.fn(async () => {
				throw new TypeError('fetch failed');
			}),
			vi.fn(async () => new Response('not json', { status: 200 })),
			vi.fn(async () => json(receipt({ level: 'render' })))
		];
		for (const fetchFn of cases) {
			const view = await loadReplayReceipt(reader(fetchFn), EDITION_ID, 'recipe');
			expect(view.level).toBe('recipe');
			expect(view.status).toBe('unavailable');
			expect(view.local).toBe(true);
			expect(view.statusWord).toBe('Recomposed pages unavailable');
			expect(view.reasons[0]).toMatchObject({
				kind: 'local',
				code: 'receipt_unavailable',
				label: 'Recipe check unavailable'
			});
		}
	});
});

describe('replay receipt parsing for both levels', () => {
	it('accepts the generated render and recipe receipt shapes at their own level', () => {
		expect(parseReplayReceipt(receipt(), EDITION_ID, 'render')).toEqual(receipt());
		const recipe = receipt({ level: 'recipe', recipe_recorded: true });
		expect(parseReplayReceipt(recipe, EDITION_ID, 'recipe')).toEqual(recipe);
	});

	it('rejects a receipt at the wrong level or bound to another edition', () => {
		expect(parseReplayReceipt(receipt({ level: 'recipe' }), EDITION_ID, 'render')).toBeNull();
		expect(parseReplayReceipt(receipt({ level: 'render' }), EDITION_ID, 'recipe')).toBeNull();
		expect(parseReplayReceipt({ ...receipt(), edition_id: 'another' }, EDITION_ID, 'render')).toBeNull();
	});

	it('rejects malformed status, flags, steps, reasons and receipt versions', () => {
		const bad = [
			{ ...receipt(), receipt_version: 2 },
			{ ...receipt(), status: 'maybe' },
			{ ...receipt(), complete: 'yes' },
			{ ...receipt(), recipe_recorded: 1 },
			{ ...receipt(), checks: [{ name: 'recipe', state: 'unknown' }] },
			{ ...receipt(), stages: 'none' },
			{ ...receipt(), reasons: [{ kind: 'other', code: 'scope_render_only' }] },
			{ ...receipt(), reasons: [{ kind: 'replay', code: 'plan_differs', params: { bad: [1] } }] }
		];
		for (const body of bad) expect(parseReplayReceipt(body, EDITION_ID, 'render')).toBeNull();
	});

	it('keeps the local reason word defined in the shared table', () => {
		expect(STAMP_REASON_WORDS.receipt_unavailable).toBe('Render check unavailable');
	});
});

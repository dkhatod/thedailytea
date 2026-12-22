import { describe, expect, it, vi } from 'vitest';
import { load } from './+page.server';

const PROFILE = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

type Call = { path: string; method: string };

/** The onboarding load only needs these fields from the SvelteKit event. */
function event(search: string, responses: Record<string, unknown>): Parameters<typeof load>[0] & { calls: Call[] } {
	const calls: Call[] = [];
	const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
		const { pathname } = new URL(String(input));
		calls.push({ path: pathname, method: init?.method ?? 'GET' });
		const body = responses[pathname];
		return body === undefined ? json({ code: 'not_found' }, 404) : json(body);
	});
	const url = new URL(`http://localhost/onboarding?${search}`);
	return {
		fetch: fetch as typeof fetch,
		cookies: { get: () => 'session-token', set: vi.fn() },
		request: new Request(url),
		url,
		calls
	} as unknown as Parameters<typeof load>[0] & { calls: Call[] };
}

describe('onboarding load', () => {
	it('returns the ready stage (and the reader path) when the job has succeeded and the first edition exists', async () => {
		const request = event(`profile=${PROFILE}&job=42`, {
			'/v1/jobs/42': { status: 'succeeded', error: null },
			[`/v1/profiles/${PROFILE}/editions`]: { items: [{ id: 'e-1', number: 3 }] }
		});
		const result = (await load(request)) as { stage: string; readerPath: string };

		expect(request.cookies.set).toHaveBeenCalledWith('tdt_pending_delivery', '1', {
			path: '/home', httpOnly: true, sameSite: 'lax', secure: false, maxAge: 300
		});

		expect(result).toMatchObject({
			stage: 'ready',
			readerPath: `/papers/${PROFILE}/editions/3`
		});
	});

	it('does not open home when a succeeded job has no first edition', async () => {
		const data = await load(
			event(`profile=${PROFILE}&job=42`, {
				'/v1/jobs/42': { status: 'succeeded', error: null },
				[`/v1/profiles/${PROFILE}/editions`]: { items: [] }
			})
		);

		expect(data).toMatchObject({
			stage: 'error',
			message: 'The job finished, but the first edition could not be found. Open your paper and try again.'
		});
	});

	it('still shows progress while the job runs', async () => {
		const data = (await load(
			event(`profile=${PROFILE}&job=42`, {
				'/v1/jobs/42': { status: 'running', error: null },
				[`/v1/profiles/${PROFILE}/editions`]: { items: [] },
				[`/v1/profiles/${PROFILE}/sources`]: [
					{ id: 's-1', last_run_status: 'ok', last_run_at: '2026-10-31T07:00:00Z' },
					{ id: 's-2', last_run_status: 'running', last_run_at: '2026-10-31T07:00:00Z' },
					{ id: 's-3', last_run_status: null, last_run_at: null }
				]
			})
		)) as { stage: string; reveal: { phase: string; work: { stage: string; done: number; total: number } } };

		expect(data.stage).toBe('progress');
		expect(data.reveal.phase).toBe('steeping');
		expect(data.reveal.work).toMatchObject({ stage: 'fetching', done: 1, total: 3 });
	});

	it('carries the scene on the ready stage so the first paint is the scene', async () => {
		const data = (await load(
			event(`profile=${PROFILE}&job=42`, {
				'/v1/jobs/42': { status: 'succeeded', error: null },
				[`/v1/profiles/${PROFILE}/editions`]: { items: [{ id: 'e-1', number: 3 }] }
			})
		)) as { reveal: { phase: string; target: string | null } };

		expect(data.reveal.phase).toBe('ready');
		expect(data.reveal.target).toBe(`/papers/${PROFILE}/editions/3`);
	});

	it('keeps pouring when the source list cannot be read, without inventing counts', async () => {
		const data = (await load(
			event(`profile=${PROFILE}&job=42`, {
				'/v1/jobs/42': { status: 'running', error: null },
				[`/v1/profiles/${PROFILE}/editions`]: { items: [] }
			})
		)) as { reveal: { work: { detail: string; fraction: number | null } } };

		expect(data.reveal.work.detail).toBe('Working');
		expect(data.reveal.work.fraction).toBeNull();
	});

	it('explicitly ensures the paper and shows only what is linked to it', async () => {
		const request = event('', {
			'/v1/onboarding/paper': { profile_id: PROFILE, name: 'Ada Daily Tea' },
			[`/v1/profiles/${PROFILE}/sources`]: [{ id: 's-1', name: 'Platformer' }],
			'/v1/source-catalog': { items: [{ id: 'platformer', name: 'Platformer' }] },
			'/v1/plugins': []
		});
		const data = (await load(request)) as {
			stage: string;
			paper: { id: string; name: string };
			sources: unknown[];
			catalog: unknown[];
		};

		expect(data.stage).toBe('welcome');
		expect(data.paper).toEqual({ id: PROFILE, name: 'Ada Daily Tea' });
		expect(data.sources).toHaveLength(1);
		expect(data.catalog).toHaveLength(1);
		expect(request.calls).toContainEqual({ path: '/v1/onboarding/paper', method: 'PUT' });
		expect(request.calls).toContainEqual({
			path: '/v1/source-catalog',
			method: 'GET'
		});
		expect(request.calls.map((call) => call.path)).not.toContain('/v1/onboarding/catalog');
	});

	it('still opens when the suggestions cannot be loaded', async () => {
		const data = (await load(
			event('', {
				'/v1/onboarding/paper': { profile_id: PROFILE, name: 'Tea' },
				[`/v1/profiles/${PROFILE}/sources`]: []
			})
		)) as { stage: string; catalog: unknown[] };

		expect(data.stage).toBe('welcome');
		expect(data.catalog).toEqual([]);
	});

	it('says so when the paper cannot be prepared', async () => {
		const data = (await load(event('', {}))) as { stage: string; paper: unknown };
		expect(data.stage).toBe('error');
		expect(data.paper).toBeNull();
	});
});

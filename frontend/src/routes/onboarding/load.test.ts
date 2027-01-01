import { describe, expect, it, vi } from 'vitest';
import { load } from './+page.server';

const PROFILE = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

/** The onboarding load only needs these four fields from the SvelteKit event. */
function event(search: string, responses: Record<string, unknown>): Parameters<typeof load>[0] {
	const fetch = vi.fn(async (input: RequestInfo | URL) => {
		const { pathname } = new URL(String(input));
		const body = responses[pathname];
		return body === undefined ? json({ code: 'not_found' }, 404) : json(body);
	});
	const url = new URL(`http://localhost/onboarding?${search}`);
	return {
		fetch: fetch as typeof fetch,
		cookies: { get: () => 'session-token', set: vi.fn() },
		request: new Request(url),
		url
	} as unknown as Parameters<typeof load>[0];
}

describe('onboarding load', () => {
	it('returns the ready stage (and the reader path) when the job has succeeded and the first edition exists', async () => {
		const request = event(`profile=${PROFILE}&job=42`, {
			'/v1/jobs/42': { status: 'succeeded', error: null },
			[`/v1/papers/${PROFILE}/editions`]: { items: [{ id: 'e-1', number: 3 }] }
		});
		const result = (await load(request)) as { stage: string; readerPath: string };

		// The delivery cookie is still set: the home page plays its own arrival.
		expect(request.cookies.set).toHaveBeenCalledWith('tdt_pending_delivery', '1', {
			path: '/home', httpOnly: true, sameSite: 'lax', secure: false, maxAge: 300
		});

		// No redirect: the client reveals the reader from the ready payload.
		expect(result).toMatchObject({
			stage: 'ready',
			readerPath: `/papers/${PROFILE}/editions/3`
		});
	});

	it('does not open home when a succeeded job has no first edition', async () => {
		const data = await load(
			event(`profile=${PROFILE}&job=42`, {
				'/v1/jobs/42': { status: 'succeeded', error: null },
				[`/v1/papers/${PROFILE}/editions`]: { items: [] }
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
				[`/v1/papers/${PROFILE}/editions`]: { items: [] },
				[`/v1/papers/${PROFILE}/sources`]: [
					{ id: 's-1', last_run_status: 'ok', last_run_at: '2026-10-31T07:00:00Z' },
					{ id: 's-2', last_run_status: 'running', last_run_at: '2026-10-31T07:00:00Z' },
					{ id: 's-3', last_run_status: null, last_run_at: null }
				]
			})
		)) as { stage: string; reveal: { phase: string; work: { stage: string; done: number; total: number } } };

		expect(data.stage).toBe('progress');
		// The scene's data rides on the load, so it is server-rendered: no card.
		expect(data.reveal.phase).toBe('steeping');
		expect(data.reveal.work).toMatchObject({ stage: 'fetching', done: 1, total: 3 });
	});

	it('carries the scene on the ready stage so the first paint is the scene', async () => {
		const data = (await load(
			event(`profile=${PROFILE}&job=42`, {
				'/v1/jobs/42': { status: 'succeeded', error: null },
				[`/v1/papers/${PROFILE}/editions`]: { items: [{ id: 'e-1', number: 3 }] }
			})
		)) as { reveal: { phase: string; target: string | null } };

		expect(data.reveal.phase).toBe('ready');
		expect(data.reveal.target).toBe(`/papers/${PROFILE}/editions/3`);
	});

	it('keeps pouring when the source list cannot be read, without inventing counts', async () => {
		const data = (await load(
			event(`profile=${PROFILE}&job=42`, {
				'/v1/jobs/42': { status: 'running', error: null },
				[`/v1/papers/${PROFILE}/editions`]: { items: [] }
			})
		)) as { reveal: { work: { detail: string; fraction: number | null } } };

		expect(data.reveal.work.detail).toBe('Working');
		expect(data.reveal.work.fraction).toBeNull();
	});

	it('opens on the default paper with its sources already followed', async () => {
		const data = (await load(
			event('', {
				'/v1/onboarding/paper': { paper_id: PROFILE, name: 'Ada Daily Tea' },
				[`/v1/papers/${PROFILE}/sources`]: [{ id: 's-1', name: 'Platformer' }],
				'/v1/onboarding/catalog': [{ alias: 'platformer', name: 'Platformer' }]
			})
		)) as {
			stage: string;
			paper: { id: string; name: string };
			sources: unknown[];
			catalog: unknown[];
		};

		expect(data.stage).toBe('welcome');
		expect(data.paper).toEqual({ id: PROFILE, name: 'Ada Daily Tea' });
		expect(data.sources).toHaveLength(1);
		expect(data.catalog).toHaveLength(1);
	});

	it('still opens when the suggestions cannot be loaded', async () => {
		const data = (await load(
			event('', {
				'/v1/onboarding/paper': { paper_id: PROFILE, name: 'Tea' },
				[`/v1/papers/${PROFILE}/sources`]: []
			})
		)) as { stage: string; catalog: unknown[] };

		expect(data.stage).toBe('welcome');
		expect(data.catalog).toEqual([]);
	});

	it('opens the setup card for a platform link without leaving onboarding', async () => {
		const plugin = { id: 'youtube', name: 'YouTube', version: '1.0.0', config_schema: { type: 'object', properties: {} } };
		const data = (await load(
			event('setup=youtube&link=https%3A%2F%2Fwww.youtube.com%2F%40veritasium', {
				'/v1/onboarding/paper': { paper_id: PROFILE, name: 'Ada Daily Tea' },
				[`/v1/papers/${PROFILE}/sources`]: [],
				'/v1/onboarding/catalog': [],
				'/v1/plugins': [plugin]
			})
		)) as { openSetup: typeof plugin | null; setupLink: string | null };

		expect(data.openSetup).toEqual(plugin);
		expect(data.setupLink).toBe('https://www.youtube.com/@veritasium');
	});

	it('says so when the paper cannot be prepared', async () => {
		const data = (await load(event('', {}))) as { stage: string; paper: unknown };
		expect(data.stage).toBe('error');
		expect(data.paper).toBeNull();
	});
});

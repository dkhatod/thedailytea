import { isRedirect } from '@sveltejs/kit';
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

/** Capture what `load` throws, so a redirect can be asserted instead of escaping. */
async function thrown(fn: () => unknown): Promise<unknown> {
	try {
		await fn();
	} catch (e) {
		return e;
	}
	return null;
}

describe('onboarding load', () => {
	it('opens home for delivery when the job has succeeded and the first edition exists', async () => {
		const request = event(`profile=${PROFILE}&job=42`, {
					'/v1/jobs/42': { status: 'succeeded', error: null },
					[`/v1/profiles/${PROFILE}/editions`]: { items: [{ id: 'e-1', number: 3 }] }
				});
		const result = await thrown(() => load(request));
		expect(request.cookies.set).toHaveBeenCalledWith('tdt_pending_delivery', '1', {
			path: '/home', httpOnly: true, sameSite: 'lax', secure: false, maxAge: 300
		});

		expect(isRedirect(result)).toBe(true);
		expect(result).toMatchObject({ status: 303, location: '/home' });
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
				[`/v1/profiles/${PROFILE}/editions`]: { items: [] }
			})
		)) as { stage: string };

		expect(data.stage).toBe('progress');
	});

	it('opens on the default paper with its sources already followed', async () => {
		const data = (await load(
			event('', {
				'/v1/onboarding/paper': { profile_id: PROFILE, name: 'Ada Daily Tea' },
				[`/v1/profiles/${PROFILE}/sources`]: [{ id: 's-1', name: 'Platformer' }],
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

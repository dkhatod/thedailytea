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
function event(
	search: string,
	responses: Record<string, unknown>
): Parameters<typeof load>[0] {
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
			[`/v1/profiles/${PROFILE}/editions`]: { items: [{ id: 'e-1', number: 3 }] }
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
});

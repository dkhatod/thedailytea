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
		cookies: { get: () => 'session-token' },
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
	it('opens the first edition reader when the job has succeeded', async () => {
		const result = await thrown(() =>
			load(
				event(`profile=${PROFILE}&job=42`, {
					'/v1/jobs/42': { status: 'succeeded', error: null },
					[`/v1/profiles/${PROFILE}/editions`]: { items: [{ id: 'e-1', number: 3 }] }
				})
			)
		);

		expect(isRedirect(result)).toBe(true);
		expect((result as { location: string }).location).toBe(`/papers/${PROFILE}/editions/3`);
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

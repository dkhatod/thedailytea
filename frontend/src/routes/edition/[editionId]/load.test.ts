import { isRedirect } from '@sveltejs/kit';
import { describe, expect, it, vi } from 'vitest';
import { load } from './+page.server';

const PROFILE = '3c865e07-e43b-4504-a476-47fec4ec9b8a';
const EDITION = '10000000-0000-4000-8000-000000000002';

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

/** The route only needs these fields from the SvelteKit event. */
function event(editionId: string, body: unknown, status = 200): Parameters<typeof load>[0] {
	const fetch = vi.fn(async () => json(body, status));
	const url = new URL(`http://localhost/edition/${editionId}`);
	return {
		params: { editionId },
		fetch: fetch as typeof fetch,
		cookies: { get: () => 'session-token' },
		request: new Request(url),
		url
	} as unknown as Parameters<typeof load>[0];
}

function detail(number: number) {
	return {
		id: EDITION,
		profile_id: PROFILE,
		number,
		composed_at: '2026-10-13T10:02:00Z',
		status: 'ready',
		frozen_layout: {},
		frozen_sources: {},
		cut_window_count: 0,
		cut_seen_count: 0,
		items: []
	};
}

async function thrown(fn: () => unknown): Promise<unknown> {
	try {
		await fn();
	} catch (e) {
		return e;
	}
	return null;
}

describe('the legacy edition URL', () => {
	it('redirects to the reader page for the edition id', async () => {
		const result = await thrown(() => load(event(EDITION, detail(2))));

		expect(isRedirect(result)).toBe(true);
		expect((result as { location: string }).location).toBe(`/papers/${PROFILE}/editions/2`);
	});

	it('answers 404 for an edition the API does not know', async () => {
		const result = await thrown(() => load(event(EDITION, { code: 'not_found' }, 404)));
		expect(result).toMatchObject({ status: 404 });
	});

	it('answers 404 without calling the API for a malformed id', async () => {
		const result = await thrown(() => load(event('not-a-uuid', detail(2))));
		expect(result).toMatchObject({ status: 404 });
	});
});

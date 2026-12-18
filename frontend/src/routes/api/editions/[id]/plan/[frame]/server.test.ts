import { gunzipSync } from 'node:zlib';
import { describe, expect, it, vi } from 'vitest';
import { GET } from './+server';

const PLAN = {
	edition_id: 'ed-1',
	frame_id: 'a4',
	schema_version: '10',
	pages: [{ n: 1, role: 'lead', primitives: [] }]
};

function event(headers: Record<string, string> = { accept_encoding: 'gzip' }) {
	const url = new URL('https://paper.test/api/editions/ed-1/plan/a4');
	const request = new Request(url, {
		headers: Object.fromEntries(
			Object.entries(headers).map(([key, value]) => [key.replaceAll('_', '-'), value])
		)
	});
	const fetch = vi
		.fn<typeof globalThis.fetch>()
		.mockResolvedValue(
			new Response(JSON.stringify({ page_plan: PLAN }), {
				status: 200,
				headers: { 'content-type': 'application/json' }
			})
		);
	return {
		params: { id: 'ed-1', frame: 'a4' },
		url,
		request,
		cookies: { get: () => 'session-token' },
		fetch
	} as unknown as Parameters<typeof GET>[0];
}

async function call(headers: Record<string, string> = { accept_encoding: 'gzip' }) {
	return GET(event(headers));
}

describe('the plan route: ETag, 304 and immutable caching (read-path-1)', () => {
	it('answers gzip with an ETag and an immutable private cache policy', async () => {
		const response = await call();

		expect(response.status).toBe(200);
		expect(response.headers.get('content-encoding')).toBe('gzip');
		expect(response.headers.get('cache-control')).toBe('private, max-age=31536000, immutable');
		expect(response.headers.get('vary')?.toLowerCase()).toContain('accept-encoding');
		const etag = response.headers.get('etag');
		expect(etag).toMatch(/^W\/".+"$/);
		const body = gunzipSync(new Uint8Array(await response.arrayBuffer()));
		expect(JSON.parse(new TextDecoder().decode(body)).edition_id).toBe('ed-1');
	});

	it('answers 304 with no body when If-None-Match matches', async () => {
		const first = await call();
		const etag = first.headers.get('etag')!;

		const second = await call({ accept_encoding: 'gzip', if_none_match: etag });

		expect(second.status).toBe(304);
		expect(second.headers.get('etag')).toBe(etag);
		expect(second.headers.get('cache-control')).toBe('private, max-age=31536000, immutable');
		expect(second.headers.get('content-encoding')).toBeNull();
		expect(await second.text()).toBe('');
	});

	it('serves the body again for a stale validator', async () => {
		const response = await call({ accept_encoding: 'gzip', if_none_match: '"stale"' });

		expect(response.status).toBe(200);
		expect(response.headers.get('content-encoding')).toBe('gzip');
	});

	it('serves plain JSON when the reader refuses gzip, still with an ETag', async () => {
		const response = await call({ accept_encoding: 'identity' });

		expect(response.status).toBe(200);
		expect(response.headers.get('content-encoding')).toBeNull();
		expect(response.headers.get('etag')).toMatch(/^W\/".+"$/);
		expect((await response.json()).edition_id).toBe('ed-1');
	});

	it('names one weak ETag for the gzip and identity codings of the same plan', async () => {
		const gzip = await call();
		const identity = await call({ accept_encoding: 'identity' });

		// A strong tag must name the exact bytes sent; gzip and identity are different bytes,
		// so the shared validator is weak (RFC 9110 §8.8.3.3).
		expect(gzip.headers.get('etag')).toBe(identity.headers.get('etag'));
		const stored = identity.headers.get('etag')!;
		for (const encoding of ['gzip', 'identity']) {
			const conditional = await call({ accept_encoding: encoding, if_none_match: stored });
			expect(conditional.status).toBe(304);
			expect(conditional.headers.get('etag')).toBe(stored);
			expect(await conditional.text()).toBe('');
		}
	});
});

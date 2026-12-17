import { gunzipSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { handle } from './hooks.server';
import { EDITION_HTML_CACHE_CONTROL, etagFor } from './lib/server/httpCache';

const EDITION_ROUTE = '/papers/[slug]/editions/[number]';
const HTML = `<!doctype html><html><body>${'<p>paper</p>'.repeat(200)}</body></html>`;

function call(
	options: {
		routeId?: string | null;
		headers?: Record<string, string>;
		body?: string;
		contentType?: string;
		etag?: string;
	} = {}
) {
	const url = new URL('https://paper.test/papers/demo/editions/42');
	const request = new Request(url, { headers: options.headers ?? { 'accept-encoding': 'gzip' } });
	const response = new Response(options.body ?? HTML, {
		status: 200,
		headers: {
			'content-type': options.contentType ?? 'text/html; charset=utf-8',
			...(options.etag ? { etag: options.etag } : {})
		}
	});
	const event = { request, route: { id: options.routeId ?? EDITION_ROUTE }, url };
	return handle({
		event: event as unknown as Parameters<typeof handle>[0]['event'],
		resolve: async () => response
	});
}

describe('the read path hook: compression, ETag and cache policy (read-path-1)', () => {
	it('gzips SSR HTML when the reader accepts gzip, keeps an ETag over the sent bytes', async () => {
		const response = await call({ etag: '"render"' });

		expect(response.headers.get('content-encoding')).toBe('gzip');
		expect(response.headers.get('content-type')).toContain('text/html');
		const compressed = new Uint8Array(await response.arrayBuffer());
		expect(new TextDecoder().decode(gunzipSync(compressed))).toBe(HTML);
		expect(response.headers.get('etag')).toBe(etagFor(compressed));
		expect(response.headers.get('etag')).not.toBe('"render"');
		expect(response.headers.get('vary')?.toLowerCase()).toContain('accept-encoding');
	});

	it('gives the edition HTML a private, revalidating cache policy', async () => {
		const response = await call();

		expect(response.headers.get('cache-control')).toBe(EDITION_HTML_CACHE_CONTROL);
		expect(response.headers.get('cache-control')).toContain('private');
	});

	it('leaves other routes without the edition cache policy', async () => {
		const response = await call({ routeId: '/login' });

		expect(response.headers.get('cache-control')).toBeNull();
		expect(response.headers.get('content-encoding')).toBe('gzip');
	});

	it('answers 304 for a comma list or * in If-None-Match (weak comparison)', async () => {
		const first = await call();
		const etag = first.headers.get('etag')!;

		for (const header of [`"other", ${etag}`, '*']) {
			const conditional = await call({
				headers: { 'accept-encoding': 'gzip', 'if-none-match': header }
			});
			expect(conditional.status).toBe(304);
			expect(conditional.headers.get('etag')).toBe(etag);
			expect(conditional.headers.get('cache-control')).toBe(EDITION_HTML_CACHE_CONTROL);
			expect(conditional.headers.get('vary')?.toLowerCase()).toContain('accept-encoding');
			expect(await conditional.text()).toBe('');
		}

		const stale = await call({
			headers: { 'accept-encoding': 'gzip', 'if-none-match': '"stale"' }
		});
		expect(stale.status).toBe(200);
	});

	it('gives the gzip and identity HTML different strong ETags (different bytes)', async () => {
		const gzip = await call();
		const identity = await call({ headers: { 'accept-encoding': 'identity' } });

		expect(gzip.headers.get('etag')).not.toBe(identity.headers.get('etag'));
		expect(gzip.headers.get('etag')).not.toMatch(/^W\//);
		expect(identity.headers.get('etag')).not.toMatch(/^W\//);
	});

	it('serves identity HTML with an ETag when the reader refuses gzip', async () => {
		const response = await call({ headers: { 'accept-encoding': 'identity' } });

		expect(response.headers.get('content-encoding')).toBeNull();
		expect(await response.text()).toBe(HTML);
		expect(response.headers.get('etag')).toBe(etagFor(HTML));
		expect(response.headers.get('cache-control')).toBe(EDITION_HTML_CACHE_CONTROL);
	});

	it('does not touch JSON responses', async () => {
		const response = await call({
			routeId: '/api/editions/[id]/plan/[frame]',
			body: '{"pages":[]}',
			contentType: 'application/json'
		});

		expect(response.headers.get('content-encoding')).toBeNull();
		expect(response.headers.get('cache-control')).toBeNull();
		expect(await response.text()).toBe('{"pages":[]}');
	});
});

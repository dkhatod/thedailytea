/**
 * The read path's server hook: SSR HTML is compressed and given an ETag over the bytes
 * actually sent, and the edition page carries its private cache policy (read-path-1).
 *
 * Measured before this lane (read-path-scout-2026-12-17 §4.3): the built adapter-node
 * server answered 137 KB / 656 KB of HTML with no `content-encoding` and no
 * `Cache-Control`. Gzip is at the default level; brotli is deliberately not run per request.
 */
import type { Handle } from '@sveltejs/kit/hooks';
import { gzip } from 'node:zlib';
import { promisify } from 'node:util';
import {
	acceptsGzip,
	appendVary,
	EDITION_HTML_CACHE_CONTROL,
	etagFor
} from '#lib/server/httpCache.js';

const gzipAsync = promisify(gzip);
const MIN_GZIP_BYTES = 1024;
const EDITION_ROUTE = '/papers/[slug]/editions/[number]';

export const handle: Handle = async ({ event, resolve }) => {
	const response = await resolve(event);
	const headers = new Headers(response.headers);
	if (event.route.id === EDITION_ROUTE && response.ok) {
		headers.set('cache-control', EDITION_HTML_CACHE_CONTROL);
	}
	const contentType = (headers.get('content-type') ?? '').toLowerCase();
	if (response.status !== 200 || !contentType.includes('text/html') || !response.body) {
		return new Response(response.body, {
			status: response.status,
			statusText: response.statusText,
			headers
		});
	}
	const raw = new Uint8Array(await response.arrayBuffer());
	headers.set('vary', appendVary(headers.get('vary'), 'Accept-Encoding'));
	if (
		raw.byteLength >= MIN_GZIP_BYTES &&
		event.request.method !== 'HEAD' &&
		acceptsGzip(event.request.headers.get('accept-encoding'))
	) {
		const compressed = await gzipAsync(raw);
		headers.set('content-encoding', 'gzip');
		headers.delete('content-length');
		headers.set('etag', etagFor(compressed));
		return new Response(compressed, { status: 200, headers });
	}
	headers.set('etag', etagFor(raw));
	return new Response(raw, { status: 200, headers });
};

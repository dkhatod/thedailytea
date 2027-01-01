/**
 * The read path's server hook: SSR HTML is compressed, given a strong ETag over the bytes
 * actually sent (so the gzip and identity tags differ), and the edition page carries its
 * private cache policy (read-path-1). The hook also answers `If-None-Match` itself — a
 * single tag, comma list or `*` — because SvelteKit's built-in 304 matches only one tag.
 * It also writes the web-tier span for the open-edition eval row: route template, ms and
 * outcome into TDT_TELEMETRY_DIR/web_spans.jsonl (no content and no URL parameters).
 *
 * Measured before this lane (read-path-scout-2026-12-17 §4.3): the built adapter-node
 * server answered 137 KB / 656 KB of HTML with no `content-encoding` and no
 * `Cache-Control`. Gzip is at the default level; brotli is deliberately not run per request.
 */
import type { Handle } from '@sveltejs/kit/hooks';
import { performance } from 'node:perf_hooks';
import { gzip } from 'node:zlib';
import { promisify } from 'node:util';
import {
	acceptsGzip,
	appendVary,
	EDITION_HTML_CACHE_CONTROL,
	etagFor,
	ifNoneMatchMatches
} from '#lib/server/httpCache.js';
import { recordWebSpan, routeTemplate } from '#lib/server/webTelemetry.js';

const gzipAsync = promisify(gzip);
const MIN_GZIP_BYTES = 1024;
const EDITION_ROUTE = '/papers/[slug]/editions/[number]';

export const handle: Handle = async ({ event, resolve }) => {
	const started = performance.now();
	let status = 0;
	try {
		const response = await resolve(event);
		status = response.status;
		const headers = new Headers(response.headers);
		const noStore = (headers.get('cache-control') ?? '').toLowerCase().includes('no-store');
		if (noStore) headers.delete('etag');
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
		const compress =
			raw.byteLength >= MIN_GZIP_BYTES &&
			event.request.method !== 'HEAD' &&
			acceptsGzip(event.request.headers.get('accept-encoding'));
		const body = compress ? await gzipAsync(raw) : raw;
		if (compress) {
			headers.set('content-encoding', 'gzip');
		}
		if (noStore) {
			headers.delete('etag');
			headers.delete('content-length');
			return new Response(body, {
				status: 200,
				statusText: response.statusText,
				headers
			});
		}
		// Strong: one tag per exact byte stream, so gzip and identity never share a tag.
		const etag = etagFor(body);
		headers.set('etag', etag);
		if (ifNoneMatchMatches(event.request.headers.get('if-none-match'), etag)) {
			// SvelteKit's own 304 matches only a single tag; this makes the HTML path list- and
			// `*`-aware with the same weak comparison the plan route uses (RFC 9110 §13.1.2).
			headers.delete('content-length');
			status = 304;
			return new Response(null, { status: 304, headers });
		}
		headers.delete('content-length');
		return new Response(body, { status: 200, headers });
	} finally {
		await recordWebSpan({
			route: routeTemplate(event.route.id),
			method: event.request.method,
			duration_ms: Math.max(0, performance.now() - started),
			outcome: status > 0 && status < 400 ? 'ok' : 'error',
			status
		});
	}
};

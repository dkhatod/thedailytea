import { error } from '@sveltejs/kit';
import { gzipSync } from 'node:zlib';
import { apiFetch } from '#lib/server/api.js';
import {
	acceptsGzip,
	ifNoneMatchMatches,
	PLAN_CACHE_CONTROL,
	weakEtagFor
} from '#lib/server/httpCache.js';
import type { RequestHandler } from './$types';

/** A frame id is a short lowercase token (`a4`, `phone`): never a path or a query. */
const FRAME = /^[a-z0-9-]{1,16}$/;

/**
 * The curated page plan, compressed, on its own url (ADR-0089 §7).
 *
 * The plan is 1.36 MB of page primitives. Inlined into the edition's payload it cost the browser
 * two megabytes before it drew a sheet; here it travels as ~121 kB of gzip, after the reader has
 * mounted, on the same origin. The browser still never calls FastAPI: this route asks the internal
 * API as the signed-in reader, which is what makes another reader's edition a 404.
 *
 * A composed frame is immutable, so the route names a weak ETag over the plan JSON — the same
 * tag for its gzip and identity codings, because a strong validator must name the exact bytes
 * sent (RFC 9110 §8.8.3.3) — answers a matching `If-None-Match` (tag, list or `*`) with a
 * bodiless 304, and tells the browser it may keep the bytes for a year
 * (`private, max-age=31536000, immutable`). Gzip runs at the default level (read-path-1):
 * level 9 was 14 ms per request on the big plan and saved almost nothing over level 6.
 */
export const GET: RequestHandler = async (event) => {
	const frame = event.params.frame;
	if (!FRAME.test(frame)) error(400, 'unknown frame');
	const result = await apiFetch<{ page_plan?: unknown }>(
		event,
		`/v1/editions/${encodeURIComponent(event.params.id)}/plan?frame=${frame}`
	);
	if (!result.ok) error(result.status, 'the page plan could not be read');
	if (!result.data?.page_plan) error(502, 'the page plan is not in the answer');
	const json = JSON.stringify(result.data.page_plan);
	const bytes = Buffer.from(json);
	const etag = weakEtagFor(bytes);
	const headers = {
		'content-type': 'application/json; charset=utf-8',
		// The plan belongs to one reader's edition and is immutable once composed.
		'cache-control': PLAN_CACHE_CONTROL,
		etag,
		vary: 'accept-encoding'
	};
	if (ifNoneMatchMatches(event.request.headers.get('if-none-match'), etag)) {
		return new Response(null, { status: 304, headers });
	}
	if (!acceptsGzip(event.request.headers.get('accept-encoding'))) {
		return new Response(json, { headers });
	}
	return new Response(gzipSync(bytes, { level: 6 }), {
		headers: { ...headers, 'content-encoding': 'gzip' }
	});
};

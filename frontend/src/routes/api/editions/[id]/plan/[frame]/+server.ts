import { createHash } from 'node:crypto';
import { acceptsGzip, PLAN_CACHE_CONTROL } from '#lib/server/httpCache.js';
import type { RequestHandler } from './$types';

/** A frame id is a short lowercase token (`a4`, `phone`): never a path or a query. */
const FRAME = /^[a-z0-9-]{1,16}$/;
/** One page number: a positive integer without leading zeros. */
const PAGE = /^[1-9][0-9]*$/;

/**
 * The reader's page plan, projected and precompressed at publish (ADR-0197).
 *
 * The reader draws one slice at a time (`?page=1`, then `?page=2`, …) from this url.
 * The internal API serves the gzip-9 bytes stored with the edition (`/plan/wire`),
 * with their own strong ETag over those exact bytes; this route streams them with
 * `Content-Encoding: gzip` and never compresses per request. A browser that does not
 * accept gzip gets the canonical JSON bytes instead, with their own strong ETag.
 *
 * The validator rule is one: a strong ETag naming the exact bytes of that coding
 * (RFC 9110 §8.8.3.3), so the gzip and identity tags differ and a tag answers 304
 * only for the coding it names. `If-None-Match` (tag, list or `*`, compared weakly)
 * is passed through and the API's bodiless 304 returned with its ETag, cache and
 * `Vary`.
 *
 * `Accept-Encoding: identity` on the internal hop keeps the API's gzip middleware
 * from touching the stored artifact: the API names the representation in
 * `X-Plan-Encoding` and this route is the one that states `Content-Encoding` to the
 * browser (Node's fetch decodes a `Content-Encoding: gzip` body but keeps the header).
 * The plan belongs to one reader's edition: another reader's edition answers 404 via
 * the API's own scope.
 */
function planError(status: number, message: string): Response {
	return Response.json({ status, message }, { status, headers: { 'cache-control': 'private, no-store' } });
}

function isStrongEtag(value: string | null): value is string {
	return value !== null && /^"[^"]+"$/.test(value);
}

async function verifiedBody(
	response: Response,
	encoding: 'gzip' | 'identity'
): Promise<Uint8Array<ArrayBuffer> | null> {
	const etag = response.headers.get('etag');
	if (!isStrongEtag(etag)) return null;
	if (response.headers.get('x-plan-encoding') !== encoding) return null;
	const media = encoding === 'gzip' ? 'application/gzip' : 'application/json';
	if (!(response.headers.get('content-type') ?? '').toLowerCase().startsWith(media)) return null;
	let body: Uint8Array<ArrayBuffer>;
	try {
		body = new Uint8Array(await response.arrayBuffer());
	} catch {
		return null;
	}
	if (body.byteLength === 0) return null;
	if (encoding === 'gzip') {
		if (body[0] !== 0x1f || body[1] !== 0x8b) return null;
	} else {
		if (body[0] !== 0x7b || body[body.byteLength - 1] !== 0x7d) return null;
	}
	const expected = `"${createHash('sha256').update(body).digest('hex')}"`;
	return etag === expected ? body : null;
}

export const GET: RequestHandler = async (event) => {
	const frame = event.params.frame;
	if (!FRAME.test(frame)) return planError(400, 'unknown frame');
	const rawPage = event.url.searchParams.get('page');
	if (rawPage !== null && !PAGE.test(rawPage)) return planError(400, 'unknown page');
	const gzip = acceptsGzip(event.request.headers.get('accept-encoding'));
	const encoding = gzip ? 'gzip' : 'identity';
	const query = new URLSearchParams({ frame });
	if (rawPage !== null) query.set('page', rawPage);
	query.set('encoding', encoding);
	const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
	const session = event.cookies.get('tdt_session');
	const origin = event.request.headers.get('origin');
	const headers: Record<string, string> = {
		'x-forwarded-host': event.url.host,
		'accept-encoding': 'identity',
		...(session ? { cookie: `tdt_session=${session}` } : {}),
		...(origin ? { origin } : {})
	};
	const ifNoneMatch = event.request.headers.get('if-none-match');
	if (ifNoneMatch) headers['if-none-match'] = ifNoneMatch;
	let response: Response;
	try {
		response = await event.fetch(
			`${base}/v1/editions/${encodeURIComponent(event.params.id)}/plan/wire?${query}`,
			{ method: 'GET', headers }
		);
	} catch {
		return planError(502, 'the page plan could not be read');
	}
	if (response.status === 404) return planError(404, 'the page plan could not be read');
	if (response.status === 304) {
		if (!isStrongEtag(response.headers.get('etag'))) {
			return planError(502, 'the page plan could not be read');
		}
		return new Response(null, { status: 304, headers: planHeaders(response, false) });
	}
	if (!response.ok) return planError(502, 'the page plan could not be read');
	const body = await verifiedBody(response, encoding);
	if (body === null) return planError(502, 'the page plan could not be read');
	return new Response(body, {
		status: 200,
		headers: planHeaders(response, gzip, body.byteLength)
	});
};

function planHeaders(
	response: Response,
	gzip: boolean,
	contentLength?: number
): Record<string, string> {
	const headers: Record<string, string> = {
		'content-type': 'application/json; charset=utf-8',
		'cache-control': PLAN_CACHE_CONTROL,
		vary: 'accept-encoding'
	};
	const etag = response.headers.get('etag');
	if (etag) headers.etag = etag;
	if (gzip && response.headers.get('x-plan-encoding') === 'gzip') {
		headers['content-encoding'] = 'gzip';
	}
	if (contentLength !== undefined) headers['content-length'] = String(contentLength);
	return headers;
}

import { error } from '@sveltejs/kit';
import type { RequestHandler } from './$types';

/** A frame id is a short lowercase token (`a4`, `phone`): never a path or a query. */
const FRAME = /^[a-z0-9-]{1,16}$/;
/** One page number: a positive integer without leading zeros. */
const PAGE = /^[1-9][0-9]*$/;
/** One year, private: a plan is frozen with its edition and never changes at this url. */
const CACHE = 'private, max-age=31536000, immutable';
const GZIP = /(?:^|,)\s*gzip\b/i;

/**
 * The reader's page plan, projected and precompressed at publish (ADR-0196).
 *
 * The reader draws one slice at a time (`?page=1`, then `?page=2`, …) from this url.
 * The internal API serves the gzip-9 bytes stored with the edition (`/plan/wire`),
 * with their own strong ETag; this route streams them with `Content-Encoding: gzip`
 * and never compresses per request. A browser that does not accept gzip gets the
 * canonical JSON bytes instead. Node's fetch decodes a `Content-Encoding: gzip` body
 * but keeps the header, so the API names the representation in `X-Plan-Encoding`
 * and this route is the one that states `Content-Encoding` to the browser.
 *
 * The plan belongs to one reader's edition: another reader's edition answers 404 via
 * the API's own scope. `If-None-Match` is passed through and the API's 304 returned
 * without a body.
 */
export const GET: RequestHandler = async (event) => {
	const frame = event.params.frame;
	if (!FRAME.test(frame)) error(400, 'unknown frame');
	const rawPage = event.url.searchParams.get('page');
	if (rawPage !== null && !PAGE.test(rawPage)) error(400, 'unknown page');
	const gzip = GZIP.test(event.request.headers.get('accept-encoding') ?? '');
	const encoding = gzip ? 'gzip' : 'identity';
	const query = new URLSearchParams({ frame });
	if (rawPage !== null) query.set('page', rawPage);
	query.set('encoding', encoding);
	const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
	const session = event.cookies.get('tdt_session');
	const origin = event.request.headers.get('origin');
	const headers: Record<string, string> = {
		'x-forwarded-host': event.url.host,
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
		error(502, 'the page plan could not be read');
	}
	if (response.status === 404) error(404, 'the page plan could not be read');
	if (response.status === 304) {
		return new Response(null, { status: 304, headers: planHeaders(response, gzip, true) });
	}
	if (!response.ok) error(502, 'the page plan could not be read');
	return new Response(response.body, { headers: planHeaders(response, gzip, false) });
};

/** The browser-facing headers: the plan's JSON type, its ETag and the immutable cache. */
function planHeaders(response: Response, gzip: boolean, notModified: boolean): Record<string, string> {
	const headers: Record<string, string> = {
		'content-type': 'application/json; charset=utf-8',
		'cache-control': CACHE,
		vary: 'accept-encoding'
	};
	const etag = response.headers.get('etag');
	if (etag) headers.etag = etag;
	if (gzip && (notModified || response.headers.get('x-plan-encoding') === 'gzip')) {
		headers['content-encoding'] = 'gzip';
	}
	return headers;
}

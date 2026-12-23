import { error } from '@sveltejs/kit';
import { acceptsBrotli, acceptsGzip, PLAN_CACHE_CONTROL } from '#lib/server/httpCache.js';
import type { RequestHandler } from './$types';

const FRAME = /^[a-z0-9-]{1,16}$/;
const PAGE = /^[1-9][0-9]*$/;

export const GET: RequestHandler = async (event) => {
	const frame = event.params.frame;
	if (!FRAME.test(frame)) error(400, 'unknown frame');
	const rawPage = event.url.searchParams.get('page');
	if (rawPage !== null && !PAGE.test(rawPage)) error(400, 'unknown page');
	const accepted = event.request.headers.get('accept-encoding');
	const encoding = acceptsBrotli(accepted) ? 'br' : acceptsGzip(accepted) ? 'gzip' : 'identity';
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
		error(502, 'the page plan could not be read');
	}
	if (response.status === 404) error(404, 'the page plan could not be read');
	if (response.status === 304) {
		return new Response(null, { status: 304, headers: planHeaders(response, 'identity') });
	}
	if (!response.ok) error(502, 'the page plan could not be read');
	return new Response(response.body, { headers: planHeaders(response, encoding) });
};

function planHeaders(response: Response, encoding: string): Record<string, string> {
	const headers: Record<string, string> = {
		'content-type': 'application/json; charset=utf-8',
		'cache-control': PLAN_CACHE_CONTROL,
		vary: 'accept-encoding'
	};
	const etag = response.headers.get('etag');
	if (etag) headers.etag = etag;
	if (encoding !== 'identity' && response.headers.get('x-plan-encoding') === encoding) {
		headers['content-encoding'] = encoding;
	}
	return headers;
}

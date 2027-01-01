/** A resized picture, streamed to the browser with the session passed through (ADR-0090 §4). */
import { error } from '@sveltejs/kit';

interface Reader {
	fetch: typeof fetch;
	cookies: { get(name: string): string | undefined };
	request?: { headers: Headers };
}

const SESSION_COOKIE = 'tdt_session';

function forwardedHeaders(response: Response, fallbackContentType?: string): Headers {
	const headers = new Headers();
	const contentType = response.headers.get('content-type') ?? fallbackContentType;
	if (contentType) headers.set('content-type', contentType);
	headers.set('cache-control', response.headers.get('cache-control') ?? 'private, no-cache');
	const etag = response.headers.get('etag');
	if (etag) headers.set('etag', etag);
	return headers;
}

export async function pictureProxy(reader: Reader, path: string): Promise<Response> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) error(401, 'authentication required');
	const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
	const headers: Record<string, string> = { cookie: `${SESSION_COOKIE}=${token}` };
	const ifNoneMatch = reader.request?.headers.get('if-none-match');
	if (ifNoneMatch) headers['if-none-match'] = ifNoneMatch;
	let response: Response;
	try {
		response = await reader.fetch(`${base}${path}`, { headers });
	} catch {
		error(502, 'the picture could not be loaded');
	}
	if (response.status === 404) error(404, 'picture');
	if (response.status === 304) {
		return new Response(null, { status: 304, headers: forwardedHeaders(response) });
	}
	if (!response.ok) error(502, 'the picture could not be loaded');
	return new Response(response.body, {
		status: 200,
		headers: forwardedHeaders(response, 'image/webp')
	});
}

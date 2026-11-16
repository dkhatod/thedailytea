/** A resized picture, streamed to the browser with the session passed through (ADR-0090 §4). */
import { error } from '@sveltejs/kit';

interface Reader {
	fetch: typeof fetch;
	cookies: { get(name: string): string | undefined };
}

const SESSION_COOKIE = 'tdt_session';

/**
 * The internal route's answer, passed on as bytes.
 *
 * A picture at a fixed width never changes, so it is cached for a year and marked immutable: the
 * url names the bytes. `private` because it is a reader's own picture, and a 404 stays a 404 —
 * the reader's picture primitive falls back to its label rather than drawing a broken frame.
 */
export async function pictureProxy(reader: Reader, path: string): Promise<Response> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) error(401, 'authentication required');
	const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
	let response: Response;
	try {
		response = await reader.fetch(`${base}${path}`, {
			headers: { cookie: `${SESSION_COOKIE}=${token}` }
		});
	} catch {
		error(502, 'the picture could not be loaded');
	}
	if (response.status === 404) error(404, 'picture');
	if (!response.ok) error(502, 'the picture could not be loaded');
	return new Response(response.body, {
		status: 200,
		headers: {
			'content-type': response.headers.get('content-type') ?? 'image/webp',
			'cache-control': 'private, max-age=31536000, immutable'
		}
	});
}

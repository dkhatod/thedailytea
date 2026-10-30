/**
 * What one note keeps (ADR-0025).
 *
 * `GET` answers the joined material: each kept mark with its quote and article,
 * each kept article with its current title. Keeping and releasing arrive as
 * `PUT`/`DELETE` with `?mark=<highlight id>` or `?source=<item id>`, because a
 * keep is idempotent and a query names the row without inventing a second path
 * shape for two kinds of kept thing.
 */
import { error, json } from '@sveltejs/kit';
import { notebookMutationHeaders } from '../../../../../lib/server/notebookMutationHeaders';
import type { RequestHandler } from './$types';

const SESSION_COOKIE = 'tdt_session';

function apiBase(): string {
	return process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
}

function headers(cookies: { get(name: string): string | undefined }): Record<string, string> | null {
	const token = cookies.get(SESSION_COOKIE);
	if (!token) return null;
	return { cookie: `${SESSION_COOKIE}=${token}`, 'content-type': 'application/json' };
}

/** The upstream path for this keep, or null when the query names neither kind. */
function target(noteId: string, url: URL): string | null {
	const mark = url.searchParams.get('mark');
	if (mark) return `/v1/notes/${noteId}/marks/${encodeURIComponent(mark)}`;
	const source = url.searchParams.get('source');
	if (source) return `/v1/notes/${noteId}/sources/${encodeURIComponent(source)}`;
	// Set-aside is a third judgment on the same passage, so it rides the same
	// query shape rather than inventing a second path.
	const aside = url.searchParams.get('aside');
	if (aside) return `/v1/notes/${noteId}/aside/${encodeURIComponent(aside)}`;
	return null;
}

export const GET: RequestHandler = async ({ params, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const response = await fetch(`${apiBase()}/v1/notes/${params.noteId}/kept`, { headers: auth });
	return json(await response.json(), { status: response.status });
};

export const PUT: RequestHandler = async ({ params, url, request, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const path = target(params.noteId, url);
	if (!path) error(400, 'mark, source or aside required');
	const response = await fetch(`${apiBase()}${path}`, { method: 'PUT', headers: { ...auth, ...notebookMutationHeaders({ url, request }) } });
	if (response.status === 204) return new Response(null, { status: 204 });
	return json(await response.json(), { status: response.status });
};

export const DELETE: RequestHandler = async ({ params, url, request, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const path = target(params.noteId, url);
	if (!path) error(400, 'mark, source or aside required');
	const response = await fetch(`${apiBase()}${path}`, { method: 'DELETE', headers: { ...auth, ...notebookMutationHeaders({ url, request }) } });
	if (response.status === 204) return new Response(null, { status: 204 });
	return json(await response.json(), { status: response.status });
};

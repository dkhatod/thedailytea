/**
 * One note (ADR-0025): read, rename, delete.
 *
 * The note id is in the path, so no route here can name a note the reader does
 * not own without the backend answering 404.
 */
import { error, json } from '@sveltejs/kit';
import { notebookMutationHeaders } from '../../../../lib/server/notebookMutationHeaders';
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

export const GET: RequestHandler = async ({ params, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const response = await fetch(`${apiBase()}/v1/notes/${params.noteId}`, { headers: auth });
	return json(await response.json(), { status: response.status });
};

export const PATCH: RequestHandler = async ({ params, request, url, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const response = await fetch(`${apiBase()}/v1/notes/${params.noteId}`, {
		method: 'PATCH',
		headers: { ...auth, ...notebookMutationHeaders({ url, request }) },
		body: JSON.stringify(await request.json())
	});
	return json(await response.json(), { status: response.status });
};

export const DELETE: RequestHandler = async ({ params, request, url, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const expectedOwner = request.headers.get('x-note-owner');
	if (expectedOwner !== null) {
		// Check with the same captured session cookie used for the delete. A stale
		// tab must not acknowledge another account's 404 as a completed deletion.
		const account = await fetch(`${apiBase()}/v1/notebook/prefs`, { headers: auth });
		if (!account.ok) return json({ code: 'account_unavailable' }, { status: 503 });
		const data: unknown = await account.json();
		if (!data || typeof data !== 'object' || !('user_id' in data) || data.user_id !== expectedOwner) {
			return json({ code: 'account_changed' }, { status: 409 });
		}
	}
	const response = await fetch(`${apiBase()}/v1/notes/${params.noteId}`, {
		method: 'DELETE',
		headers: { ...auth, ...notebookMutationHeaders({ url, request }) }
	});
	if (response.status === 204) return new Response(null, { status: 204 });
	return json(await response.json(), { status: response.status });
};

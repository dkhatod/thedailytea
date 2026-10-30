/**
 * The browser's only door to the notebook (ADR-0025).
 *
 * FastAPI is internal, so this proxies with the session cookie. A note belongs to
 * the reader who wrote it; the backend answers 404 for anyone else's id, and this
 * route passes that answer through rather than inventing one.
 */
import { error, json } from '@sveltejs/kit';
import { notebookMutationHeaders } from '../../../lib/server/notebookMutationHeaders';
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

export const GET: RequestHandler = async ({ fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const response = await fetch(`${apiBase()}/v1/notes`, { headers: auth });
	if (!response.ok) return json({ items: [] }, { status: response.status });
	return json(await response.json());
};

export const POST: RequestHandler = async ({ request, url, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const response = await fetch(`${apiBase()}/v1/notes`, {
		method: 'POST',
		headers: { ...auth, ...notebookMutationHeaders({ url, request }) },
		body: JSON.stringify(await request.json())
	});
	return json(await response.json(), { status: response.status });
};

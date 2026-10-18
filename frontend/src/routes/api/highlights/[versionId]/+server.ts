/**
 * The browser's only door to a mark in the margin (ADR-0014).
 *
 * FastAPI is internal, so this proxies with the session cookie. The version id
 * is in the path; a mark id, when editing or deleting, is the `id` query.
 */
import { error, json } from '@sveltejs/kit';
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
	const response = await fetch(`${apiBase()}/v1/items/${params.versionId}/highlights`, {
		headers: auth
	});
	if (!response.ok) return json({ items: [] });
	return json(await response.json());
};

export const POST: RequestHandler = async ({ params, request, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const body = await request.json();
	const response = await fetch(`${apiBase()}/v1/highlights`, {
		method: 'POST',
		headers: auth,
		body: JSON.stringify({ ...body, item_version_id: params.versionId })
	});
	return json(await response.json(), { status: response.status });
};

export const PATCH: RequestHandler = async ({ params, request, url, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const id = url.searchParams.get('id');
	if (!id) error(400, 'id required');
	const response = await fetch(`${apiBase()}/v1/highlights/${id}`, {
		method: 'PATCH',
		headers: auth,
		body: JSON.stringify(await request.json())
	});
	return json(await response.json(), { status: response.status });
};

export const DELETE: RequestHandler = async ({ params, url, fetch, cookies }) => {
	const auth = headers(cookies);
	if (!auth) error(401, 'authentication required');
	const id = url.searchParams.get('id');
	if (!id) error(400, 'id required');
	const response = await fetch(`${apiBase()}/v1/highlights/${id}`, { method: 'DELETE', headers: auth });
	return json({ deleted: response.ok });
};

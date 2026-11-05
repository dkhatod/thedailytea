/** Version-anchored annotation CRUD. Failed reads/deletions are not successful emptiness. */
import { error } from '@sveltejs/kit';
import { contentProxy } from '../../../../lib/server/contentProxy';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = (event) => contentProxy(event, `/v1/items/${encodeURIComponent(event.params.versionId)}/highlights`);

async function bodyOf(request: Request): Promise<Record<string, unknown>> {
	let body: unknown;
	try { body = await request.json(); } catch { error(400, 'invalid JSON'); }
	if (!body || typeof body !== 'object' || Array.isArray(body)) error(400, 'object required');
	return body as Record<string, unknown>;
}

export const POST: RequestHandler = async (event) => contentProxy(event, '/v1/highlights', {
	method: 'POST', body: { ...await bodyOf(event.request), item_version_id: event.params.versionId }
});

export const PATCH: RequestHandler = async (event) => {
	const id = event.url.searchParams.get('id');
	if (!id) error(400, 'id required');
	return contentProxy(event, `/v1/highlights/${encodeURIComponent(id)}`, { method: 'PATCH', body: await bodyOf(event.request) });
};

export const DELETE: RequestHandler = (event) => {
	const id = event.url.searchParams.get('id');
	if (!id) error(400, 'id required');
	return contentProxy(event, `/v1/highlights/${encodeURIComponent(id)}`, { method: 'DELETE' });
};

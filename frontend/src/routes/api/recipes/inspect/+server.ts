import { error } from '@sveltejs/kit';
import { contentProxy } from '../../../../lib/server/contentProxy';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) error(401, 'authentication required');
	let body: unknown;
	try { body = await event.request.json(); } catch { error(400, 'invalid JSON'); }
	if (!body || typeof body !== 'object' || Array.isArray(body)) error(400, 'object required');
	return contentProxy(event, '/v1/recipes/inspect', { method: 'POST', body: body as Record<string, unknown> });
};

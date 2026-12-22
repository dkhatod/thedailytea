/** Authenticated browser door to account appearance. FastAPI stays internal. */
import { json } from '@sveltejs/kit';
import { apiFetch } from '../../../../lib/server/api';
import type { RequestHandler } from './$types';

const headers = { 'cache-control': 'private, no-store' };
const path = '/v1/notebook/prefs';

function reply(result: Awaited<ReturnType<typeof apiFetch<unknown>>>, status = result.ok ? 200 : result.status) {
	return json(result.ok ? result.data : { code: result.code ?? 'unavailable' }, {
		status,
		headers: { ...headers, ...(result.ok && result.etag ? { etag: result.etag } : {}) }
	});
}

export const GET: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'session_expired' }, { status: 401, headers });
	return reply(await apiFetch<unknown>(event, path));
};

export const PUT: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'session_expired' }, { status: 401, headers });
	const ifNoneMatch = event.request.headers.get('if-none-match');
	if (ifNoneMatch !== null && ifNoneMatch !== '*') return json({ code: 'validation_error' }, { status: 400, headers });
	let body: unknown;
	try { body = await event.request.json(); } catch { return json({ code: 'invalid_json' }, { status: 400, headers }); }
	if (!body || typeof body !== 'object' || Array.isArray(body)) return json({ code: 'validation_error' }, { status: 400, headers });
	const ifMatch = event.request.headers.get('if-match');
	const result = await apiFetch<unknown>(event, path, {
		method: 'PUT',
		body: body as Record<string, unknown>,
		...(ifNoneMatch === '*' ? { ifNoneMatch: '*' } : {}),
		...(ifMatch !== null ? { ifMatch } : {})
	});
	return reply(result);
};

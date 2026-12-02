import { json } from '@sveltejs/kit';
import { apiFetch } from '../../../../lib/server/api';
import type { RequestHandler } from './$types';

const headers = { 'cache-control': 'private, no-store' };

export const GET: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'session_expired' }, { status: 401, headers });
	const result = await apiFetch<unknown>(event, '/v1/me/appearance');
	return json(result.ok ? result.data : { code: result.code ?? 'unavailable' }, { status: result.status, headers });
};

export const PUT: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'session_expired' }, { status: 401, headers });
	let body: unknown;
	try { body = await event.request.json(); } catch { return json({ code: 'invalid_json' }, { status: 400, headers }); }
	if (!body || typeof body !== 'object' || Array.isArray(body)) return json({ code: 'validation_error' }, { status: 400, headers });
	const precondition = event.request.headers.get('if-none-match');
	if (precondition !== null && precondition !== '*') return json({ code: 'validation_error' }, { status: 400, headers });
	const appearanceToken = event.request.headers.get('x-appearance-token');
	const result = await apiFetch<unknown>(event, '/v1/me/appearance', { method: 'PUT', body: body as Record<string, unknown>, ...(precondition === '*' ? { ifNoneMatch: '*' } : {}), ...(appearanceToken !== null ? { appearanceToken } : {}) });
	return json(result.ok ? result.data : { code: result.code ?? 'unavailable' }, { status: result.status, headers });
};

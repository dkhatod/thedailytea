/** Authenticated browser door to account appearance. FastAPI stays internal. */
import { json } from '@sveltejs/kit';
import { apiFetch } from '../../../../lib/server/api';
import type { RequestHandler } from './$types';

const headers = { 'cache-control': 'private, no-store' };

export const GET: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'session_expired' }, { status: 401, headers });
	const result = await apiFetch<unknown>(event, '/v1/notebook/prefs');
	return json(result.ok ? result.data : { code: result.code ?? 'unavailable' }, { status: result.status, headers });
};

export const PUT: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'session_expired' }, { status: 401, headers });
	const conditional = event.url.searchParams.get('only_if_unset');
	if (conditional !== null && conditional !== 'true' && conditional !== 'false') return json({ code: 'validation_error' }, { status: 400, headers });
	let body: unknown;
	try { body = await event.request.json(); } catch { return json({ code: 'invalid_json' }, { status: 400, headers }); }
	if (!body || typeof body !== 'object' || Array.isArray(body)) return json({ code: 'validation_error' }, { status: 400, headers });
	// Validation of closed sets and bounds belongs to the API. Forward the public
	// Origin/host unchanged so its CSRF check sees the actual browser request.
	const result = await apiFetch<unknown>(event, `/v1/notebook/prefs${conditional === 'true' ? '?only_if_unset=true' : ''}`, { method: 'PUT', body: body as Record<string, unknown> });
	return json(result.ok ? result.data : { code: result.code ?? 'unavailable' }, { status: result.status, headers });
};

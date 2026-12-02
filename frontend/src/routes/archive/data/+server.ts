import { json } from '@sveltejs/kit';
import { apiFetch } from '../../../lib/server/api';
import type { RequestHandler } from './$types';

const headers = { 'cache-control': 'private, no-store' };

export const GET: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'session_expired' }, { status: 401, headers });
	const query = new URLSearchParams(event.url.searchParams);
	const resource = query.get('resource');
	query.delete('resource');
	if (resource !== 'editions' && resource !== 'months' && resource !== 'papers') {
		return json({ code: 'invalid_request' }, { status: 400, headers });
	}
	const suffix = query.size ? `?${query}` : '';
	const result = await apiFetch<unknown>(event, `/v1/archive/${resource}${suffix}`);
	return json(result.ok ? result.data : { code: result.code ?? 'unavailable' }, { status: result.status, headers });
};

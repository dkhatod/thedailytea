/** Same-origin bridge to the paper's bounded settings queries. */
import { json } from '@sveltejs/kit';
import { apiFetch } from '../../../../../../lib/server/api';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'unauthenticated' }, { status: 401 });
	if (!['sources', 'tags'].includes(event.params.kind)) return json({ code: 'not_found' }, { status: 404 });
	const query = new URLSearchParams();
	for (const key of ['q', 'cursor']) {
		const value = event.url.searchParams.get(key);
		if (value) query.set(key, value);
	}
	const path = `/v1/profiles/${encodeURIComponent(event.params.slug)}/settings/${event.params.kind}`;
	const result = await apiFetch<unknown>(event, `${path}?${query}`);
	return result.ok ? json(result.data) : json({ code: result.code ?? 'unavailable' }, { status: result.status });
};

export const POST: RequestHandler = async (event) => {
	if (!event.cookies.get('tdt_session')) return json({ code: 'unauthenticated' }, { status: 401 });
	const path = event.params.kind === 'lookup' ? 'sources/lookup' : event.params.kind === 'coverage' ? 'coverage' : null;
	if (!path) return json({ code: 'not_found' }, { status: 404 });
	let body: unknown;
	try { body = await event.request.json(); } catch { return json({ code: 'invalid_body' }, { status: 422 }); }
	if (!body || typeof body !== 'object' || Array.isArray(body)) return json({ code: 'invalid_body' }, { status: 422 });
	const result = await apiFetch<unknown>(event, `/v1/profiles/${encodeURIComponent(event.params.slug)}/settings/${path}`, {
		method: 'POST', body: body as Record<string, unknown>
	});
	return result.ok ? json(result.data) : json({ code: result.code ?? 'unavailable' }, { status: result.status });
};

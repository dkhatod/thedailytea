/** Private notebook content; preserve failures and reuse the internal auth/CSRF boundary. */
import { error } from '@sveltejs/kit';
import { apiFetch } from './api';

type Event = Parameters<typeof apiFetch>[0];
type Init = Parameters<typeof apiFetch>[2];

export async function contentProxy(event: Event, path: string, init?: Init): Promise<Response> {
	if (!event.cookies.get('tdt_session')) error(401, 'authentication required');
	const result = await apiFetch<unknown>(event, path, init);
	const headers = { 'cache-control': 'private, no-store' };
	if (result.ok && result.status === 204) return new Response(null, { status: 204, headers });
	return Response.json(result.ok ? result.data : { code: result.code ?? 'unavailable' }, { status: result.status, headers });
}

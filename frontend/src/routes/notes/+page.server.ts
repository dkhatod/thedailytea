/**
 * The notebook (ADR-0025): the signed-in reader's notes, loaded on the server.
 *
 * Loaded here rather than in the browser for two reasons. A page that starts empty
 * and fills in later looks broken when the API is down, and — the actual bug this
 * fixes — an unauthenticated visitor reached `/notes`, got a 401 from the proxy, and
 * was told "not connected" instead of being sent to sign in.
 *
 * The browser still owns every write: the queue is optimistic, so this load only
 * has to be right once, at first paint.
 */
import { redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import type { PageServerLoad } from './$types';

interface NoteDto {
	id: string;
	title: string;
	body: string;
	properties: Record<string, unknown>[];
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');

	const result = await apiFetch<{ items?: NoteDto[] }>(event, '/v1/notes');
	// The cookie was stale rather than absent. Same answer: sign in.
	if (result.status === 401) redirect(303, '/login');

	if (!result.ok) {
		return { notes: [] as NoteDto[], problem: messageFor(result.code) };
	}
	return { notes: result.data?.items ?? [], problem: null };
};

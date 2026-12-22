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
import { decodePreferences } from '../../lib/notes/preferences';
import type { PageServerLoad } from './$types';

interface NoteDto {
	id: string;
	title: string;
	body: string;
	properties: Record<string, unknown>[];
	created_at?: string | null;
	updated_at?: string | null;
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');

	event.setHeaders({ 'cache-control': 'private, no-store' });
	const [result, preferenceResult] = await Promise.all([
		apiFetch<{ items?: NoteDto[] }>(event, '/v1/notes'),
		apiFetch<unknown>(event, '/v1/notebook/prefs')
	]);
	// A stale cookie needs sign-in, not an apparently empty notebook/settings row.
	if (result.status === 401 || preferenceResult.status === 401) redirect(303, '/login');
	// null means unavailable, NOT "this account has no saved row". Never bootstrap
	// defaults or legacy storage over a server record that simply failed to load.
	const preferences = preferenceResult.ok ? decodePreferences(preferenceResult.data, preferenceResult.etag) : null;
	return {
		notes: result.ok ? result.data?.items ?? [] : [] as NoteDto[],
		problem: result.ok ? null : messageFor(result.code),
		preferences
	};
};

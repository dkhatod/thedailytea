import { redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import { editionRows, type Paper } from '../../lib/paper/types';
import { consumeDelivery } from '../../lib/server/delivery';
import type { PageServerLoad } from './$types';

export const load = (async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	// Preserve saved source-settings and in-flight generation bookmarks.
	if (event.url.searchParams.has('settings') || event.url.searchParams.has('job')) {
		redirect(303, `/sources${event.url.search}`);
	}
	const showDelivery = consumeDelivery(event);
	const today = new Date().toISOString();
	const paper = await apiFetch<Paper>(event, '/v1/profiles/default');
	if (!paper.ok) {
		if (paper.status === 401) redirect(303, '/login');
		return { paper: null, latest: null, error: messageFor(paper.code), today, showDelivery };
	}
	const editions = await apiFetch<unknown>(event, `/v1/profiles/${encodeURIComponent(paper.data.id)}/editions`);
	if (!editions.ok && editions.status === 401) redirect(303, '/login');
	return {
		paper: paper.data,
		latest: editions.ok ? (editionRows(editions.data)[0] ?? null) : null,
		error: editions.ok ? null : messageFor(editions.code),
		today,
		showDelivery
	};
}) satisfies PageServerLoad;

export type HomePageData = Awaited<ReturnType<typeof load>>;

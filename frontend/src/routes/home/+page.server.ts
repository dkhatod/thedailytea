import { redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import type { Paper } from '../../lib/paper/types';
import { consumeDelivery } from '../../lib/server/delivery';
import type { components } from '../../lib/api/generated/client';
import type { PageServerLoad } from './$types';

type HomeObservation = components['schemas']['HomeObservationResponse'];

export const load = (async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	if (event.url.searchParams.has('settings') || event.url.searchParams.has('job')) {
		redirect(303, `/sources${event.url.search}`);
	}
	const showDelivery = consumeDelivery(event);
	const today = new Date().toISOString();
	const [paper, account] = await Promise.all([
		apiFetch<Paper>(event, '/v1/papers/default'),
		apiFetch<{ username?: unknown } | null>(event, '/v1/me')
	]);
	if (paper.status === 401 || (account && !account.ok && account.status === 401)) {
		redirect(303, '/login');
	}
	const username = account?.ok && typeof account.data?.username === 'string'
		? account.data.username.trim() || null : null;
	if (!paper.ok) {
		return {
			username: null,
			paper: null,
			latest: null,
			counts: null,
			paperStatus: null,
			error: messageFor(paper.code),
			today,
			showDelivery
		};
	}
	const home = await apiFetch<HomeObservation>(
		event,
		`/v1/papers/${encodeURIComponent(paper.data.id)}/home`
	);
	if (!home.ok) {
		if (home.status === 401) redirect(303, '/login');
		return {
			username,
			paper: paper.data,
			latest: null,
			counts: null,
			paperStatus: null,
			error: messageFor(home.code),
			today,
			showDelivery
		};
	}
	return {
		username,
		paper: home.data.paper,
		latest: home.data.latest,
		counts: home.data.counts,
		paperStatus: home.data.status,
		error: null,
		today,
		showDelivery
	};
}) satisfies PageServerLoad;

export type HomePageData = Awaited<ReturnType<typeof load>>;

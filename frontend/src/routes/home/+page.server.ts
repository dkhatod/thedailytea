import { redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import { editionRows, type EditionSummary, type Paper } from '../../lib/paper/types';
import { consumeDelivery } from '../../lib/server/delivery';
import type { PaperStatusBody } from '../../lib/paper/status';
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
		return { username: null, paper: null, latest: null, editions: null, paperStatus: null, error: messageFor(paper.code), today, showDelivery };
	}
	// The reader's name needs no edition, so its read runs under the
	// pagination loop instead of after it.
	const accountPromise = apiFetch<{ username?: unknown } | null>(event, '/v1/account');
	const path = `/v1/profiles/${encodeURIComponent(paper.data.id)}/editions`;
	const editions = await apiFetch<unknown>(event, path);
	if (!editions.ok && editions.status === 401) redirect(303, '/login');
	let all: EditionSummary[] | null = null;
	if (editions.ok) {
		all = [];
		let body: unknown = editions.data;
		const cursors = new Set<string>();
		while (true) {
			if (!Array.isArray(body) && !(body && typeof body === 'object' && 'items' in body && Array.isArray(body.items))) {
				all = null;
				break;
			}
			all.push(...editionRows(body));
			const cursor = !Array.isArray(body) && body && typeof body === 'object' && 'next_cursor' in body ? body.next_cursor : null;
			if (cursor == null) break;
			if (typeof cursor !== 'string' || !cursor || cursors.has(cursor)) {
				all = null;
				break;
			}
			cursors.add(cursor);
			const next = await apiFetch<unknown>(event, `${path}?cursor=${encodeURIComponent(cursor)}`);
			if (!next.ok) {
				if (next.status === 401) redirect(303, '/login');
				all = null;
				break;
			}
			body = next.data;
		}
	}
	const account = await accountPromise;
	if (account && !account.ok && account.status === 401) redirect(303, '/login');
	const username = account?.ok && typeof account.data?.username === 'string'
		? account.data.username.trim() || null : null;
	// Why today's paper is late or missing (TASK-U0004). A side line: any
	// failure leaves it out rather than failing the newsstand.
	const status = await apiFetch<PaperStatusBody>(
		event,
		`/v1/profiles/${encodeURIComponent(paper.data.id)}/status`
	);
	return {
		username,
		paper: paper.data,
		editions: all,
		paperStatus: status?.ok ? status.data : null,
		latest: editions.ok ? (editionRows(editions.data)[0] ?? null) : null,
		error: editions.ok ? null : messageFor(editions.code),
		today,
		showDelivery
	};
}) satisfies PageServerLoad;

export type HomePageData = Awaited<ReturnType<typeof load>>;

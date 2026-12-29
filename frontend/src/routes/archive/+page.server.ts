import { redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import type { components } from '../../lib/api/generated/client';
import type { Paper } from '../../lib/paper/types';
import type { PageServerLoad } from './$types';

type EditionListResponse = components['schemas']['EditionListResponse'];
type EditionSummary = components['schemas']['EditionSummary'];

export interface ArchivePageData {
	paper: Paper | null;
	editions: EditionSummary[];
	nextCursor: string | null;
	view: string;
	cursor: string | null;
	error: string | null;
}

export const load = (async (event): Promise<ArchivePageData> => {
	event.setHeaders({ 'cache-control': 'private, no-store' });
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const view = event.url.searchParams.get('view') === 'list' ? 'list' : 'dashboard';
	const cursor = event.url.searchParams.get('cursor');
	const empty = { editions: [] as EditionSummary[], nextCursor: null as string | null, view, cursor };
	const paper = await apiFetch<Paper>(event, '/v1/papers/default');
	if (!paper.ok) {
		if (paper.status === 401) redirect(303, '/login');
		return { ...empty, paper: null, error: messageFor(paper.code) };
	}
	const query = new URLSearchParams({ limit: '20' });
	if (cursor !== null) query.set('cursor', cursor);
	const editions = await apiFetch<EditionListResponse>(event, `/v1/papers/${encodeURIComponent(paper.data.id)}/editions?${query}`);
	if (!editions.ok) {
		if (editions.status === 401) redirect(303, '/login');
		return { ...empty, paper: paper.data, error: editions.code === 'invalid_cursor' ? 'This archive bookmark is no longer valid. Return to the newest editions.' : messageFor(editions.code) };
	}
	return { ...empty, paper: paper.data, editions: editions.data.items, nextCursor: editions.data.next_cursor ?? null, error: null };
}) satisfies PageServerLoad;


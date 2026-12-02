import { redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import type { PageServerLoad } from './$types';
import type { ArchiveMonths, ArchivePage, ArchivePaper } from './types';

export interface ArchivePageData {
	papers: ArchivePaper[];
	months: ArchiveMonths | null;
	initial: ArchivePage | null;
	month: string;
	today: string;
	error: string | null;
}

export const load = (async (event): Promise<ArchivePageData> => {
	event.setHeaders({ 'cache-control': 'private, no-store' });
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const today = new Date().toISOString();
	const month = today.slice(0, 7);
	const end = new Date(Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 1)).toISOString().slice(0, 10);
	const query = new URLSearchParams({ start: `${month}-01`, end, limit: '100' });
	const [papers, months, initial] = await Promise.all([
		apiFetch<{ items: ArchivePaper[] }>(event, '/v1/archive/papers'),
		apiFetch<ArchiveMonths>(event, '/v1/archive/months'),
		apiFetch<ArchivePage>(event, `/v1/archive/editions?${query}`)
	]);
	const failure = [papers, months, initial].find((result) => !result.ok);
	if (failure && !failure.ok && failure.status === 401) redirect(303, '/login');
	return {
		papers: papers.ok ? papers.data.items : [],
		months: months.ok ? months.data : null,
		initial: initial.ok ? initial.data : null,
		month,
		today,
		error: failure && !failure.ok ? messageFor(failure.code) : null
	};
}) satisfies PageServerLoad;

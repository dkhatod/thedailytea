import { error, redirect } from '@sveltejs/kit';
import type { components } from '../../lib/api/generated/client';
import { apiFetch, messageFor } from '../../lib/server/api';
import type { PageServerLoad } from './$types';

type ExtensionPackage = components['schemas']['ExtensionPackage'];
type JobFilter = 'all' | 'sources' | 'looks';

function filterOf(value: string | null): JobFilter {
	if (value === 'sources') return 'sources';
	if (value === 'looks') return 'looks';
	return 'all';
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const paperId = event.url.searchParams.get('paper');
	const [result, paper] = await Promise.all([
		apiFetch<ExtensionPackage[]>(event, '/v1/extensions'),
		paperId
			? apiFetch<{ id: string; name: string }>(event, `/v1/profiles/${encodeURIComponent(paperId)}`)
			: Promise.resolve(null)
	]);
	if (!result.ok) {
		if (result.status === 401) redirect(303, '/login');
		error(502, messageFor(result.code));
	}
	if (paper && !paper.ok) {
		if (paper.status === 401) redirect(303, '/login');
		if (paper.status === 404 || paper.status === 422) error(404, 'Paper not found');
		error(502, messageFor(paper.code));
	}
	return {
		packages: result.data,
		filter: filterOf(event.url.searchParams.get('job')),
		paperName: paper?.ok ? paper.data.name : null
	};
};

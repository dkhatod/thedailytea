import { error, redirect } from '@sveltejs/kit';
import { loadEdition, loadPrintPlan } from '../../../../../../lib/server/editions';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, fetch, cookies, url }) => {
	const number = Number(params.number);
	if (!Number.isInteger(number) || number < 1) error(404, 'Edition not found');
	if (!cookies.get('tdt_session')) redirect(303, '/login');
	const reader = { fetch, cookies };
	const page = await loadEdition(reader, params.slug, number);
	if (!page.editionId) error(404, 'Edition not found');
	const printPlan = await loadPrintPlan(reader, page.editionId);
	const homePrint = url.searchParams.get('home') === '1';
	return { ...page, printPlan, homePrint };
};

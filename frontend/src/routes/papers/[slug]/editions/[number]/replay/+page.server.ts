import { error, redirect } from '@sveltejs/kit';
import { lookupEdition } from '../../../../../../lib/server/editions';
import { loadReplayReceipt } from '../../../../../../lib/server/replayLab';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, url, fetch, cookies, setHeaders }) => {
	setHeaders({ 'cache-control': 'private, no-store' });
	const number = Number(params.number);
	if (!Number.isInteger(number) || number < 1) error(404, 'Edition not found');
	const token = cookies.get('tdt_session');
	if (!token) redirect(303, '/login');
	const reader = { fetch, cookies };
	const found = await lookupEdition(reader, token, params.slug, number);
	const edition = found.edition;
	const recipeChecked = url.searchParams.get('check') === 'recipe';
	const [renderReceipt, recipeReceipt] = await Promise.all([
		loadReplayReceipt(reader, edition.id, 'render'),
		recipeChecked ? loadReplayReceipt(reader, edition.id, 'recipe') : Promise.resolve(null)
	]);
	return {
		slug: params.slug,
		edition: {
			id: edition.id,
			number: edition.number,
			localDate: edition.local_date,
			composedAt: edition.composed_at
		},
		renderReceipt,
		recipeChecked,
		recipeReceipt
	};
};

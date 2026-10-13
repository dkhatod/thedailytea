import { error, redirect } from '@sveltejs/kit';
import { loadEdition } from '../../../../../lib/server/editions';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, fetch, cookies }) => {
	const number = Number(params.number);
	if (!Number.isInteger(number) || number < 1) error(404, 'Edition not found');
	// Presence only here; the API validates the session on every read.
	if (!cookies.get('tdt_session')) redirect(303, '/login');

	return loadEdition({ fetch, cookies }, params.slug, number);
};

import { error, redirect } from '@sveltejs/kit';
import { loadEdition } from '../../../../../lib/server/editions';
import { loadReaderPrefs, saveReaderPrefs } from '../../../../../lib/server/reader';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, fetch, cookies }) => {
	const number = Number(params.number);
	if (!Number.isInteger(number) || number < 1) error(404, 'Edition not found');
	// Presence only here; the API validates the session on every read.
	if (!cookies.get('tdt_session')) redirect(303, '/login');

	const reader = { fetch, cookies };
	// Settings are not worth blocking a paper for: a failed read is a null and
	// the reader uses its device defaults.
	const [page, prefs] = await Promise.all([
		loadEdition(reader, params.slug, number),
		loadReaderPrefs(reader)
	]);

	return { ...page, prefs };
};

export const actions: Actions = {
	/** Make this my default: the only thing that commits a reader's view. */
	savePrefs: async ({ request, fetch, cookies }) => {
		const payload = (await request.json()) as Parameters<typeof saveReaderPrefs>[1];
		return { saved: await saveReaderPrefs({ fetch, cookies }, payload) };
	}
};

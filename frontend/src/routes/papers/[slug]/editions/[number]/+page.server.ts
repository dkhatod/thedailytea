import { error, redirect } from '@sveltejs/kit';
import { loadComposeFailure } from '../../../../../lib/server/composeFailure';
import { loadEdition } from '../../../../../lib/server/editions';
import { loadReaderPrefs } from '../../../../../lib/server/reader';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, fetch, cookies }) => {
	const number = Number(params.number);
	if (!Number.isInteger(number) || number < 1) error(404, 'Edition not found');
	// Presence only here; the API validates the session on every read.
	if (!cookies.get('tdt_session')) redirect(303, '/login');

	const reader = { fetch, cookies };
	// Settings are not worth blocking a paper for: a failed read is a null and
	// the reader uses its device defaults.
	const [page, prefs, composeFailure] = await Promise.all([
		loadEdition(reader, params.slug, number),
		loadReaderPrefs(reader),
		// Why this paper's newest compose did not print, when it did not (ADR-0089 §2):
		// a reader opening yesterday's edition should learn why today's is missing.
		loadComposeFailure(reader, params.slug)
	]);

	return { ...page, prefs, composeFailure };
};

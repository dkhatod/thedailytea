import { error, redirect } from '@sveltejs/kit';
import { editionReaderPath } from '../../../lib/server/editions';
import type { PageServerLoad } from './$types';

/** Any UUID the API accepts. The route id is a uuid; anything else is a 404. */
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * The old edition URL, `/edition/{edition_id}`. It only carries an id, so the
 * edition read supplies the paper and number, then this sends the reader to
 * the canonical `/papers/{paper_id}/editions/{number}`.
 */
export const load: PageServerLoad = async ({ params, fetch, cookies }) => {
	// Presence only here; the API validates the session on every read.
	if (!cookies.get('tdt_session')) redirect(303, '/login');
	if (!UUID.test(params.editionId)) error(404, 'Edition not found');
	redirect(303, await editionReaderPath({ fetch, cookies }, params.editionId));
};

/**
 * One edition of the review station: its bundle, the index for the way back and the way
 * on, and the owner's notes on its pages (DK0375). A development route only.
 */
import { dev } from '$app/env';
import { error } from '@sveltejs/kit';
import {
	EMPTY_HINT,
	bundleDir,
	bundleSource,
	isEditionId,
	readBundle,
	readIndex
} from '../../../../../lib/curated/review/store';
import { notesFor, readNotes } from '../../../../../lib/curated/review/notes';
import { readVerdicts, verdictsFor } from '../../../../../lib/curated/review/verdicts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params }) => {
	if (!dev) error(404, 'Not found');
	if (!isEditionId(params.edition)) error(404, 'No such edition');
	const index = await readIndex().catch(() => null);
	if (!index) error(404, `Run \`${EMPTY_HINT}\` to build the bundles.`);
	const entry = index.editions.find((edition) => edition.edition_id === params.edition);
	if (!entry) error(404, `No edition named ${params.edition}`);
	let bundle;
	try {
		bundle = await readBundle(params.edition);
	} catch {
		error(404, `The index names ${params.edition} and its bundle is missing`);
	}
	const notebook = await readNotes(bundleDir());
	const book = await readVerdicts(bundleDir());
	return {
		bundle,
		index,
		source: bundleSource(),
		hint: EMPTY_HINT,
		notes: notesFor(notebook, params.edition),
		verdicts: verdictsFor(book, params.edition)
	};
};

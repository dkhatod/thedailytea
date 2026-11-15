/**
 * The review station's front page: every edition the bundle command composed, with the
 * pages it holds and what is wrong with them (DK0375).
 *
 * The fixture editions and the owner's private days sit in one list; a private day is
 * marked, because its text belongs to real sources and is never committed. Nothing built
 * yet is a state the page explains rather than a 404: it states the one command.
 *
 * A development route only: in a built app it is a 404, because a page plan reaches the
 * reader through the edition, not a directory of files.
 */
import { dev } from '$app/env';
import { error } from '@sveltejs/kit';
import { EMPTY_HINT, bundleDir, bundleSource, readIndex } from '../../../../lib/curated/review/store';
import { noteCount, readNotes } from '../../../../lib/curated/review/notes';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	if (!dev) error(404, 'Not found');
	const index = await readIndex().catch(() => null);
	const notebook = await readNotes(bundleDir());
	return {
		index,
		source: bundleSource(),
		hint: EMPTY_HINT,
		notes: Object.fromEntries(
			(index?.editions ?? []).map((entry) => [
				entry.edition_id,
				noteCount(notebook, entry.edition_id)
			])
		)
	};
};

/**
 * Saving one of the owner's page notes (DK0375).
 *
 * The station posts `{edition_id, page_n, text}` here; the note lands in
 * `harness-local/review/notes.json` (`lib/curated/review/notes.ts` holds the shape).
 * A development route only: in a built app it is a 404, so nothing a reader writes
 * can reach a file.
 */
import { dev } from '$app/env';
import { error, json } from '@sveltejs/kit';
import { bundleDir } from '../../../../../lib/curated/review/store';
import { saveNote, validNote } from '../../../../../lib/curated/review/notes';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async ({ request }) => {
	if (!dev) error(404, 'Not found');
	let body: unknown;
	try {
		body = await request.json();
	} catch {
		error(400, 'A note is JSON: {edition_id, page_n, text}');
	}
	if (!validNote(body)) error(400, 'A note is {edition_id, page_n, text}, with a page from 1');
	return json({ note: await saveNote(bundleDir(), body) });
};

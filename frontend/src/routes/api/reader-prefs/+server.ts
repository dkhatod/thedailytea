/**
 * Save the reader's preferences (docs/auth-and-api.md §4, ADR-0014).
 *
 * The browser talks only to SvelteKit. This route forwards the same payload to
 * the internal API with the session cookie, and answers a small JSON result so
 * the reader can tell the truth about whether the server accepted it.
 *
 * A form action would also work, but SvelteKit's action transport expects
 * form-encoded bodies; a JSON endpoint says what it does in one place and is
 * usable by any client that already has the payload.
 */
import { json } from '@sveltejs/kit';
import { saveReaderPrefs } from '../../../lib/server/reader';
import type { ReaderPrefsPayload } from '../../../lib/reader/settings';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async ({ request, fetch, cookies }) => {
	let payload: ReaderPrefsPayload;
	try {
		payload = (await request.json()) as ReaderPrefsPayload;
	} catch {
		return json({ saved: false }, { status: 400 });
	}
	if (
		!payload ||
		typeof payload !== 'object' ||
		typeof payload.pace !== 'string' ||
		typeof payload.pages !== 'number'
	) {
		return json({ saved: false }, { status: 400 });
	}
	const saved = await saveReaderPrefs({ fetch, cookies }, payload);
	return json({ saved });
};

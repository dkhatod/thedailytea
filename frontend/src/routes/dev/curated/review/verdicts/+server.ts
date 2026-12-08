/**
 * Saving the owner's verdict on a feature he was shown (TASK-DK0373, plan §8.0).
 *
 * The station posts `{edition, item_id, verdict}` here; the line lands in
 * `harness-local/review/verdicts.json` (`lib/curated/review/verdicts.ts` holds the shape).
 * A `null` verdict takes a tap back and removes the line. A development route only: in a
 * built app it is a 404, so nothing a reader touches can reach a file.
 */
import { dev } from '$app/env';
import { error, json } from '@sveltejs/kit';
import { bundleDir } from '../../../../../lib/curated/review/store';
import { saveVerdict, validVerdict } from '../../../../../lib/curated/review/verdicts';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async ({ request }) => {
	if (!dev) error(404, 'Not found');
	let body: unknown;
	try {
		body = await request.json();
	} catch {
		error(400, 'A verdict is JSON: {edition, item_id, verdict}');
	}
	if (!validVerdict(body)) {
		error(400, 'A verdict is {edition, item_id, verdict} with right-to-feature or would-not-have');
	}
	return json({ verdict: await saveVerdict(bundleDir(), body) });
};

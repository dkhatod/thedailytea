/**
 * The settings surface's data and writes, as JSON (ADR-0043; TASK-DK0104).
 *
 * A SvelteKit action can only be enhanced from the page that owns it, so a
 * dialog on `/home` has no way to submit the settings form. Rather than give the
 * dialog a second save path, the surface posts the same `FormData` here from
 * both containers. The page keeps its actions for the no-JavaScript submit.
 */
import { json } from '@sveltejs/kit';
import {
	readPaperSettings,
	resetPaperLayout,
	savePaperSettings
} from '../../../../../lib/server/paperSettings';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async (event) => json(await readPaperSettings(event));

export const POST: RequestHandler = async (event) => {
	const action = event.url.searchParams.get('action') ?? 'save';
	const result =
		action === 'reset'
			? await resetPaperLayout(event)
			: await savePaperSettings(event, await event.request.formData());
	if (!result.ok) {
		return json({ ok: false, message: result.message }, { status: result.status });
	}
	return json({ ok: true, layout: result.layout, schedule: result.schedule });
};

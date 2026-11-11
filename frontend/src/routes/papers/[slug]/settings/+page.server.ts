/**
 * Paper settings: the schedule (docs/composition.md §7) and the layout
 * (ADR-0038; TASK-DK0098), saved as one draft (TASK-DK0108).
 *
 * The read and the two writes live in `lib/server/paperSettings.ts`, because the
 * same surface is hosted as a page and as a dialog (ADR-0043; TASK-DK0104) and
 * the dialog posts to `./draft`. What stays here is the page's own contract: a
 * loader, and two actions that answer a plain form post so the page still saves
 * with JavaScript off.
 */
import { fail } from '@sveltejs/kit';
import { readPaperSettings, resetPaperLayout, savePaperSettings } from '../../../../lib/server/paperSettings';
import type { Actions, PageServerLoad } from './$types';

export type { PaperSettingsData, SourceChoice } from '../../../../lib/settings/data';

export const load: PageServerLoad = async (event) => readPaperSettings(event);

export const actions: Actions = {
	save: async (event) => {
		const result = await savePaperSettings(event, await event.request.formData());
		if (!result.ok) return fail(result.status, { action: 'save' as const, message: result.message });
		return { saved: 'all' as const };
	},

	reset: async (event) => {
		const result = await resetPaperLayout(event);
		if (!result.ok) return fail(result.status, { action: 'save' as const, message: result.message });
		return { saved: 'all' as const };
	}
};

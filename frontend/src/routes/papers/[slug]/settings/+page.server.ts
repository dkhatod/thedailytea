/**
 * Paper settings: the schedule (TASK-U0003; docs/composition.md §7).
 *
 * `GET /v1/profiles/{id}/schedule` fills the form and the "next edition"
 * line; the `schedule` action saves with `PUT`. A plain form, so it works
 * without JavaScript. The timezone is the account's and is shown, not edited.
 */
import { error, fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../lib/server/api';
import { parseScheduleForm, type PaperSchedule } from '../../../../lib/paper/schedule';
import type { Actions, PageServerLoad } from './$types';

function path(slug: string): string {
	return `/v1/profiles/${encodeURIComponent(slug)}/schedule`;
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const result = await apiFetch<PaperSchedule>(event, path(event.params.slug));
	if (!result.ok) {
		if (result.status === 401) redirect(303, '/login');
		if (result.status === 404 || result.status === 422) error(404, 'Paper not found');
		error(502, messageFor(result.code));
	}
	return { slug: event.params.slug, schedule: result.data };
};

export const actions: Actions = {
	schedule: async (event) => {
		const parsed = parseScheduleForm(await event.request.formData());
		if (!parsed.ok) return fail(400, { message: parsed.message });
		const result = await apiFetch<PaperSchedule>(event, path(event.params.slug), {
			method: 'PUT',
			body: { days: parsed.days, time: parsed.time }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) error(404, 'Paper not found');
			return fail(result.status >= 500 ? 502 : result.status, {
				message: messageFor(result.code)
			});
		}
		return { saved: true };
	}
};

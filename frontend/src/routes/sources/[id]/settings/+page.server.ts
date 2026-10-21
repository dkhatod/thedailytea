/**
 * A source's settings (docs/adr/0014).
 *
 * `GET /v1/sources/{id}/settings` gives the plugin's config schema, the
 * config, and which secrets are stored (never their values). The page builds
 * a form from the schema plus a JSON view of the same config. Saving `PUT`s
 * the whole config and only the secrets the user typed or cleared.
 *
 * Works without JavaScript: the form posts here and the API validates.
 */
import { error, fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../lib/server/api';
import {
	formFields,
	updateFromForm,
	type SourceSettings
} from '../../../../lib/settings/schemaForm';
import type { FieldError } from '../../../../lib/settings/validate';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const result = await apiFetch<SourceSettings>(
		event,
		`/v1/sources/${encodeURIComponent(event.params.id)}/settings`
	);
	if (!result.ok) {
		if (result.status === 401) redirect(303, '/login');
		if (result.status === 404 || result.status === 422) error(404, 'Source not found');
		return { settings: null, error: messageFor(result.code) };
	}
	return { settings: result.data, error: null };
};

export const actions: Actions = {
	save: async (event) => {
		const path = `/v1/sources/${encodeURIComponent(event.params.id)}/settings`;
		const current = await apiFetch<SourceSettings>(event, path);
		if (!current.ok) {
			if (current.status === 401) redirect(303, '/login');
			return fail(current.status >= 500 ? 502 : current.status, {
				message: messageFor(current.code),
				errors: [] as FieldError[]
			});
		}
		const form = await event.request.formData();
		const update = updateFromForm(
			formFields(current.data.config_schema),
			current.data.config,
			form
		);
		if ('error' in update) {
			return fail(400, { message: messageFor(update.error), errors: [] as FieldError[] });
		}

		const result = await apiFetch<SourceSettings>(event, path, {
			method: 'PUT',
			body: { config: update.config, secrets: update.secrets }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				message: messageFor(result.code),
				errors: result.errors ?? []
			});
		}
		return { saved: true as const };
	}
};

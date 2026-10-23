/**
 * Home: the signed-in user's paper controls.
 *
 * - "Add a Substack" (`POST /v1/sources/substack`) and the source list.
 * - "Generate my paper": `POST /v1/profiles/{id}/editions` (TASK-DK0003)
 *   queues a compose and answers with a job id. The page then reloads itself
 *   (meta refresh, so it works without JavaScript) until `GET /v1/jobs/{id}`
 *   is finished, and shows the newest edition from the edition list.
 * - Source settings (`?settings=<id>`): the card is rendered over this page and
 *   saved by the `save` action, so there is no separate settings route.
 *
 * Rendering the edition itself belongs to the reading story.
 */
import { fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor, postAuth } from '../../lib/server/api';
import type { AddSubstackResponse, GenerateResponse } from '../../lib/paper/types';
import { formFields, updateFromForm, type SourceSettings } from '../../lib/settings/schemaForm';
import type { FieldError } from '../../lib/settings/validate';
import { defaultPaper, loadPaperOverview } from '../../lib/server/paperOverview';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	const overview = await loadPaperOverview(event);
	// `?settings=<id>` opens the settings card over the paper, so that URL is a
	// real page: a reload or a link renders the card server-side, and without
	// JavaScript the form below still posts and validates.
	const requested = event.url.searchParams.get('settings');
	if (!requested) return { ...overview, openSettings: null, settingsError: null };

	const result = await apiFetch<SourceSettings>(
		event,
		`/v1/sources/${encodeURIComponent(requested)}/settings`
	);
	if (!result.ok) {
		if (result.status === 401) redirect(303, '/login');
		return { ...overview, openSettings: null, settingsError: messageFor(result.code) };
	}
	return { ...overview, openSettings: result.data, settingsError: null };
};

export const actions: Actions = {
	/** Saves one source's settings from the card. The card carries its own id in
	 * a hidden field, so the action does not depend on the query string. */
	save: async (event) => {
		const form = await event.request.formData();
		const sourceId = String(form.get('source_id') ?? '');
		if (!sourceId) {
			return fail(400, {
				action: 'save' as const,
				message: 'No source was selected.',
				errors: [] as FieldError[]
			});
		}
		const path = `/v1/sources/${encodeURIComponent(sourceId)}/settings`;
		const current = await apiFetch<SourceSettings>(event, path);
		if (!current.ok) {
			if (current.status === 401) redirect(303, '/login');
			return fail(current.status >= 500 ? 502 : current.status, {
				action: 'save' as const,
				message: messageFor(current.code),
				errors: [] as FieldError[]
			});
		}
		const update = updateFromForm(
			formFields(current.data.config_schema),
			current.data.config,
			form
		);
		if ('error' in update) {
			return fail(400, {
				action: 'save' as const,
				message: messageFor(update.error),
				errors: [] as FieldError[]
			});
		}

		const result = await apiFetch<SourceSettings>(event, path, {
			method: 'PUT',
			body: { config: update.config, secrets: update.secrets }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'save' as const,
				message: messageFor(result.code),
				errors: result.errors ?? []
			});
		}
		return { action: 'save' as const, saved: true as const, settings: result.data };
	},

	addSubstack: async (event) => {
		const form = await event.request.formData();
		const handle = String(form.get('handle') ?? '').trim();
		const result = await apiFetch<AddSubstackResponse>(event, '/v1/sources/substack', {
			method: 'POST',
			body: { handle_or_url: handle }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'addSubstack' as const,
				message: messageFor(result.code),
				handle
			});
		}
		return {
			action: 'addSubstack' as const,
			added: result.data.alias,
			created: result.data.created
		};
	},

	generate: async (event) => {
		const paper = await defaultPaper(event);
		const result = await apiFetch<GenerateResponse>(
			event,
			`/v1/profiles/${paper.id}/editions`,
			{ method: 'POST' }
		);
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'generate' as const,
				message: messageFor(result.code)
			});
		}
		redirect(303, `/home?job=${encodeURIComponent(String(result.data.job_id))}`);
	},

	logout: async (event) => {
		// The API revokes the session and answers with a cookie that clears it.
		await postAuth(event, '/v1/logout', null);
		// Drop it here too, so an unreachable API does not leave the user looking signed in.
		event.cookies.delete('tdt_session', { path: '/' });
		redirect(303, '/login');
	}
};

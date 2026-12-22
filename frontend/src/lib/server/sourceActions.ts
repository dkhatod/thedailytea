/**
 * The source manager's form actions, shared by every page that mounts
 * `SourceManager` (home and setup): add a source, fetch one now, remove one.
 *
 * A catalog card is added by its id and resolved server-side; anything else is
 * a handle or a link, and the platform is read from it (`detectSource`). "Fetch now" waits for the
 * worker (`POST /v1/sources/{id}/fetch`); "Remove" is a soft delete.
 */
import { fail, redirect, type RequestEvent } from '@sveltejs/kit';
import { detectSource, findStarter, parseTags, type Detected } from '../paper/sources';
import { configFromForm } from '../settings/schemaForm';
import { setupInputFor } from '../settings/pluginSetup';
import type { FieldError } from '../settings/validate';
import type {
	AddSourceResponse,
	FetchNowResponse,
	PluginOut,
	SourceCatalogItem,
	SourceCatalogOut
} from '../paper/types';
import { apiFetch, messageFor } from './api';

type ApiEvent = Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>;

/** Keep onboarding's default while addressing a paper explicitly on its own route. */
function paperContext(event: RequestEvent) {
	const id = event.params?.slug;
	return id ? { profile_id: id } : {};
}

function sourcesPath(event: RequestEvent) {
	if (event.url.pathname.endsWith('/settings')) return `${event.url.pathname}?view=library`;
	return event.params?.slug ? `/papers/${encodeURIComponent(event.params.slug)}/sources` : '/sources';
}

/** File a newly followed source when the reader started from a section row. */
async function fileInSection(event: RequestEvent, form: FormData, source: AddSourceResponse, pluginId?: string) {
	const section = String(form.get('section') ?? '').trim();
	// News is the topic group: a Google News source needs its own child desk,
	// rather than a parent assignment that overrides the editor's topic claim.
	if (!section || !event.params?.slug || (section === 'news' && pluginId === 'google_news')) return null;
	const path = `/v1/profiles/${encodeURIComponent(event.params.slug)}/sources/${encodeURIComponent(source.source_id)}`;
	const result = await apiFetch(event, path, { method: 'PUT', body: { desk: section } });
	return result.ok ? null : 'The source was added, but could not be filed in that section. Choose its section in Library.';
}

export const sourceActions = {
	/**
	 * Creates the plugin source the setup card filled in.
	 *
	 * The plugin, its schema and its identity affordance all come from the
	 * server, not from the submitted form: the action reads the catalog, then
	 * derives the identity field from the schema's `readOnly` annotation and
	 * parses the typed value with the plugin's registered input. The schema
	 * controls are read back **by kind** (`configFromForm`), so a checkbox
	 * arrives as a boolean and a numeric string stays a string. Nothing here
	 * hardcodes a plugin's fields.
	 *
	 * The verify fetch runs worker-side; a refused value answers with a typed
	 * reason and the card keeps its drafts. A created source redirects back to
	 * the list, which closes the card.
	 */
	setupSource: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const pluginId = String(form.get('plugin_id') ?? '');
		const typed = String(form.get('identity') ?? '').trim();
		// Blank leaves the source under the plugin's own id (the service seed).
		const tags = parseTags(String(form.get('tags') ?? ''));

		const plugins = await apiFetch<PluginOut[]>(event, '/v1/plugins');
		if (!plugins.ok) {
			if (plugins.status === 401) redirect(303, '/login');
			return fail(plugins.status >= 500 ? 502 : plugins.status, {
				action: 'setupSource' as const,
				message: messageFor(plugins.code)
			});
		}
		const plugin = plugins.data.find((entry) => entry.id === pluginId);
		if (!plugin) {
			return fail(404, {
				action: 'setupSource' as const,
				message: 'That kind of source is not available on this instance.'
			});
		}

		const input = setupInputFor(plugin);
		const identity = input.parse(typed);
		if ('error' in identity) {
			return fail(422, {
				action: 'setupSource' as const,
				message: identity.error,
				errors: [{ field: input.field, code: 'identity' } as FieldError]
			});
		}
		const { config } = configFromForm(plugin.config_schema, form);
		const result = await apiFetch<AddSourceResponse>(event, '/v1/sources/plugin', {
			method: 'POST',
			body: {
				plugin_id: plugin.id,
				...paperContext(event),
				config: { ...config, [input.field]: identity.value },
				name: input.name(identity.value),
				...(tags.length ? { tags } : {})
			}
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'setupSource' as const,
				message: (result.code && input.messages?.[result.code]) || messageFor(result.code),
				errors: result.errors
			});
		}
		const filingError = await fileInSection(event, form, result.data, plugin.id);
		if (filingError) return fail(502, { action: 'setupSource' as const, message: filingError });
		// Created: back to the list, which is the visible confirmation and
		// closes the card (the popup opens from `?setup=`).
		redirect(303, sourcesPath(event));
	},

	addSuggestion: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const suggestionId = String(form.get('suggestion_id') ?? '').trim();
		const label = String(form.get('source') ?? '').trim();
		const tags = parseTags(String(form.get('tags') ?? ''));
		const result = await apiFetch<AddSourceResponse>(
			event,
			`/v1/source-catalog/${encodeURIComponent(suggestionId)}/add`,
			{
				method: 'POST',
				body: {
					...paperContext(event),
					...(tags.length ? { tags } : {})
				}
			}
		);
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'addSource' as const,
				message: messageFor(result.code),
				source: label
			});
		}
		const filingError = await fileInSection(event, form, result.data);
		if (filingError) return fail(502, { action: 'addSource' as const, message: filingError, source: label });
		return { action: 'addSource' as const, added: result.data.name, already: result.data.already_following };
	},

	addSource: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const typed = String(form.get('source') ?? '').trim();
		// Blank leaves the source with its platform's tag (the service seed).
		const tags = parseTags(String(form.get('tags') ?? ''));

		// A catalog entry typed by name is resolved server-side like a card add.
		const catalog = await apiFetch<SourceCatalogOut>(event, '/v1/source-catalog');
		const starter = catalog.ok ? findStarter(catalog.data.items, typed) : undefined;
		if (starter) {
			const result = await apiFetch<AddSourceResponse>(
				event,
				`/v1/source-catalog/${encodeURIComponent(starter.id)}/add`,
				{
					method: 'POST',
					body: {
						...paperContext(event),
						...(tags.length ? { tags } : {})
					}
				}
			);
			if (!result.ok) {
				if (result.status === 401) redirect(303, '/login');
				return fail(result.status >= 500 ? 502 : result.status, {
					action: 'addSource' as const,
					message: messageFor(result.code),
					source: typed
				});
			}
			const filingError = await fileInSection(event, form, result.data, starter.plugin_id);
			if (filingError) return fail(502, { action: 'addSource' as const, message: filingError, source: typed });
			return { action: 'addSource' as const, added: result.data.name, already: result.data.already_following };
		}
		const detected: Detected = detectSource(typed);
		if ('error' in detected) {
			return fail(422, { action: 'addSource' as const, message: detected.error, source: typed });
		}
		// A pasted allevents link opens the setup card prefilled, like the card's
		// Add button does: one surface for the city and the options.
		if (detected.kind === 'allevents') {
			redirect(303, `${sourcesPath(event)}${sourcesPath(event).includes('?') ? '&' : '?'}setup=all_events&link=${encodeURIComponent(typed)}`);
		}
		if (detected.kind === 'anilist') {
			redirect(303, `${sourcesPath(event)}${sourcesPath(event).includes('?') ? '&' : '?'}setup=anilist&link=${encodeURIComponent(typed)}`);
		}
		if (detected.kind === 'youtube') {
			redirect(303, `${sourcesPath(event)}${sourcesPath(event).includes('?') ? '&' : '?'}setup=youtube&link=${encodeURIComponent(typed)}`);
		}
		if (detected.kind === 'google_news') {
			redirect(303, `${sourcesPath(event)}${sourcesPath(event).includes('?') ? '&' : '?'}setup=google_news&link=${encodeURIComponent(typed)}`);
		}
		const result =
			detected.kind === 'feed'
				? await apiFetch<AddSourceResponse>(event, '/v1/sources/feed', {
						method: 'POST',
						body: { url: typed, ...paperContext(event), ...(tags.length ? { tags } : {}) }
					})
				: await apiFetch<AddSourceResponse>(event, '/v1/sources/substack', {
						method: 'POST',
						body: { handle_or_url: typed, ...paperContext(event), ...(tags.length ? { tags } : {}) }
					});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'addSource' as const,
				message: messageFor(result.code),
				source: typed
			});
		}
		const filingError = await fileInSection(event, form, result.data);
		if (filingError) return fail(502, { action: 'addSource' as const, message: filingError, source: typed });
		return {
			action: 'addSource' as const,
			added: result.data.name,
			already: result.data.already_following
		};
	},

	fetchNow: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const id = String(form.get('id') ?? '');
		const result = await apiFetch<FetchNowResponse>(
			event,
			`/v1/sources/${encodeURIComponent(id)}/fetch`,
			{
				method: 'POST'
			}
		);
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'fetchNow' as const,
				id,
				message: messageFor(result.code)
			});
		}
		return { action: 'fetchNow' as const, id, finished: result.data.finished };
	},

	removeSource: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const id = String(form.get('id') ?? '');
		const name = String(form.get('name') ?? '');
		const paperId = event.params?.slug;
		const path = paperId
			? `/v1/profiles/${encodeURIComponent(paperId)}/sources/${encodeURIComponent(id)}`
			: `/v1/sources/${encodeURIComponent(id)}`;
		const result = await apiFetch<null>(event, path, { method: 'DELETE' });
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'removeSource' as const,
				id,
				message: messageFor(result.code)
			});
		}
		return { action: 'removeSource' as const, removed: name };
	}
};

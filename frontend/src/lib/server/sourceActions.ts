/**
 * The source manager's form actions, shared by every page that mounts
 * `SourceManager` (home and setup): add a source, fetch one now, remove one.
 *
 * A card from the starter catalog is followed by its feed; anything else is a
 * handle or a link, and the platform is read from it (`detectSource`). "Fetch now" waits for the
 * worker (`POST /v1/sources/{id}/fetch`); "Remove" is a soft delete.
 */
import { fail, redirect, type RequestEvent } from '@sveltejs/kit';
import { cityFromInput, cityName, detectSource, findStarter, type Detected } from '../paper/sources';
import type { AddSubstackResponse, FetchNowResponse, StarterSource } from '../paper/types';
import { apiFetch, messageFor } from './api';

type ApiEvent = Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>;

export const sourceActions = {
	/**
	 * Creates the plugin source the setup card filled in: the link field gives
	 * the city (parsed), the schema fields ride along. The verify fetch runs
	 * server-side; a refused link answers with a typed reason and the card
	 * keeps its drafts.
	 */
	setupSource: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const pluginId = String(form.get('plugin_id') ?? '');
		const typed = String(form.get('link') ?? '').trim();
		const input = cityFromInput(typed);
		if ('error' in input) {
			return fail(422, {
				action: 'setupSource' as const,
				message: input.error,
				link: typed
			});
		}
		const city = input.city;
		const config: Record<string, unknown> = { city };
		for (const [key, value] of form.entries()) {
			if (key === 'plugin_id' || key === 'link') continue;
			if (typeof value !== 'string' || value === '') continue;
			config[key] = /^\d+$/.test(value.trim()) ? Number(value) : value;
		}
		const result = await apiFetch<AddSubstackResponse>(event, '/v1/sources/plugin', {
			method: 'POST',
			body: { plugin_id: pluginId, config, name: cityName(city) }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'setupSource' as const,
				message: messageFor(result.code),
				link: typed
			});
		}
		return {
			action: 'setupSource' as const,
			added: result.data.name,
			already: result.data.already_following
		};
	},

	addSource: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const typed = String(form.get('source') ?? '').trim();

		// A card from the starter catalog is followed by its feed. Anything else is
		// a handle or a link, and the platform is read from it.
		const catalog = await apiFetch<StarterSource[]>(event, '/v1/onboarding/catalog');
		const starter = catalog.ok ? findStarter(catalog.data, typed) : undefined;
		const detected: Detected = starter ? { kind: 'substack' } : detectSource(typed);
		if ('error' in detected) {
			return fail(422, { action: 'addSource' as const, message: detected.error, source: typed });
		}
		// A pasted allevents link opens the setup card prefilled, like the card's
		// Add button does: one surface for the city and the options.
		if (detected.kind === 'allevents') {
			redirect(303, `/sources?setup=all_events&link=${encodeURIComponent(typed)}`);
		}
		const result =
			detected.kind === 'feed'
				? await apiFetch<AddSubstackResponse>(event, '/v1/sources/feed', {
						method: 'POST',
						body: { url: typed }
					})
				: await apiFetch<AddSubstackResponse>(event, '/v1/sources/substack', {
							method: 'POST',
							body: starter
								? { handle_or_url: starter.feed_url, name: starter.name, verify: false }
								: { handle_or_url: typed }
						});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'addSource' as const,
				message: messageFor(result.code),
				source: typed
			});
		}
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
		const result = await apiFetch<null>(event, `/v1/sources/${encodeURIComponent(id)}`, {
			method: 'DELETE'
		});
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

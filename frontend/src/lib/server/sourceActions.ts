/**
 * The source manager's form actions, shared by every page that mounts
 * `SourceManager` (home and setup): add a source, fetch one now, remove one.
 *
 * A name from the starter catalog is followed by its feed; anything else is a
 * handle or a link, read by the kind chosen in From. "Fetch now" waits for the
 * worker (`POST /v1/sources/{id}/fetch`); "Remove" is a soft delete.
 */
import { fail, redirect, type RequestEvent } from '@sveltejs/kit';
import { findStarter, type SourceKind } from '../paper/sources';
import type { AddSubstackResponse, FetchNowResponse, StarterSource } from '../paper/types';
import { apiFetch, messageFor } from './api';

type ApiEvent = Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>;

export const sourceActions = {
	addSource: async (event: RequestEvent) => {
		const form = await event.request.formData();
		const kind: SourceKind = form.get('from') === 'feed' ? 'feed' : 'substack';
		const typed = String(form.get('source') ?? '').trim();

		// A name from the starter catalog is followed by its feed; anything else
		// is a handle or a link, read by the kind chosen in From.
		const catalog = await apiFetch<StarterSource[]>(event, '/v1/onboarding/catalog');
		const starter = catalog.ok ? findStarter(catalog.data, typed) : undefined;
		const result =
			kind === 'feed' && !starter
				? await apiFetch<AddSubstackResponse>(event, '/v1/sources/feed', {
						method: 'POST',
						body: { url: typed }
					})
				: await apiFetch<AddSubstackResponse>(event, '/v1/sources/substack', {
						method: 'POST',
						body: starter
							? { handle_or_url: starter.feed_url, name: starter.name }
							: { handle_or_url: typed }
					});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'addSource' as const,
				message: messageFor(result.code),
				from: kind,
				source: typed
			});
		}
		return {
			action: 'addSource' as const,
			added: result.data.name,
			created: result.data.created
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

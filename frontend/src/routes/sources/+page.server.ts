/**
 * Home: the signed-in user's paper controls.
 *
 * - The source manager: add a source (a starter name, a Substack handle or a feed
 *   link), see each source's status, fetch one now, remove one. Those actions
 *   are shared with setup (`lib/server/sourceActions.ts`).
 * - "Generate my paper": `POST /v1/profiles/{id}/editions` (TASK-DK0003)
 *   queues a compose and answers with a job id. The page then reloads itself
 *   (meta refresh, so it works without JavaScript) until `GET /v1/jobs/{id}`
 *   is finished, and shows the newest edition from the edition list.
 * - Source settings (`?settings=<id>`): the card is rendered over this page and
 *   saved by the `save` action, so there is no separate settings route.
 *
 * Rendering the edition itself belongs to the reading story.
 */
import { fail, isRedirect, redirect, type RequestEvent } from '@sveltejs/kit';
import { apiFetch, messageFor, postAuth } from '../../lib/server/api';
import {
	editionRows,
	type GenerateResponse,
	type JobStatus,
	type Paper,
	type PaperOverview,
	type Source,
	type PluginOut,
	type StarterSource
} from '../../lib/paper/types';
import {
	directUpdateFromForm,
	formFields,
	updateFromForm,
	type SourceSettings
} from '../../lib/settings/schemaForm';
import type { FieldError } from '../../lib/settings/validate';
import { sourceActions } from '../../lib/server/sourceActions';
import { readerPath } from '../../lib/paper/routes';
import { sceneFor } from '../../lib/onboarding/work';
import type { Actions, PageServerLoad } from '../home/$types';

type ApiEvent = Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>;

/** Every channel named on any source, once, sorted by name (case-folded). */
function channelVocabulary(sources: Source[]): string[] {
	const seen = new Map<string, string>();
	for (const source of sources) {
		for (const channel of source.channels ?? []) {
			const key = channel.toLowerCase();
			if (!seen.has(key)) seen.set(key, channel);
		}
	}
	return [...seen.values()].sort((a, b) => a.localeCompare(b));
}

/**
 * A channel list from a form field. The card sends JSON (the chips are client
 * state); a no-JavaScript post may send one name per repeated field instead.
 */
function channelsFrom(form: FormData): string[] | null {
	const raw = form.get('channels');
	if (typeof raw === 'string') {
		try {
			const parsed: unknown = JSON.parse(raw);
			if (Array.isArray(parsed)) return parsed.filter((one): one is string => typeof one === 'string');
		} catch {
			return null;
		}
		return null;
	}
	const repeated = form.getAll('channels').map(String);
	return repeated.length ? repeated : null;
}

/** The user's default paper, or a redirect to /login when the session is gone. */
async function defaultPaper(event: ApiEvent): Promise<Paper> {
	const paper = await apiFetch<Paper>(event, '/v1/profiles/default');
	if (!paper.ok) {
		if (paper.status === 401) redirect(303, '/login');
		throw new Error(`default paper: ${paper.code ?? paper.status}`);
	}
	return paper.data;
}

/** The paper, its sources, the compose job and the newest edition. */
async function loadPaperOverview(event: ApiEvent): Promise<PaperOverview> {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');

	let paper: Paper;
	try {
		paper = await defaultPaper(event);
	} catch (e) {
		// defaultPaper redirects to /login on 401; that redirect must win.
		if (isRedirect(e)) throw e;
		return {
			paper: null,
			sources: [],
			channels: [],
			catalog: [],
			plugins: [],
			job: null,
			latest: null,
			error: messageFor('unavailable')
		};
	}

	// `?build=` is the pour: only the Generate button mints it, and it is what
	// makes this page's data carry a scene. Plain `?job=` stays a quiet,
	// bookmarkable job indicator.
	const jobId = event.url.searchParams.get('build') ?? event.url.searchParams.get('job');
	const [sources, catalog, plugins, job, editions] = await Promise.all([
		apiFetch<Source[]>(event, `/v1/profiles/${paper.id}/sources`),
		apiFetch<StarterSource[]>(event, '/v1/onboarding/catalog'),
		apiFetch<PluginOut[]>(event, '/v1/plugins'),
		jobId && /^[\w-]{1,64}$/.test(jobId)
			? apiFetch<JobStatus>(event, `/v1/jobs/${jobId}`)
			: Promise.resolve(null),
		apiFetch<unknown>(event, `/v1/profiles/${paper.id}/editions`)
	]);

	const latest = editions.ok ? (editionRows(editions.data)[0] ?? null) : null;
	const building = event.url.searchParams.has('build');

	return {
		paper,
		sources: sources.ok ? sources.data : [],
		// The channels the reader has named so far: the suggestions for the next
		// one. A channel is a tag on a source; a section routes by it.
		channels: channelVocabulary(sources.ok ? sources.data : []),
		// Suggestions are a convenience: without them the field still takes a link.
		catalog: catalog.ok ? catalog.data : [],
		// The setup card opens on one; like the catalog, it is a convenience.
		plugins: plugins.ok ? plugins.data : [],
		job: job?.ok ? job.data : null,
		latest,
		error: null,
		// The same scene as setup: it pours while the worker runs, then opens the
		// edition it built. Data, not a client flag, so it is server-rendered.
		reveal: building && job?.ok
			? sceneFor(job.data.status, sources.ok ? sources.data : null, latest ? readerPath(paper.id, latest.number) : null)
			: null
	};
}

export const load: PageServerLoad = async (event) => {
	const overview = await loadPaperOverview(event);
	// `?settings=<id>` opens the settings card over the paper, so that URL is a
	// real page: a reload or a link renders the card server-side, and without
	// JavaScript the form below still posts and validates.
	const requested = event.url.searchParams.get('settings');
	if (!requested) {
		// `?setup=<plugin_id>` opens the setup card (create mode): the plugin is
		// read from the catalog the worker wrote, with the same tolerance as the
		// suggestions — without it the link field still works.
		const setupId = event.url.searchParams.get('setup');
		if (!setupId) return { ...overview, openSettings: null, settingsError: null, openSetup: null, setupLink: null };
		const plugin = overview.plugins.find((entry) => entry.id === setupId);
		if (!plugin) {
			return {
				...overview,
				openSettings: null,
				settingsError: null,
				openSetup: null,
				setupLink: event.url.searchParams.get('link') ?? ''
			};
		}
		return {
			...overview,
			openSettings: null,
			settingsError: null,
			openSetup: plugin,
			setupLink: event.url.searchParams.get('link') ?? ''
		};
	}

	const result = await apiFetch<SourceSettings>(
		event,
		`/v1/sources/${encodeURIComponent(requested)}/settings`
	);
	if (!result.ok) {
		if (result.status === 401) redirect(303, '/login');
		return { ...overview, openSettings: null, settingsError: messageFor(result.code) };
	}
	return { ...overview, openSettings: result.data, settingsError: null, openSetup: null, setupLink: null };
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
		// A JavaScript save carries the whole non-secret config (config_json) and
		// the secrets typed or cleared — PUT straight, no read. The backend's
		// apply_update is the validation boundary either way. A no-JS form view
		// sends unchanged JSON, so its JSON-only fields still merge against the
		// server-stored config and keep the read-merge path.
		let update = directUpdateFromForm(form);
		if (update === null) {
			const current = await apiFetch<SourceSettings>(event, path);
			if (!current.ok) {
				if (current.status === 401) redirect(303, '/login');
				return fail(current.status >= 500 ? 502 : current.status, {
					action: 'save' as const,
					message: messageFor(current.code),
					errors: [] as FieldError[]
				});
			}
			update = updateFromForm(
				formFields(current.data.config_schema),
				current.data.config,
				form
			);
		}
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
		// The channels the reader set on the card. A channel is a tag; the
		// section picker reads the same word (TASK-DK0102). The config saved
		// already, so a refusal here must say so rather than look like a no-op.
		const channels = channelsFrom(form);
		if (channels === null) {
			return { action: 'save' as const, saved: true as const, settings: result.data };
		}
		const tags = await apiFetch<{ channels: string[] }>(
			event,
			`/v1/sources/${encodeURIComponent(sourceId)}/tags`,
			{ method: 'PUT', body: { tags: channels } }
		);
		if (!tags.ok) {
			if (tags.status === 401) redirect(303, '/login');
			return fail(400, {
				action: 'save' as const,
				message: `Settings saved, but the channels did not save: ${messageFor(tags.code)}`,
				errors: [] as FieldError[]
			});
		}
		return {
			action: 'save' as const,
			saved: true as const,
			settings: { ...result.data, channels: tags.data.channels }
		};
	},

	/**
	 * One channel across many sources (TASK-DK0102). At thousands of sources
	 * the per-source route is unusable, so this is the scale path: select the
	 * sources, name the channel once, one request.
	 */
	channels: async (event) => {
		const form = await event.request.formData();
		const ids = form.getAll('source_ids').map(String).filter(Boolean);
		const channel = String(form.get('channel') ?? '').trim();
		const remove = String(form.get('op') ?? 'add') === 'remove';
		if (!ids.length) {
			return fail(400, {
				action: 'channels' as const,
				message: 'Choose at least one source first.'
			});
		}
		if (!channel) {
			return fail(400, { action: 'channels' as const, message: 'Name a channel first.' });
		}
		const result = await apiFetch<{ updated: number }>(event, '/v1/sources/tags', {
			method: 'PUT',
			body: remove ? { source_ids: ids, remove: [channel] } : { source_ids: ids, add: [channel] }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'channels' as const,
				message: messageFor(result.code)
			});
		}
		const count = result.data.updated;
		return {
			action: 'channels' as const,
			saved: true as const,
			message: remove
				? `Removed "${channel}" from ${count} ${count === 1 ? 'source' : 'sources'}.`
				: `Added "${channel}" to ${count} ${count === 1 ? 'source' : 'sources'}.`
		};
	},

	...sourceActions,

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
		// `build` asks the page for the pour; `job` alone only marks a job in flight.
		redirect(303, `/sources?build=${encodeURIComponent(String(result.data.job_id))}`);
	},

	logout: async (event) => {
		// The API revokes the session and answers with a cookie that clears it.
		await postAuth(event, '/v1/logout', null);
		// Drop it here too, so an unreachable API does not leave the user looking signed in.
		event.cookies.delete('tdt_session', { path: '/' });
		redirect(303, '/login');
	}
};

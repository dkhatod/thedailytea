/**
 * Home: the signed-in user's paper controls.
 *
 * - The source manager: add a source (a Substack, or any feed link, by name from
 *   the starter catalog or pasted), see each source's status and last
 *   successful fetch, "Fetch now" (`POST /v1/sources/{id}/fetch`, which waits
 *   for the worker) and "Remove" (`DELETE /v1/sources/{id}`).
 * - "Generate my paper": `POST /v1/profiles/{id}/editions` (TASK-DK0003)
 *   queues a compose and answers with a job id. The page then reloads itself
 *   (meta refresh, so it works without JavaScript) until `GET /v1/jobs/{id}`
 *   is finished, and shows the newest edition from the edition list.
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
	type Source,
	type StarterSource
} from '../../lib/paper/types';
import { sourceActions } from '../../lib/server/sourceActions';
import type { Actions, PageServerLoad } from './$types';

type ApiEvent = Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>;

async function defaultPaper(event: ApiEvent): Promise<Paper> {
	const paper = await apiFetch<Paper>(event, '/v1/profiles/default');
	if (!paper.ok) {
		if (paper.status === 401) redirect(303, '/login');
		throw new Error(`default paper: ${paper.code ?? paper.status}`);
	}
	return paper.data;
}

export const load: PageServerLoad = async (event) => {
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
			catalog: [],
			job: null,
			latest: null,
			error: messageFor('unavailable')
		};
	}

	const jobId = event.url.searchParams.get('job');
	const [sources, catalog, job, editions] = await Promise.all([
		apiFetch<Source[]>(event, `/v1/profiles/${paper.id}/sources`),
		apiFetch<StarterSource[]>(event, '/v1/onboarding/catalog'),
		jobId && /^[\w-]{1,64}$/.test(jobId)
			? apiFetch<JobStatus>(event, `/v1/jobs/${jobId}`)
			: Promise.resolve(null),
		apiFetch<unknown>(event, `/v1/profiles/${paper.id}/editions`)
	]);

	return {
		paper,
		sources: sources.ok ? sources.data : [],
		// Suggestions are a convenience: without them the field still takes a link.
		catalog: catalog.ok ? catalog.data : [],
		job: job?.ok ? job.data : null,
		latest: editions.ok ? (editionRows(editions.data)[0] ?? null) : null,
		error: null
	};
};

export const actions: Actions = {
	...sourceActions,

	generate: async (event) => {
		const paper = await defaultPaper(event);
		const result = await apiFetch<GenerateResponse>(event, `/v1/profiles/${paper.id}/editions`, {
			method: 'POST'
		});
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

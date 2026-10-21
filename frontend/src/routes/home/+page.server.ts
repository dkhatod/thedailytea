/**
 * Home: the signed-in user's paper controls.
 *
 * - "Add a Substack" (`POST /v1/sources/substack`) and the source list.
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
	type AddSubstackResponse,
	type GenerateResponse,
	type JobStatus,
	type Paper,
	type Source
} from '../../lib/paper/types';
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
		return { paper: null, sources: [], job: null, latest: null, error: messageFor('unavailable') };
	}

	const jobId = event.url.searchParams.get('job');
	const [sources, job, editions] = await Promise.all([
		apiFetch<Source[]>(event, `/v1/profiles/${paper.id}/sources`),
		jobId && /^[\w-]{1,64}$/.test(jobId)
			? apiFetch<JobStatus>(event, `/v1/jobs/${jobId}`)
			: Promise.resolve(null),
		apiFetch<unknown>(event, `/v1/profiles/${paper.id}/editions`)
	]);

	return {
		paper,
		sources: sources.ok ? sources.data : [],
		job: job?.ok ? job.data : null,
		latest: editions.ok ? (editionRows(editions.data)[0] ?? null) : null,
		error: null
	};
};

export const actions: Actions = {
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

	updateExtraction: async (event) => {
		const form = await event.request.formData();
		const sourceId = String(form.get('source_id') ?? '');
		// A checkbox's value is present only when checked, so absence means false.
		const result = await apiFetch(event, `/v1/sources/${sourceId}/extraction`, {
			method: 'PATCH',
			body: {
				full_text: form.has('full_text'),
				include_images: form.has('include_images')
			}
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'updateExtraction' as const,
				message: messageFor(result.code),
				sourceId
			});
		}
		return { action: 'updateExtraction' as const, sourceId };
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

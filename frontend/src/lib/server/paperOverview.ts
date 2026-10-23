/**
 * The signed-in user's paper overview: the home page content.
 *
 * `loadPaperOverview` is the home route's load. It lives here so the shape is
 * defined once, next to `defaultPaper`, which the home actions also use.
 */
import { isRedirect, redirect, type RequestEvent } from '@sveltejs/kit';
import { apiFetch, messageFor } from './api';
import {
	editionRows,
	type EditionSummary,
	type JobStatus,
	type Paper,
	type Source
} from '../paper/types';

type ApiEvent = Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>;

export type PaperOverview = {
	paper: Paper | null;
	sources: Source[];
	job: JobStatus | null;
	latest: EditionSummary | null;
	error: string | null;
};

/** The user's default paper, or a redirect to /login when the session is gone. */
export async function defaultPaper(event: ApiEvent): Promise<Paper> {
	const paper = await apiFetch<Paper>(event, '/v1/profiles/default');
	if (!paper.ok) {
		if (paper.status === 401) redirect(303, '/login');
		throw new Error(`default paper: ${paper.code ?? paper.status}`);
	}
	return paper.data;
}

export async function loadPaperOverview(event: ApiEvent): Promise<PaperOverview> {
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
}

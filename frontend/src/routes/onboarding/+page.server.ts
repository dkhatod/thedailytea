/**
 * Setup: the default paper, already made, with its starter sources followed.
 * The user adds or removes sources as they please (the shared source manager),
 * then builds the first edition. `GET /v1/onboarding/paper` prepares the paper
 * and is safe to open again; `POST /v1/onboarding` builds the edition.
 */
import { fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import { sourceActions } from '../../lib/server/sourceActions';
import { markDeliveryPending } from '../../lib/server/delivery';
import { readerPath } from '../../lib/paper/routes';
import { sceneFor } from '../../lib/onboarding/work';
import type { JobStatus, PluginOut, Source, StarterSource } from '../../lib/paper/types';
import type { Actions, PageServerLoad } from './$types';

interface SetupPaper {
	paper_id: string;
	name: string;
}

interface OnboardingCreated {
	paper_id: string;
	job_id: number;
}

interface EditionList {
	items?: Array<{ id: string; number: number }>;
}

const PROFILE_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/** The page's data when there is no paper to show (an error, or progress). */
const NO_PAPER = {
	sources: [] as Source[],
	catalog: [] as StarterSource[],
	plugins: [] as PluginOut[],
	paper: null,
	openSetup: null as PluginOut | null,
	setupLink: null as string | null
};

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');

	const profileId = event.url.searchParams.get('profile');
	const jobId = event.url.searchParams.get('job');
	if (!profileId && !jobId) {
		const paper = await apiFetch<SetupPaper>(event, '/v1/onboarding/paper');
		if (!paper.ok) {
			if (paper.status === 401) redirect(303, '/login');
			return { stage: 'error' as const, message: messageFor(paper.code), ...NO_PAPER };
		}
		const [sources, catalog, plugins] = await Promise.all([
			apiFetch<Source[]>(event, `/v1/papers/${paper.data.paper_id}/sources`),
			apiFetch<StarterSource[]>(event, '/v1/onboarding/catalog'),
			apiFetch<PluginOut[]>(event, '/v1/plugins')
		]);
		if (!sources.ok) {
			if (sources.status === 401) redirect(303, '/login');
			return { stage: 'error' as const, message: messageFor(sources.code), ...NO_PAPER };
		}
		const loadedPlugins = plugins.ok ? plugins.data : [];
		const setupId = event.url.searchParams.get('setup');
		const setupPlugin = setupId ? loadedPlugins.find((entry) => entry.id === setupId) : undefined;
		return {
			stage: 'welcome' as const,
			paper: { id: paper.data.paper_id, name: paper.data.name },
			sources: sources.data,
			// Suggestions are a convenience: without them the field still takes a link.
			catalog: catalog.ok ? catalog.data : [],
			// The configured-plugin cards; without them the field still works.
			plugins: loadedPlugins,
			openSetup: setupPlugin ?? null,
			setupLink: setupPlugin ? (event.url.searchParams.get('link') ?? '') : null
		};
	}
	if (!profileId || !PROFILE_ID.test(profileId) || !jobId || !/^\d{1,12}$/.test(jobId)) {
		return {
			stage: 'error' as const,
			message: 'That first-paper request is not valid.',
			...NO_PAPER
		};
	}

	const [job, editions] = await Promise.all([
		apiFetch<JobStatus>(event, `/v1/jobs/${jobId}`),
		apiFetch<EditionList>(event, `/v1/papers/${profileId}/editions`)
	]);
	if (!job.ok) {
		if (job.status === 401) redirect(303, '/login');
		return { stage: 'error' as const, message: messageFor(job.code), ...NO_PAPER };
	}
	if (!editions.ok) {
		if (editions.status === 401) redirect(303, '/login');
		return { stage: 'error' as const, message: messageFor(editions.code), ...NO_PAPER };
	}

	const latest = editions.data.items?.[0];
	if (job.data.status === 'succeeded') {
		if (latest) {
			// The paper is built. The preparing scene (root layout) is rendered from
			// this data, so the first paint after the build is already the scene; it
			// holds, then lifts into the reader. Without JavaScript the same payload
			// is a still, ready sheet with a working link.
			markDeliveryPending(event);
			const target = readerPath(profileId, latest.number);
			return {
				stage: 'ready' as const,
				sources: [],
				openSetup: null,
				setupLink: null,
				profileId,
				jobId,
				job: job.data,
				readerPath: target,
				reveal: sceneFor('succeeded', [], target)
			};
		}
		return {
			stage: 'error' as const,
			message:
				'The job finished, but the first edition could not be found. Open your paper and try again.',
			...NO_PAPER
		};
	}
	if (!['pending', 'running', 'failed', 'dead'].includes(job.data.status)) {
		return {
			stage: 'error' as const,
			message: 'The first-paper job has an unknown status.',
			...NO_PAPER
		};
	}
	if (!['pending', 'running'].includes(job.data.status)) {
		// A dead job is the retry page, not the scene.
		return {
			stage: 'progress' as const,
			...NO_PAPER,
			profileId,
			jobId,
			job: job.data
		};
	}

	// The pour follows the worker's own record: each source writes a run row as it
	// starts and finishes, and this list reports the latest one. Without it the
	// scene still runs, indeterminate rather than inventing counts.
	const sources = await apiFetch<Source[]>(event, `/v1/papers/${profileId}/sources`);

	return {
		stage: 'progress' as const,
		...NO_PAPER,
		profileId,
		jobId,
		job: job.data,
		reveal: sceneFor(job.data.status, sources.ok ? sources.data : null, null)
	};
};

export const actions: Actions = {
	...sourceActions,

	createPaper: async (event) => {
		const form = await event.request.formData();
		const selectedSources = form.getAll('selected_source').map(String);
		const selection = form.has('selection_present')
			? { shown: form.getAll('shown_source').map(String), selected: selectedSources }
			: undefined;
		const result = await apiFetch<OnboardingCreated>(event, '/v1/onboarding', {
			method: 'POST',
			body: { skip_setup: true, ...(selection ? { selection } : {}) }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'createPaper' as const,
				message: messageFor(result.code),
				selectedSources: selection ? selectedSources : undefined
			});
		}
		redirect(
			303,
			`/onboarding?profile=${encodeURIComponent(result.data.paper_id)}&job=${encodeURIComponent(String(result.data.job_id))}`
		);
	}
};

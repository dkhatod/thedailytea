/**
 * Setup (issue 109): three short steps over the real paper, then the build.
 *
 * - `?step=sources`: the six starters as readable cards (keep or remove), plus
 *   adding your own (a pasted link, a plugin's setup card, Connect Spotify).
 * - `?step=delivery`: the days and time the paper arrives.
 * - `?step=review`: a summary, then "Make my paper".
 *
 * `GET /v1/onboarding/paper` prepares the paper (starters followed once) and is
 * safe to open again; `POST /v1/onboarding` builds the first edition, and is
 * also what "Skip setup" does. Every action here returns to its own step.
 */
import { fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import { sourceActions } from '../../lib/server/sourceActions';
import { markDeliveryPending } from '../../lib/server/delivery';
import { readerPath } from '../../lib/paper/routes';
import { sceneFor } from '../../lib/onboarding/work';
import { stepFrom, stepPath, stepPlace } from '../../lib/onboarding/steps';
import { connectionActions } from '../../lib/server/connectionActions';
import { noticeFromQuery } from '../../lib/paper/connections';
import { parseScheduleForm, type PaperSchedule } from '../../lib/paper/schedule';
import type {
	Connection,
	PluginOut,
	ProviderStatus,
	Source,
	StarterSource
} from '../../lib/paper/types';
import type { Actions, PageServerLoad } from './$types';

interface SetupPaper {
	profile_id: string;
	name: string;
}

interface OnboardingCreated {
	profile_id: string;
	job_id: number;
}

interface JobStatus {
	status: string;
	error: string | null;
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
	paper: null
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
		const id = paper.data.profile_id;
		const step = stepFrom(event.url.searchParams.get('step'));
		const [sources, schedule, catalog, plugins, providers, connections] = await Promise.all([
			apiFetch<Source[]>(event, `/v1/profiles/${id}/sources`),
			apiFetch<PaperSchedule>(event, `/v1/profiles/${id}/schedule`),
			apiFetch<StarterSource[]>(event, '/v1/onboarding/catalog'),
			apiFetch<PluginOut[]>(event, '/v1/plugins'),
			apiFetch<ProviderStatus[]>(event, '/v1/connections/providers'),
			apiFetch<Connection[]>(event, '/v1/connections')
		]);
		if (!sources.ok) {
			if (sources.status === 401) redirect(303, '/login');
			return { stage: 'error' as const, message: messageFor(sources.code), ...NO_PAPER };
		}
		const loadedPlugins = plugins.ok ? plugins.data : [];
		// A pasted YouTube, Google News, AllEvents or AniList link (or an Add on a
		// platform) opens that plugin's setup card here, inside the step.
		const setupId = step === 'sources' ? event.url.searchParams.get('setup') : null;
		return {
			stage: 'welcome' as const,
			step,
			place: stepPlace(step),
			paper: { id, name: paper.data.name },
			sources: sources.data,
			// The schedule is shown on two steps; without it the review says less.
			schedule: schedule.ok ? schedule.data : null,
			// Suggestions are a convenience: without them the field still takes a link.
			catalog: catalog.ok ? catalog.data : [],
			// The configured-plugin cards; without them the field still works.
			plugins: loadedPlugins,
			// Connect Spotify sits in the sources step; null means "could not be read".
			providers: providers.ok ? providers.data : null,
			connections: connections.ok ? connections.data : null,
			notice: noticeFromQuery(event.url.searchParams),
			setupPlugin: setupId ? (loadedPlugins.find((plugin) => plugin.id === setupId) ?? null) : null,
			setupLink: event.url.searchParams.get('link') ?? ''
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
		apiFetch<EditionList>(event, `/v1/profiles/${profileId}/editions`)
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
	const sources = await apiFetch<Source[]>(event, `/v1/profiles/${profileId}/sources`);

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
	...connectionActions,

	/** The delivery step: the days and time, saved on the paper, then the review. */
	saveDelivery: async (event) => {
		const form = await event.request.formData();
		const profileId = String(form.get('profile_id') ?? '');
		if (!PROFILE_ID.test(profileId)) {
			return fail(400, { action: 'saveDelivery' as const, message: 'That paper is not valid.' });
		}
		const schedule = parseScheduleForm(form);
		if (!schedule.ok) {
			return fail(400, { action: 'saveDelivery' as const, message: schedule.message });
		}
		const saved = await apiFetch<PaperSchedule>(event, `/v1/profiles/${profileId}/schedule`, {
			method: 'PUT',
			body: { days: schedule.days, time: schedule.time }
		});
		if (!saved.ok) {
			if (saved.status === 401) redirect(303, '/login');
			return fail(saved.status >= 500 ? 502 : saved.status, {
				action: 'saveDelivery' as const,
				message: messageFor(saved.code)
			});
		}
		redirect(303, stepPath('review'));
	},

	createPaper: async (event) => {
		const result = await apiFetch<OnboardingCreated>(event, '/v1/onboarding', {
			method: 'POST',
			body: { skip_setup: true }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'createPaper' as const,
				message: messageFor(result.code)
			});
		}
		redirect(
			303,
			`/onboarding?profile=${encodeURIComponent(result.data.profile_id)}&job=${encodeURIComponent(String(result.data.job_id))}`
		);
	}
};

import { fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';

import { markDeliveryPending } from '../../lib/server/delivery';
import { readerPath } from '../../lib/paper/routes';

import type { Actions, PageServerLoad } from './$types';

interface StarterSource {
	alias: string;
	name: string;
	genre: string;
	feed_url: string;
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

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');

	const profileId = event.url.searchParams.get('profile');
	const jobId = event.url.searchParams.get('job');
	if (!profileId && !jobId) {
		const catalog = await apiFetch<StarterSource[]>(event, '/v1/onboarding/catalog');
		if (!catalog.ok) {
			if (catalog.status === 401) redirect(303, '/login');
			return { stage: 'error' as const, message: messageFor(catalog.code), sources: [] };
		}
		return {
			stage: event.url.searchParams.get('confirm') === 'skip' ? ('confirm' as const) : ('welcome' as const),
			sources: catalog.data
		};
	}
	if (!profileId || !PROFILE_ID.test(profileId) || !jobId || !/^\d{1,12}$/.test(jobId)) {
		return { stage: 'error' as const, message: 'That first-paper request is not valid.', sources: [] };
	}

	const [job, editions] = await Promise.all([
		apiFetch<JobStatus>(event, `/v1/jobs/${jobId}`),
		apiFetch<EditionList>(event, `/v1/profiles/${profileId}/editions`)
	]);
	if (!job.ok) {
		if (job.status === 401) redirect(303, '/login');
		return { stage: 'error' as const, message: messageFor(job.code), sources: [] };
	}
	if (!editions.ok) {
		if (editions.status === 401) redirect(303, '/login');
		return { stage: 'error' as const, message: messageFor(editions.code), sources: [] };
	}

	const latest = editions.data.items?.[0];
	if (job.data.status === 'succeeded') {
		if (latest) {
			// The paper is built. The client reveals it (the preparing scene
			// lifts into the reader); without JavaScript the same payload
			// renders a static ready page with the link.
			markDeliveryPending(event);
			return {
				stage: 'ready' as const,
				sources: [],
				profileId,
				jobId,
				job: job.data,
				readerPath: readerPath(profileId, latest.number)
			};
		}
		return {
			stage: 'error' as const,
			message: 'The job finished, but the first edition could not be found. Open your paper and try again.',
			sources: []
		};
	}
	if (!['pending', 'running', 'failed', 'dead'].includes(job.data.status)) {
		return { stage: 'error' as const, message: 'The first-paper job has an unknown status.', sources: [] };
	}

	return {
		stage: 'progress' as const,
		sources: [],
		profileId,
		jobId,
		job: job.data
	};
};

export const actions: Actions = {
	skipSetup: async (event) => {
		const result = await apiFetch<OnboardingCreated>(event, '/v1/onboarding', {
			method: 'POST',
			body: { skip_setup: true }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			return fail(result.status >= 500 ? 502 : result.status, {
				message: messageFor(result.code)
			});
		}
		redirect(
			303,
			`/onboarding?profile=${encodeURIComponent(result.data.profile_id)}&job=${encodeURIComponent(String(result.data.job_id))}`
		);
	}
};

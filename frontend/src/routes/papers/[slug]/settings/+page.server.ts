/**
 * Paper settings: the schedule (TASK-U0003; docs/composition.md §7) and the
 * layout (ADR-0038; TASK-DK0098).
 *
 * The schedule form posts its own fields. The layout form posts only the
 * controls the reader has; `applyLayoutForm` merges them into the stored
 * layout, so a setting this slice does not offer is carried through. The
 * backend validator is the authority; a refusal names the field that is wrong.
 */
import { error, fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../lib/server/api';
import { parseScheduleForm, type PaperSchedule } from '../../../../lib/paper/schedule';
import { applyLayoutForm, describeLayoutFault, type Layout } from '../../../../lib/paper/layout';
import type { Actions, PageServerLoad } from './$types';

export interface PaperLayout {
	layout: Layout;
	presets: Record<string, Layout>;
}

export interface SourceChoice {
	id: string;
	alias: string;
	name: string;
	tags: string[];
	/** The channels the reader named for this source; a section routes by one. */
	channels: string[];
}

function schedulePath(slug: string): string {
	return `/v1/profiles/${encodeURIComponent(slug)}/schedule`;
}

function layoutPath(slug: string): string {
	return `/v1/profiles/${encodeURIComponent(slug)}/layout`;
}

function sourcesPath(slug: string): string {
	return `/v1/profiles/${encodeURIComponent(slug)}/sources`;
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const [schedule, paper, sources] = await Promise.all([
		apiFetch<PaperSchedule>(event, schedulePath(event.params.slug)),
		apiFetch<PaperLayout>(event, layoutPath(event.params.slug)),
		apiFetch<SourceChoice[]>(event, sourcesPath(event.params.slug))
	]);
	for (const result of [schedule, paper, sources]) {
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404 || result.status === 422) error(404, 'Paper not found');
			error(502, messageFor(result.code));
		}
	}
	if (!schedule.ok || !paper.ok || !sources.ok) error(502, 'Something went wrong.');
	return {
		slug: event.params.slug,
		schedule: schedule.data,
		layout: paper.data.layout,
		presets: paper.data.presets,
		sources: sources.data.map(({ id, alias, name, tags, channels }) => ({
			id,
			alias,
			name,
			tags,
			channels
		}))
	};
};

export const actions: Actions = {
	schedule: async (event) => {
		const parsed = parseScheduleForm(await event.request.formData());
		if (!parsed.ok) return fail(400, { action: 'schedule' as const, message: parsed.message });
		const result = await apiFetch<PaperSchedule>(event, schedulePath(event.params.slug), {
			method: 'PUT',
			body: { days: parsed.days, time: parsed.time }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) error(404, 'Paper not found');
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'schedule' as const,
				message: messageFor(result.code)
			});
		}
		return { saved: 'schedule' as const };
	},

	layout: async (event) => {
		// The stored layout is the merge base, so read it from the API rather
		// than trusting the form with a copy of it.
		const current = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug));
		if (!current.ok) {
			if (current.status === 401) redirect(303, '/login');
			if (current.status === 404) error(404, 'Paper not found');
			return fail(502, { action: 'layout' as const, message: messageFor(current.code) });
		}
		const parsed = applyLayoutForm(
			current.data.layout,
			current.data.presets,
			await event.request.formData()
		);
		if (!parsed.ok) return fail(400, { action: 'layout' as const, message: parsed.message });
		return save(event, parsed.layout);
	},

	reset: async (event) => {
		const current = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug));
		if (!current.ok) {
			if (current.status === 401) redirect(303, '/login');
			if (current.status === 404) error(404, 'Paper not found');
			return fail(502, { action: 'layout' as const, message: messageFor(current.code) });
		}
		const preset = current.data.presets.front_page;
		if (!preset) {
			return fail(502, { action: 'layout' as const, message: 'The paper preset is not available.' });
		}
		return save(event, preset);
	}
};

async function save(
	event: Parameters<Actions['layout']>[0],
	layout: Layout
): Promise<{ saved: 'layout' } | ReturnType<typeof fail>> {
	const result = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug), {
		method: 'PUT',
		body: { layout }
	});
	if (!result.ok) {
		if (result.status === 401) redirect(303, '/login');
		if (result.status === 404) error(404, 'Paper not found');
		// A schema the backend refuses names the field; the form shows it.
		const fault = result.errors?.[0];
		return fail(result.status >= 500 ? 502 : result.status, {
			action: 'layout' as const,
			message: fault ? describeLayoutFault(fault) : messageFor(result.code)
		});
	}
	return { saved: 'layout' };
}

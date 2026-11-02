/**
 * Paper settings: the schedule (TASK-U0003; docs/composition.md §7) and the
 * layout (ADR-0038; TASK-DK0098), saved as one draft (TASK-DK0108).
 *
 * The page posts one form, so `save` writes the schedule and then the layout.
 * It validates the layout against the stored copy *before* writing anything,
 * so a refused field leaves both untouched; the only partial save is a backend
 * refusal at the last write, which the message names. `applyLayoutForm` merges
 * the posted controls into the stored layout, so a setting this slice does not
 * offer is carried through.
 */
import { error, fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../lib/server/api';
import { parseScheduleForm, type PaperSchedule } from '../../../../lib/paper/schedule';
import { applyLayoutForm, describeLayoutFault, type Layout } from '../../../../lib/paper/layout';
import type { Paper } from '../../../../lib/paper/types';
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
	const [schedule, paper, sources, profile] = await Promise.all([
		apiFetch<PaperSchedule>(event, schedulePath(event.params.slug)),
		apiFetch<PaperLayout>(event, layoutPath(event.params.slug)),
		apiFetch<SourceChoice[]>(event, sourcesPath(event.params.slug)),
		// The surface names its paper (ADR-0043 §1). A missing name is not a
		// reason to fail the page, so this read is allowed to come back empty.
		apiFetch<Paper>(event, '/v1/profiles/default')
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
		paperName: profile.ok && profile.data.name ? profile.data.name : 'Your paper',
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
	save: async (event) => {
		const formData = await event.request.formData();

		// 1. Read the stored paper. It is the merge base, so the API is the
		//    source rather than a copy the form carries.
		const current = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug));
		if (!current.ok) {
			if (current.status === 401) redirect(303, '/login');
			if (current.status === 404) error(404, 'Paper not found');
			return fail(502, { action: 'save' as const, message: messageFor(current.code) });
		}

		// 2. Validate both halves before either is written.
		const parsed = applyLayoutForm(current.data.layout, current.data.presets, formData);
		if (!parsed.ok) return fail(400, { action: 'save' as const, message: parsed.message });
		const schedule = parseScheduleForm(formData);
		if (!schedule.ok) return fail(400, { action: 'save' as const, message: schedule.message });

		// 3. Write the layout, then the schedule. The layout is where a fault
		//    lives, so writing it first means a refusal leaves both untouched;
		//    the only partial save is a backend failure on the schedule, and the
		//    message says which half went through.
		const written = await writeLayout(event, parsed.layout);
		if (!written.ok) {
			return fail(written.status, {
				action: 'save' as const,
				message: written.message
			});
		}

		const timed = await apiFetch<PaperSchedule>(event, schedulePath(event.params.slug), {
			method: 'PUT',
			body: { days: schedule.days, time: schedule.time }
		});
		if (!timed.ok) {
			if (timed.status === 401) redirect(303, '/login');
			if (timed.status === 404) error(404, 'Paper not found');
			return fail(timed.status >= 500 ? 502 : timed.status, {
				action: 'save' as const,
				message: `Layout saved. The schedule was not: ${messageFor(timed.code)}`
			});
		}
		return { saved: 'all' as const };
	},

	reset: async (event) => {
		const current = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug));
		if (!current.ok) {
			if (current.status === 401) redirect(303, '/login');
			if (current.status === 404) error(404, 'Paper not found');
			return fail(502, { action: 'save' as const, message: messageFor(current.code) });
		}
		const preset = current.data.presets.front_page;
		if (!preset) {
			return fail(502, { action: 'save' as const, message: 'The paper preset is not available.' });
		}
		const written = await writeLayout(event, preset);
		if (!written.ok) {
			return fail(written.status, {
				action: 'save' as const,
				message: `The layout was not reset: ${written.message}`
			});
		}
		return { saved: 'all' as const };
	}
};

/** Write a layout, and say why if the backend refuses it. */
async function writeLayout(
	event: Parameters<Actions['save']>[0],
	layout: Layout
): Promise<{ ok: true } | { ok: false; status: number; message: string }> {
	const result = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug), {
		method: 'PUT',
		body: { layout }
	});
	if (!result.ok) {
		if (result.status === 401) redirect(303, '/login');
		if (result.status === 404) error(404, 'Paper not found');
		// A schema the backend refuses names the field; the form shows it.
		const fault = result.errors?.[0];
		return {
			ok: false,
			status: result.status >= 500 ? 502 : result.status,
			message: fault ? describeLayoutFault(fault) : messageFor(result.code)
		};
	}
	return { ok: true };
}

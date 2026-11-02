/**
 * Paper settings, read and written once (ADR-0043; TASK-DK0104).
 *
 * The same paper is edited as a page and inside a dialog, so the read and the
 * two writes live here: a SvelteKit action cannot be enhanced from another
 * route, and a second copy of "validate both halves, write the layout, then the
 * schedule" is how a page and a dialog start disagreeing.
 *
 * A save answers with the paper it just wrote, so a container updates its own
 * snapshot instead of re-loading and hoping the two agree.
 */
import { error, redirect, type RequestEvent } from '@sveltejs/kit';
import { apiFetch, messageFor } from './api';
import { parseScheduleForm, type PaperSchedule } from '../paper/schedule';
import { applyLayoutForm, describeLayoutFault, type Layout } from '../paper/layout';
import type { Paper } from '../paper/types';
import type { PaperSettingsData, SourceChoice } from '../settings/data';

export interface PaperLayout {
	layout: Layout;
	presets: Record<string, Layout>;
}

/** What a save or a reset tells the surface. */
export type WriteResult =
	| { ok: true; layout: Layout; schedule: PaperSchedule }
	| { ok: false; status: number; message: string };

const schedulePath = (slug: string) => `/v1/profiles/${encodeURIComponent(slug)}/schedule`;
const layoutPath = (slug: string) => `/v1/profiles/${encodeURIComponent(slug)}/layout`;
const sourcesPath = (slug: string) => `/v1/profiles/${encodeURIComponent(slug)}/sources`;

/** Read the paper settings surface's data, or send the reader somewhere useful. */
export async function readPaperSettings(event: RequestEvent): Promise<PaperSettingsData> {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const [schedule, paper, sources, profile] = await Promise.all([
		apiFetch<PaperSchedule>(event, schedulePath(event.params.slug!)),
		apiFetch<PaperLayout>(event, layoutPath(event.params.slug!)),
		apiFetch<SourceChoice[]>(event, sourcesPath(event.params.slug!)),
		// The surface names its paper. A missing name is not a reason to fail the
		// page, so this read is allowed to come back empty.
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
		slug: event.params.slug!,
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
}

/**
 * Save the schedule and the layout as one draft.
 *
 * It validates both halves before writing either, then writes the layout (where
 * a fault lives) and the schedule. The only partial save is a backend failure on
 * the schedule, and the message says which half went through.
 */
export async function savePaperSettings(
	event: RequestEvent,
	formData: FormData
): Promise<WriteResult> {
	const current = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug!));
	if (!current.ok) {
		if (current.status === 401) redirect(303, '/login');
		if (current.status === 404) error(404, 'Paper not found');
		return { ok: false, status: 502, message: messageFor(current.code) };
	}

	const parsed = applyLayoutForm(current.data.layout, current.data.presets, formData);
	if (!parsed.ok) return { ok: false, status: 400, message: parsed.message };
	const schedule = parseScheduleForm(formData);
	if (!schedule.ok) return { ok: false, status: 400, message: schedule.message };

	const written = await writeLayout(event, parsed.layout);
	if (!written.ok) return written;

	const timed = await apiFetch<PaperSchedule>(event, schedulePath(event.params.slug!), {
		method: 'PUT',
		body: { days: schedule.days, time: schedule.time }
	});
	if (!timed.ok) {
		if (timed.status === 401) redirect(303, '/login');
		if (timed.status === 404) error(404, 'Paper not found');
		return {
			ok: false,
			status: timed.status >= 500 ? 502 : timed.status,
			message: `Layout saved. The schedule was not: ${messageFor(timed.code)}`
		};
	}
	return { ok: true, layout: parsed.layout, schedule: timed.data };
}

/** Replace the layout with the Front page preset. The schedule is untouched. */
export async function resetPaperLayout(event: RequestEvent): Promise<WriteResult> {
	const [current, schedule] = await Promise.all([
		apiFetch<PaperLayout>(event, layoutPath(event.params.slug!)),
		apiFetch<PaperSchedule>(event, schedulePath(event.params.slug!))
	]);
	for (const result of [current, schedule]) {
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) error(404, 'Paper not found');
			return { ok: false, status: 502, message: messageFor(result.code) };
		}
	}
	if (!current.ok || !schedule.ok) {
		return { ok: false, status: 502, message: 'Something went wrong.' };
	}
	const preset = current.data.presets.front_page;
	if (!preset) {
		return { ok: false, status: 502, message: 'The paper preset is not available.' };
	}
	const written = await writeLayout(event, preset);
	if (!written.ok) {
		return { ...written, message: `The layout was not reset: ${written.message}` };
	}
	return { ok: true, layout: preset, schedule: schedule.data };
}

/** Write a layout, and say why if the backend refuses it. */
async function writeLayout(
	event: RequestEvent,
	layout: Layout
): Promise<{ ok: true } | { ok: false; status: number; message: string }> {
	const result = await apiFetch<PaperLayout>(event, layoutPath(event.params.slug!), {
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

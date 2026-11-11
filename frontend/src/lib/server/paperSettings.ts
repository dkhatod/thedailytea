/**
 * Paper settings, read and written once (ADR-0043; TASK-DK0104).
 *
 * The same paper is edited as a page and inside a dialog, so the read and the
 * two writes live here: a SvelteKit action cannot be enhanced from another
 * route, and a second copy of "validate both halves, write the layout, then the
 * schedule" is how a page and a dialog start disagreeing.
 *
 * A save answers with the paper it just wrote, so a container updates its own
 * snapshot instead of re-loading and hoping the two agree. That answer is the
 * layout the API stored, which carries what each block prints at (`resolved`,
 * ADR-0076). The answer is display only: `composable` strips it before anything
 * is sent back, and the API refuses it, so it never reaches a stored paper.
 */
import { error, redirect, type RequestEvent } from '@sveltejs/kit';
import { apiFetch, messageFor } from './api';
import { parseScheduleForm, type PaperSchedule } from '../paper/schedule';
import { applyLayoutForm, composable, describeLayoutFault, type Layout } from '../paper/layout';
import type { Paper } from '../paper/types';
import type { DraftCoverage, PaperSettingsData, SearchPage, SourceChoice } from '../settings/data';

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
const settingsPath = (slug: string) => `/v1/profiles/${encodeURIComponent(slug)}/settings`;

/** Read the paper settings surface's data, or send the reader somewhere useful. */
export async function readPaperSettings(event: RequestEvent): Promise<PaperSettingsData> {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const path = settingsPath(event.params.slug!);
	const sourceQuery = event.url.searchParams.get('source_q') ?? '';
	const cursor = event.url.searchParams.get('source_cursor');
	const search = new URLSearchParams();
	if (sourceQuery) search.set('q', sourceQuery);
	if (cursor) search.set('cursor', cursor);
	const sourcePath = `${path}/sources${search.size ? `?${search}` : ''}`;
	const [schedule, paper, sources, tags, profile] = await Promise.all([
		apiFetch<PaperSchedule>(event, schedulePath(event.params.slug!)),
		apiFetch<PaperLayout>(event, layoutPath(event.params.slug!)),
		apiFetch<SearchPage<SourceChoice>>(event, sourcePath),
		apiFetch<SearchPage<string>>(event, `${path}/tags`),
		apiFetch<Paper>(event, '/v1/profiles/default')
	]);
	for (const result of [schedule, paper, sources, tags]) {
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404 || result.status === 422) error(404, 'Paper not found');
			error(502, messageFor(result.code));
		}
	}
	if (!schedule.ok || !paper.ok || !sources.ok || !tags.ok) error(502, 'Something went wrong.');
	const sections = paper.data.layout.sections ?? [];
	const aliases = [...new Set(sections.flatMap((section) => section.feed?.aliases ?? []))];
	const batches = Array.from({ length: Math.ceil(aliases.length / 100) }, (_, index) =>
		aliases.slice(index * 100, (index + 1) * 100)
	);
	const [coverage, ...lookups] = await Promise.all([
		apiFetch<DraftCoverage>(event, `${path}/coverage`, {
			method: 'POST', body: { sections: sections.map((section) => ({
				key: section.key, aliases: section.feed?.aliases ?? [], tags: section.feed?.tags ?? []
			})) }
		}),
		...batches.map((batch) => apiFetch<{ items: SourceChoice[] }>(event, `${path}/sources/lookup`, {
			method: 'POST', body: { aliases: batch }
		}))
	]);
	return {
		slug: event.params.slug!,
		paperName: profile.ok && profile.data.name ? profile.data.name : 'Your paper',
		schedule: schedule.data,
		layout: paper.data.layout,
		presets: paper.data.presets,
		sources: sources.data.items,
		sourceCursor: sources.data.next_cursor,
		sourceQuery,
		selectedSources: lookups.flatMap((result) => result.ok ? result.data.items : []),
		tags: tags.data.items,
		tagCursor: tags.data.next_cursor,
		coverage: coverage.ok ? coverage.data : null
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
	return { ok: true, layout: written.layout, schedule: timed.data };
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
	const written = await writeLayout(event, composable(preset));
	if (!written.ok) {
		return { ...written, message: `The layout was not reset: ${written.message}` };
	}
	return { ok: true, layout: written.layout, schedule: schedule.data };
}

/** Write a layout, and say why if the backend refuses it. */
async function writeLayout(
	event: RequestEvent,
	layout: Layout
): Promise<{ ok: true; layout: Layout } | { ok: false; status: number; message: string }> {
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
	return { ok: true, layout: result.data.layout };
}

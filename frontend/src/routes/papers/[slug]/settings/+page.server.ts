/**
 * The v5 paper settings route (ADR-0126).
 *
 * One loader reads the paper, its schedule, its Library page, its Memory counts
 * and the latest edition's number. One action writes the arrival and source
 * changes. The browser only ever sees this SvelteKit boundary; FastAPI stays
 * internal (docs/auth-and-api.md).
 */
import { error, fail, redirect, type RequestEvent } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../lib/server/api';
import type { Actions, PageServerLoad } from './$types';
import { parseScheduleForm, type PaperSchedule } from '../../../../lib/paper/schedule';
import { DESKS } from '../../../../lib/settingsV5/desks';
import { changesFrom } from '../../../../lib/settingsV5/form';
import type {
	LibraryPage, MemoryReport, PaperSettingsData, SourceChange, Treatment
} from '../../../../lib/settingsV5/types';

const profile = (event: RequestEvent) =>
	`/v1/profiles/${encodeURIComponent(event.params.slug ?? '')}`;

async function latestEdition(event: RequestEvent): Promise<number | null> {
	const result = await apiFetch<{ number: number }[]>(event, `${profile(event)}/editions?limit=1`);
	if (!result.ok || !result.data.length) return null;
	return result.data[0].number;
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const view = event.url.searchParams.get('view') === 'library' ? 'library' : 'paper';
	const q = event.url.searchParams.get('q') ?? '';
	const scope = event.url.searchParams.get('scope') === 'all' ? 'all' : 'paper';
	const afterName = event.url.searchParams.get('after_name') ?? '';
	const afterId = event.url.searchParams.get('after_id') ?? '';
	const search = new URLSearchParams({ limit: '100' });
	if (q) search.set('q', q);
	if (scope === 'all') search.set('all_sources', 'true');
	if (afterName) search.set('after_name', afterName);
	if (afterId) search.set('after_id', afterId);

	const [schedule, page, memory, paper] = await Promise.all([
		apiFetch<PaperSchedule>(event, `${profile(event)}/schedule`),
		apiFetch<LibraryPage>(event, `${profile(event)}/library/sources?${search}`),
		apiFetch<MemoryReport>(event, `${profile(event)}/memory`),
		apiFetch<{ id: string; name: string }>(event, '/v1/profiles/default')
	]);
	for (const result of [schedule, page, memory, paper]) {
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404 || result.status === 422) error(404, 'Paper not found');
			error(502, messageFor(result.code));
		}
	}
	if (!schedule.ok || !page.ok || !memory.ok || !paper.ok) error(502, 'Something went wrong.');

	const counts = new Map(page.data.summary.by_desk.map((row) => [row.key ?? '', row.count]));
	return {
		slug: event.params.slug!,
		paperName: paper.data.name || 'Your paper',
		days: schedule.data.days,
		time: schedule.data.time,
		timezone: schedule.data.timezone,
		sources: page.data.items,
		summary: page.data.summary,
		memory: memory.data,
		view,
		q,
		scope,
		desks: DESKS.map((desk) => ({ ...desk, sources: counts.get(desk.id) ?? 0 })),
		latest: await latestEdition(event),
		next_name: page.data.next_name,
		next_id: page.data.next_id
	};
};

export const actions: Actions = {
	save: async (event) => {
		const form = await event.request.formData();
		// The Library form carries source fields only. It must not rewrite arrival
		// with invented days, and a source change there must still be saveable.
		const hasArrival = form.has('day') || form.has('time');
		const schedule = hasArrival ? parseScheduleForm(form) : null;
		if (schedule && !schedule.ok) return fail(400, { message: schedule.message });
		const changes = changesFrom(form);
		const written: string[] = [];

		for (const [id, change] of Object.entries(changes)) {
			const source = `/v1/profiles/${encodeURIComponent(event.params.slug!)}/sources/${encodeURIComponent(id)}`;
			if (change.remove) {
				const result = await apiFetch(event, source, { method: 'DELETE' });
				if (!result.ok) {
					if (result.status === 401) redirect(303, '/login');
					if (result.status === 404) error(404, 'Paper not found');
					return fail(result.status >= 500 ? 502 : result.status, {
						message: `Saved ${written.length} source changes. One source could not be removed: ${messageFor(result.code)}`
					});
				}
				written.push(`${id}: removed from this paper`);
				continue;
			}
			const body: Record<string, string | null> = {};
			if (change.desk !== undefined) body.desk = change.desk;
			if (change.treatment !== undefined) {
				body.treatment = change.treatment === null ? null : change.treatment;
			}
			if (!Object.keys(body).length) continue;
			const result = await apiFetch(event, source, { method: 'PUT', body });
			if (!result.ok) {
				if (result.status === 401) redirect(303, '/login');
				if (result.status === 404) error(404, 'Paper not found');
				return fail(result.status >= 500 ? 502 : result.status, {
					message: `Saved ${written.length} source changes. One source could not be saved: ${messageFor(result.code)}`
				});
			}
			written.push(`${id}: updated`);
		}

		if (schedule && schedule.ok) {
			const timed = await apiFetch<PaperSchedule>(event, `${profile(event)}/schedule`, {
				method: 'PUT', body: { days: schedule.days, time: schedule.time }
			});
			if (!timed.ok) {
				if (timed.status === 401) redirect(303, '/login');
				if (timed.status === 404) error(404, 'Paper not found');
				return fail(timed.status >= 500 ? 502 : timed.status, {
					message: `Source changes saved. Arrival was not: ${messageFor(timed.code)}`
				});
			}
			written.push(`arrival: ${timed.data.days.join(',')} at ${timed.data.time}`);
		}
		return { saved: written };
	},

	forget: async (event) => {
		const result = await apiFetch(event, `${profile(event)}/memory`, { method: 'DELETE' });
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) error(404, 'Paper not found');
			return fail(result.status >= 500 ? 502 : result.status, {
				message: `The opens were not cleared: ${messageFor(result.code)}`
			});
		}
		return { saved: [`Memory: forgot this paper's opens`] };
	}
};

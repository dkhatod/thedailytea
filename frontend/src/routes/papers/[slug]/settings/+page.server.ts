import { load as loadSourceWorkspace, actions as sourceWorkspaceActions } from '../../../sources/+page.server';
import { sourceActions } from '../../../../lib/server/sourceActions';

import { error, fail, redirect, type RequestEvent } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../lib/server/api';
import type { Actions, PageServerLoad } from './$types';
import { parseScheduleForm, type PaperSchedule } from '../../../../lib/paper/schedule';
import { changesFrom } from '../../../../lib/settingsV5/form';
import { DESKS } from '../../../../lib/settingsV5/generated/styleRows';
import type { components } from '../../../../lib/api/generated/client';
import type {
	LibraryPage, MemoryReport, PaperSettingsData, SourceChange, Treatment
} from '../../../../lib/settingsV5/types';

type Schemas = components['schemas'];

const profile = (event: RequestEvent) =>
	`/v1/papers/${encodeURIComponent(event.params.slug ?? '')}`;

async function latestEdition(event: RequestEvent): Promise<number | null> {
	const result = await apiFetch<{ number: number }[]>(event, `${profile(event)}/editions?limit=1`);
	if (!result.ok || !result.data.length) return null;
	return result.data[0].number;
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const view = event.url.searchParams.get('view') === 'library' || event.url.searchParams.has('setup') || event.url.searchParams.has('settings') ? 'library' : 'paper';
	const q = event.url.searchParams.get('q') ?? '';
	const scope = event.url.searchParams.get('scope') === 'all' ? 'all' : 'paper';
	const [schedule, memory, paper, sections] = await Promise.all([
		apiFetch<PaperSchedule>(event, `${profile(event)}/schedule`),
		apiFetch<MemoryReport>(event, `${profile(event)}/memory`),
		apiFetch<{ id: string; name: string }>(event, profile(event)),
		apiFetch<Schemas['SectionsOut']>(event, `${profile(event)}/sections`)
	]);
	for (const result of [schedule, memory, paper, sections]) {
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404 || result.status === 422) error(404, 'Paper not found');
			error(502, messageFor(result.code));
		}
	}
	if (!schedule.ok || !memory.ok || !paper.ok || !sections.ok) error(502, 'Something went wrong.');

	const allItems: LibraryPage['items'] = [];
	let summary: LibraryPage['summary'] | null = null;
	let nextName: string | null = null;
	let nextId: string | null = null;
	const cursors = new Set<string>();
	const latestPromise = latestEdition(event);
	for (;;) {
		const search = new URLSearchParams({ limit: '100', all_sources: 'true' });
		if (nextName) search.set('after_name', nextName);
		if (nextId) search.set('after_id', nextId);
		const page = await apiFetch<LibraryPage>(event, `${profile(event)}/library/sources?${search}`);
		if (!page.ok) {
			if (page.status === 401) redirect(303, '/login');
			if (page.status === 404 || page.status === 422) error(404, 'Paper not found');
			error(502, messageFor(page.code));
		}
		if (!page.ok) error(502, 'Something went wrong.');
		summary ??= page.data.summary;
		allItems.push(...page.data.items);
		nextName = page.data.next_name;
		nextId = page.data.next_id;
		if (!nextName || !nextId) break;
		const cursor = `${nextName}\u0000${nextId}`;
		if (cursors.has(cursor)) error(502, 'Something went wrong.');
		cursors.add(cursor);
	}

	return {
		slug: event.params.slug!,
		paperName: paper.data.name || 'Your paper',
		days: schedule.data.days,
		time: schedule.data.time,
		timezone: schedule.data.timezone,
		sources: allItems,
		sectionsConfig: sections.data,
		summary: summary ?? { total: 0, in_paper: 0, changed: 0, failing: 0, quiet: 0, by_desk: [], by_kind: [] },
		memory: memory.data,
		view,
		sourceWorkspace: view === 'library' ? await loadSourceWorkspace(event as never) : null,
		q,
		scope,
		latest: await latestPromise,
		next_name: null,
		next_id: null,
		tab: event.url.searchParams.get('tab') ?? 'settings',
		desk: event.url.searchParams.get('desk') ?? 'all'
	};
};

export const actions: Actions = {
	addSource: sourceActions.addSource,
	setupSource: sourceActions.setupSource,
	fetchNow: sourceActions.fetchNow,
	removeSource: sourceActions.removeSource,
	saveSource: (event) => sourceWorkspaceActions.save(event as never),

	sourceChange: async (event) => {
		const form = await event.request.formData();
		const id = String(form.get('id') ?? '');
		if (!id) return fail(400, { message: 'No source was selected.' });
		const sourcePath = `/v1/papers/${encodeURIComponent(event.params.slug!)}/sources/${encodeURIComponent(id)}`;
		const guard = (ok: boolean, status: number, code: string) => {
			if (ok) return null;
			if (status === 401) redirect(303, '/login');
			if (status === 404) return fail(404, { message: 'That source is not on this paper.' });
			return fail(status >= 500 ? 502 : status, { message: `That change was not saved: ${messageFor(code)}` });
		};
		if (form.get('remove') === '1') {
			const result = await apiFetch(event, sourcePath, { method: 'DELETE' });
			if (result.ok) return { ok: true, id, outcome: 'removed' as const };
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) return { ok: true, id, outcome: 'gone' as const };
			return fail(result.status >= 500 ? 502 : result.status, {
				message: `That change was not saved: ${messageFor(result.code)}`
			});
		}
		const body: Record<string, string | boolean | null> = {};
		if (form.has('desk')) {
			const desk = String(form.get('desk') ?? '');
			if (desk !== '') {
				const sections = await apiFetch<Schemas['SectionsOut']>(event, `${profile(event)}/sections`);
				if (!sections.ok) {
					if (sections.status === 401) redirect(303, '/login');
					if (sections.status === 404 || sections.status === 422) error(404, 'Paper not found');
					return fail(sections.status >= 500 ? 502 : sections.status, {
						message: `That change was not saved: ${messageFor(sections.code)}`
					});
				}
				const knownStyle = DESKS.some((row) => row.id === desk);
				if (!sections.data.sections.some((section) => section.id === desk) && !knownStyle) {
					return fail(400, { message: 'That section is not on this paper’s style.' });
				}
			}
			body.desk = desk === '' ? null : desk;
		}
		if (form.has('treatment')) {
			const raw = String(form.get('treatment') ?? '');
			const map: Record<string, Treatment> = { auto: null, always: 'always_feature', list: 'list_only' };
			if (!(raw in map)) return fail(400, { message: 'That treatment is not understood.' });
			body.treatment = map[raw];
		}
		if (form.has('muted')) body.muted = form.get('muted') === '1';
		if (!Object.keys(body).length) return { ok: true, id };
		const result = await apiFetch(event, sourcePath, { method: 'PUT', body });
		return guard(result.ok, result.status, result.ok ? '' : (result.code ?? 'unknown')) ?? { ok: true, id };
	},

	restoreSource: async (event) => {
		const form = await event.request.formData();
		const id = String(form.get('id') ?? '');
		if (!id) return fail(400, { message: 'No source was selected.' });
		const body: Record<string, unknown> = {};
		const alias = String(form.get('alias') ?? '').trim();
		if (form.has('desk')) {
			const desk = String(form.get('desk') ?? '');
			body.desk = desk === '' ? null : desk;
		}
		if (form.has('treatment')) {
			const raw = String(form.get('treatment') ?? '');
			const map: Record<string, Treatment | null> = { auto: null, always: 'always_feature', list: 'list_only' };
			if (!(raw in map)) return fail(400, { message: 'That treatment is not understood.' });
			body.treatment = map[raw];
		}
		if (form.has('muted')) body.muted = form.get('muted') === '1';
		const query = alias ? `?alias=${encodeURIComponent(alias)}` : '';
		const result = await apiFetch<Schemas['PaperSourceOut']>(
			event,
			`/v1/papers/${encodeURIComponent(event.params.slug!)}/sources/${encodeURIComponent(id)}${query}`,
			{ method: 'POST', body }
		);
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) return fail(404, { message: 'That source is no longer in your library.' });
			return fail(result.status >= 500 ? 502 : result.status, {
				message: `That source was not restored: ${messageFor(result.code)}`
			});
		}
		return { ok: true, id };
	},

	tags: async (event) => {
		const form = await event.request.formData();
		const id = String(form.get('id') ?? '');
		if (!id) return fail(400, { message: 'No source was selected.' });
		let tags: string[];
		try {
			tags = JSON.parse(String(form.get('tags') ?? '[]')) as string[];
			if (!Array.isArray(tags) || tags.some((one) => typeof one !== 'string')) throw new Error('tags');
		} catch {
			return fail(400, { message: 'Those labels were not understood.' });
		}
		const result = await apiFetch(event, `/v1/sources/${encodeURIComponent(id)}/tags`, {
			method: 'PUT',
			body: { tags }
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) error(404, 'Paper not found');
			return fail(result.status >= 500 ? 502 : result.status, {
				message: `Those labels were not saved: ${messageFor(result.code)}`
			});
		}
		return { ok: true, id };
	},
	save: async (event) => {
		const form = await event.request.formData();

		const hasArrival = form.has('day') || form.has('time');
		const schedule = hasArrival ? parseScheduleForm(form) : null;
		if (schedule && !schedule.ok) return fail(400, { message: schedule.message });
		const changes = changesFrom(form);
		const written: string[] = [];
		let savedSections: Schemas['SectionsOut'] | undefined;
		let savedReceipt: Schemas['RoutingReceipt'] | undefined;

		const sectionsField = form.get('sections');
		if (typeof sectionsField === 'string') {
			let body: Record<string, unknown>;
			try {
				body = JSON.parse(sectionsField) as Record<string, unknown>;
			} catch {
				return fail(400, { message: 'The sections were not understood.' });
			}
			const result = await apiFetch<Schemas['SaveSectionsOut']>(event, `${profile(event)}/sections`, {
				method: 'PUT', body
			});
			if (!result.ok) {
				if (result.status === 401) redirect(303, '/login');
				if (result.status === 404) error(404, 'Paper not found');
				return fail(result.status >= 500 ? 502 : result.status, {
					message: result.code === 'invalid_section_config'
						? 'Those sections are not valid together: check the names, order and routes.'
						: `Sections were not saved: ${messageFor(result.code)}`
				});
			}
			savedSections = result.data.sections;
			savedReceipt = result.data.receipt;
			written.push('sections: saved');
		}

		for (const [id, change] of Object.entries(changes)) {
			const source = `/v1/papers/${encodeURIComponent(event.params.slug!)}/sources/${encodeURIComponent(id)}`;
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
		return savedSections
			? { saved: written, sections: savedSections, receipt: savedReceipt }
			: { saved: written };
	},

	preview: async (event) => {
		const form = await event.request.formData();
		const raw = form.get('sections');
		let config: Record<string, unknown> | null = null;
		if (typeof raw === 'string' && raw) {
			try {
				config = JSON.parse(raw) as Record<string, unknown>;
			} catch {
				return fail(400, { message: 'The sections were not understood.' });
			}
		}
		const result = await apiFetch<Schemas['RoutingPreview']>(event, `${profile(event)}/routing/preview`, {
			method: 'POST', body: config ? { config } : {}
		});
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) error(404, 'Paper not found');
			return fail(result.status >= 500 ? 502 : result.status, {
				message: result.code === 'invalid_section_config'
					? 'Those sections are not valid together: check the names, order and routes.'
					: `The routing preview could not be made: ${messageFor(result.code)}`
			});
		}
		return { preview: result.data };
	},

	generate: async (event) => {
		const result = await apiFetch<{ job_id: number | string }>(event, `${profile(event)}/editions`, { method: 'POST' });
		if (!result.ok) {
			if (result.status === 401) redirect(303, '/login');
			if (result.status === 404) error(404, 'Paper not found');
			return fail(result.status >= 500 ? 502 : result.status, {
				message: `The paper was not started: ${messageFor(result.code)}`
			});
		}

		redirect(303, `/sources?build=${encodeURIComponent(String(result.data.job_id))}`);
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

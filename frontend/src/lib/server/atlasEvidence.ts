/**
 * Reads one paper's history through the same internal API the settings page
 * uses, and shapes it into the evidence the Atlas draws.
 *
 * Honest limits, stated in the evidence and not hidden:
 *  - only the latest editions are read (a full year of edition bodies is too
 *    heavy to fetch for a picture), so earlier printing is not drawn and a
 *    source's "first printed" may be earlier than it looks;
 *  - there is no list of highlights, so keepsakes appear when a note keeps them;
 *  - the edition list carries a composed time, not a local date.
 */
import type { RequestEvent } from '@sveltejs/kit';
import { apiFetch } from './api';
import { hash32 } from '../atlas/hash';
import { HUE_ORDER } from '../atlas/palette';
import type { Appearance, EditionRecord, Evidence, Highlight, NoteRecord, Reason, Shelf, SourceRecord } from '../atlas/types';

export const EDITION_WINDOW = 60;

interface EditionSummary { id: string; number: number; composed_at: string }
interface ItemEntry {
	section_key: string; position: number; item_id: string | null; item_version_id: string | null; title: string | null; url: string | null;
	published_at: string | null; source: string | null; source_id?: string | null; summary: string | null; author: string | null; image: unknown | null;
	reasons: Reason[]; facets?: { place?: string | null } | null;
}
interface EditionDetail { id: string; number: number; composed_at: string; items: ItemEntry[] }
interface LibSource { id: string; name: string; alias: string | null; in_paper: boolean; desk: string | null; treatment: string | null; muted: boolean; kinds: string[]; health: string; failing: boolean; quiet: boolean }
interface LibPage { items: LibSource[]; next_name: string | null; next_id: string | null }
interface Desk { desk_id: string; name: string }

const kindOf = (kinds: string[]): SourceRecord['kind'] => {
	const k = kinds.join(' ').toLowerCase();
	if (/youtube|video/.test(k)) return 'video';
	if (/spotify|podcast/.test(k)) return 'podcast';
	if (/substack|newsletter/.test(k)) return 'newsletter';
	if (/news/.test(k)) return 'news';
	if (/anilist|event|listing/.test(k)) return 'listing';
	return 'feed';
};
const slug = (t: string) => t.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');

async function inBatches<T, R>(items: T[], size: number, fn: (x: T) => Promise<R>): Promise<R[]> {
	const out: R[] = [];
	for (let i = 0; i < items.length; i += size) out.push(...(await Promise.all(items.slice(i, i + size).map(fn))));
	return out;
}

export type ReadResult = { ok: true; evidence: Evidence } | { ok: false; status: number };

export async function readEvidence(event: RequestEvent): Promise<ReadResult> {
	const slugParam = event.params.slug ?? '';
	const base = `/v1/profiles/${encodeURIComponent(slugParam)}`;
	const paper = await apiFetch<{ id: string; name: string }>(event, base);
	if (!paper.ok) return { ok: false, status: paper.status };

	const [list, desks] = await Promise.all([
		apiFetch<{ items: EditionSummary[] }>(event, `${base}/editions?limit=${EDITION_WINDOW}`),
		apiFetch<{ desks: Desk[] }>(event, `${base}/desks`)
	]);
	if (!list.ok) return { ok: false, status: list.status };
	const summaries = [...list.data.items].sort((a, b) => a.number - b.number);
	const details = await inBatches(summaries, 6, async (s) => {
		const r = await apiFetch<EditionDetail>(event, `/v1/editions/${s.id}`);
		return r.ok ? r.data : null;
	});
	// A failed edition detail is an explicit gap in the record, never a
	// silent skip that lets "first printed" pretend to be known (slice D).
	const gapNumbers = summaries.filter((s, i) => details[i] === null).map((s) => s.number);

	// Sources the paper follows now, all pages.
	const lib: LibSource[] = [];
	let libFailed = false;
	let after: { name: string; id: string } | null = null;
	for (let page = 0; page < 8; page++) {
		const q = new URLSearchParams({ limit: '100' });
		if (after) { q.set('after_name', after.name); q.set('after_id', after.id); }
		const r = await apiFetch<LibPage>(event, `${base}/library/sources?${q}`);
		if (!r.ok) { libFailed = true; break; }
		lib.push(...r.data.items);
		if (!r.data.next_name || !r.data.next_id) break;
		after = { name: r.data.next_name, id: r.data.next_id };
	}

	const shelfName = new Map((desks.ok ? desks.data.desks : []).map((d) => [d.desk_id, d.name]));

	const sources = new Map<string, SourceRecord>();
	const shelves = new Map<string, Shelf>();
	const shelfFor = (desk: string | null): string | null => {
		if (!desk) return null;
		if (!shelves.has(desk)) shelves.set(desk, { id: desk, name: shelfName.get(desk) ?? desk.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase()), hue: HUE_ORDER[hash32(desk) % HUE_ORDER.length], desk });
		return desk;
	};
	for (const s of lib.filter((x) => x.in_paper)) {
		sources.set(s.id, {
			id: s.id, name: s.alias || s.name, shelfId: shelfFor(s.desk), kind: kindOf(s.kinds), followed: true, linkCreatedAt: null,
			health: s.failing ? 'failing' : s.quiet ? 'quiet' : 'ok', priority: s.treatment === 'always_feature' ? 5 : s.treatment === 'list_only' ? 1 : 3, topics: []
		});
	}

	const editions: EditionRecord[] = [];
	const appearances: Appearance[] = [];
	for (const d of details) {
		if (!d) continue;
		const date = d.composed_at.slice(0, 10);
		editions.push({ number: d.number, date, itemCount: d.items.length });
		for (const it of d.items) {
			if (!it.title || !it.source) continue;
			// Identity is the frozen snapshot's source_id, never a match on
			// today's name or alias: a reused alias or a rename would
			// otherwise reassign yesterday's printing to another outlet.
			// Without a frozen id (older editions), the fallback is scoped
			// to this edition so distinct outlets never merge.
			let id = it.source_id ?? `printed:${d.number}:${slug(it.source)}`;
			if (!sources.has(id)) {
				// Printed here but not followed now: it keeps its place in the history.
				sources.set(id, { id, name: it.source, shelfId: shelfFor(it.section_key), kind: 'feed', followed: false, linkCreatedAt: null, health: 'ok', priority: 3, topics: [] });
			}
			appearances.push({
				id: `${d.number}:${it.section_key}:${it.position}`, itemId: it.item_id ?? `${d.number}:${it.position}`, itemVersionId: it.item_version_id ?? undefined,
				editionNumber: d.number, date, sourceId: id, sectionKey: it.section_key, title: it.title, author: it.author, place: it.facets?.place ?? null,
				summary: it.summary ?? undefined, url: it.url ?? undefined, picture: it.image ? { subject: 'picture', tone: '#a07a52' } : null, topics: [], reasons: it.reasons ?? []
			});
		}
	}

	// Keepsakes: notes list what they keep; each kept passage is traced to where it printed.
	const highlights: Highlight[] = [];
	const notes: NoteRecord[] = [];
	const notesList = await apiFetch<{ items: { id: string; title: string; created_at: string }[] }>(event, '/v1/notes');
	if (notesList.ok) {
		const byVersion = new Map<string, Appearance[]>();
		for (const a of appearances) {
			if (!a.itemVersionId) continue;
			const listForVersion = byVersion.get(a.itemVersionId) ?? [];
			listForVersion.push(a);
			byVersion.set(a.itemVersionId, listForVersion);
		}
		const kept = await inBatches(notesList.data.items.slice(0, 40), 6, async (n) => {
			const r = await apiFetch<{ marks: { highlight_id: string; item_version_id: string; quote: string; colour: string; item_title: string | null }[]; sources: { item_id: string }[] }>(event, `/v1/notes/${n.id}/kept`);
			return { n, kept: r.ok ? r.data : null };
		});
		// Every kept version is fetched, printed here or not: a passage with
		// no printing in this paper is shown unattributed, never dropped
		// and never attributed to a later reprint (slice D).
		const versions = new Set<string>();
		for (const { kept: k } of kept) for (const m of k?.marks ?? []) versions.add(m.item_version_id);
		const hl = await inBatches([...versions], 6, async (v) => {
			const r = await apiFetch<{ items: { id: string; item_version_id: string; colour: string; note: string | null; created_at: string }[] }>(event, `/v1/items/${v}/highlights`);
			return r.ok ? r.data.items : [];
		});
		const info = new Map(hl.flat().map((h) => [h.id, h]));
		for (const { n, kept: k } of kept) {
			const ids: string[] = [];
			for (const m of k?.marks ?? []) {
				const meta = info.get(m.highlight_id);
				if (!meta) continue;
				const createdDate = meta.created_at.slice(0, 10);
				// The origin is the latest printing on or before the clipping
				// was made — a Friday reprint can never be a Monday clipping's
				// origin, and a clipping made before any printing here (or of
				// a version never printed here) stays unattributed.
				const candidates = (byVersion.get(m.item_version_id) ?? [])
					.filter((a) => a.date <= createdDate)
					.sort((x, y) => x.date.localeCompare(y.date) || x.editionNumber - y.editionNumber);
				const ap = candidates[candidates.length - 1] ?? null;
				ids.push(m.highlight_id);
				if (!highlights.some((h) => h.id === m.highlight_id)) {
					highlights.push({ id: m.highlight_id, appearanceId: ap?.id ?? null, itemTitle: m.item_title ?? ap?.title ?? 'Untitled clipping', sourceId: ap?.sourceId ?? null, date: createdDate, colour: (['amber', 'sky', 'rose', 'sage'].includes(m.colour) ? m.colour : 'amber') as Highlight['colour'], quote: m.quote, note: meta.note });
				}
			}
			if (ids.length) notes.push({ id: n.id, title: n.title, date: n.created_at.slice(0, 10), highlightIds: ids, itemIds: [] });
		}
	}

	const truncated = list.data.items.length >= EDITION_WINDOW;
	const first = editions[0]?.date ?? null;
	const limits = [
		'Follow dates are not kept, so a place is drawn from the day it first printed.',
		'Highlights appear when a note keeps them.'
	];
	if (truncated) limits.unshift(`Only the latest ${EDITION_WINDOW} editions are read${first ? `, from ${first}` : ''}. Earlier printing is not drawn.`);
	if (gapNumbers.length) limits.push(`Edition${gapNumbers.length > 1 ? 's' : ''} ${gapNumbers.join(', ')} could not be read; their printing is a gap, not an absence.`);
	if (libFailed) limits.push('The followed-sources list could not be fully read; some places may be missing.');
	if (!notesList.ok) limits.push('Notes could not be read; keepsakes are missing, not absent.');
	return {
		ok: true,
		evidence: {
			paper: { slug: slugParam, name: paper.data.name || 'Your paper' }, now: new Date().toISOString().slice(0, 10),
			shelves: [...shelves.values()], sources: [...sources.values()], editions, appearances, highlights, notes, suggestions: [], limits,
			window: { truncated, editionsRead: editions.length, fromDate: first, gaps: gapNumbers }
		}
	};
}

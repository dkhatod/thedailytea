import { describe, expect, it, vi } from 'vitest';
import type { RequestEvent } from '@sveltejs/kit';
import { sourceFacts } from '../atlas/terms';

const routes: Record<string, unknown> = {};
vi.mock('./api', () => ({
	apiFetch: async (_e: unknown, path: string) => {
		const key = Object.keys(routes).filter((k) => path.startsWith(k)).sort((a, b) => b.length - a.length)[0];
		return key ? { ok: true, status: 200, data: routes[key] } : { ok: false, status: 404 };
	}
}));
const { readEvidence, EDITION_WINDOW } = await import('./atlasEvidence');

const item = (n: number, source: string, title: string, version: string, section = 'technology', sourceId: string | null = null) => ({
	section_key: section, position: n, item_id: `i${n}`, item_version_id: version, title, url: null, published_at: null, source, source_id: sourceId, summary: null, author: 'Dana', image: null, reasons: [], facets: { place: 'Tokyo' }
});

function setup(editionCount = 2) {
	for (const k of Object.keys(routes)) delete routes[k];
	routes['/v1/papers/p1/editions'] = { items: Array.from({ length: editionCount }, (_, i) => ({ id: `e${i + 1}`, number: i + 1, local_date: `2026-03-0${i + 1}`, composed_at: `2026-03-0${i + 1}T06:30:00Z` })) };
	routes['/v1/papers/p1/desks'] = { desks: [{ desk_id: 'technology', name: 'Technology' }] };
	routes['/v1/papers/p1/library'] = {
		items: [
			{ id: 's1', name: 'Wire Tech', alias: null, in_paper: true, desk: 'technology', treatment: 'always_feature', muted: false, kinds: ['rss'], health: 'ok', failing: false, quiet: false },
			{ id: 's2', name: 'Not followed here', alias: null, in_paper: false, desk: null, treatment: null, muted: false, kinds: [], health: 'ok', failing: false, quiet: false }
		], next_name: null, next_id: null
	};
	routes['/v1/papers/p1'] = { id: 'p1', name: 'Field Notes' };
	routes['/v1/editions/e1'] = { id: 'e1', number: 1, local_date: '2026-03-01', composed_at: '2026-03-01T06:30:00Z', items: [item(0, 'Wire Tech', 'A', 'v1', 'technology', 's1'), item(1, 'Old Gazette', 'B', 'v2', 'world', 's-old')] };
	routes['/v1/editions/e2'] = { id: 'e2', number: 2, local_date: '2026-03-02', composed_at: '2026-03-02T06:30:00Z', items: [item(0, 'wire tech', 'C', 'v3', 'technology', 's1')] };
	routes['/v1/notes'] = { items: [{ id: 'n1', title: 'A thought', created_at: '2026-03-03T10:00:00Z' }] };
	routes['/v1/notes/n1/kept'] = { marks: [{ highlight_id: 'h1', item_version_id: 'v3', quote: 'q', colour: 'sky', item_title: 'C' }, { highlight_id: 'h2', item_version_id: 'v-unknown', quote: 'z', colour: 'rose', item_title: null }], sources: [] };
	routes['/v1/items/v3/highlights'] = { items: [{ id: 'h1', item_version_id: 'v3', colour: 'sky', note: null, created_at: '2026-03-02T09:00:00Z' }] };
	routes['/v1/items/v-unknown/highlights'] = { items: [{ id: 'h2', item_version_id: 'v-unknown', colour: 'rose', note: null, created_at: '2026-03-01T08:00:00Z' }] };
}
const event = { params: { slug: 'p1' } } as unknown as RequestEvent;

describe('reading a paper into evidence', () => {
	it('matches printed items by frozen source id and keeps unfollowed ones as printed history', async () => {
		setup();
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		const e = r.evidence;
		expect(e.appearances.filter((a) => a.sourceId === 's1')).toHaveLength(2); // by frozen source_id, not by name
		const gone = e.sources.find((s) => s.name === 'Old Gazette')!;
		expect(gone.followed).toBe(false);
		expect(e.sources.find((s) => s.id === 's1')!.priority).toBe(5);
		expect(e.sources.some((s) => s.id === 's2')).toBe(false); // in another paper only
		expect(e.sources.every((s) => s.linkCreatedAt === null)).toBe(true); // no follow date is invented
	});

	it('traces a kept passage to where it printed, and shows one it cannot place unattributed', async () => {
		setup();
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		expect(r.evidence.highlights.map((h) => h.id)).toEqual(['h1', 'h2']);
		expect(r.evidence.highlights[0].sourceId).toBe('s1');
		expect(r.evidence.highlights[0].date).toBe('2026-03-02');
		expect(r.evidence.highlights[1].appearanceId).toBeNull();
		expect(r.evidence.highlights[1].sourceId).toBeNull();
		expect(r.evidence.notes[0].highlightIds).toEqual(['h1', 'h2']);
	});

	it('never makes a Friday reprint the origin of a Monday clipping', async () => {
		setup(3);
		routes['/v1/editions/e3'] = { id: 'e3', number: 3, local_date: '2026-03-03', composed_at: '2026-03-03T06:30:00Z', items: [item(0, 'Wire Tech', 'A again', 'v1', 'technology', 's1')] };
		routes['/v1/notes/n1/kept'] = { marks: [{ highlight_id: 'h1', item_version_id: 'v1', quote: 'q', colour: 'sky', item_title: 'A' }], sources: [] };
		routes['/v1/items/v1/highlights'] = { items: [{ id: 'h1', item_version_id: 'v1', colour: 'sky', note: null, created_at: '2026-03-02T09:00:00Z' }] };
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		const h = r.evidence.highlights.find((x) => x.id === 'h1')!;
		expect(h.appearanceId).toBe('1:technology:0'); // Monday's printing, not Friday's reprint
	});

	it('leaves a clipping made before any printing here unattributed', async () => {
		setup();
		routes['/v1/items/v3/highlights'] = { items: [{ id: 'h1', item_version_id: 'v3', colour: 'sky', note: null, created_at: '2026-03-01T09:00:00Z' }] };
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		const h = r.evidence.highlights.find((x) => x.id === 'h1')!;
		expect(h.appearanceId).toBeNull(); // v3 first printed 2026-03-02, after this clipping
		expect(h.sourceId).toBeNull();
	});

	it('does not reassign printing when a name is reused by another outlet', async () => {
		setup();
		routes['/v1/editions/e1'] = { id: 'e1', number: 1, local_date: '2026-03-01', composed_at: '2026-03-01T06:30:00Z', items: [item(0, 'Wire Tech', 'A', 'v1', 'technology', 's-old'), item(1, 'Old Gazette', 'B', 'v2', 'world', 's-old')] };
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		const e = r.evidence;
		expect(e.appearances.find((a) => a.itemVersionId === 'v1')!.sourceId).toBe('s-old');
		expect(e.sources.find((s) => s.id === 's-old')!.followed).toBe(false);
		expect(e.appearances.filter((a) => a.sourceId === 's1')).toHaveLength(1); // only edition 2's
	});

	it('records a missing middle edition as a gap, not an absence', async () => {
		setup(3);
		routes['/v1/editions/e3'] = { id: 'e3', number: 3, local_date: '2026-03-03', composed_at: '2026-03-03T06:30:00Z', items: [item(0, 'Late Wire', 'Late', 'v9', 'technology', 's-late')] };
		delete routes['/v1/editions/e2'];
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		const e = r.evidence;
		expect(e.window?.gaps).toEqual([2]);
		expect(e.limits.some((l) => l.includes('could not be read'))).toBe(true);
		expect(sourceFacts(e)['s-late'].firstKnown).toBe(false); // may have printed in the gap
	});

	it('says when only the latest editions were read', async () => {
		setup(EDITION_WINDOW);
		for (let n = 3; n <= EDITION_WINDOW; n++) routes[`/v1/editions/e${n}`] = { id: `e${n}`, number: n, local_date: '2026-03-02', composed_at: '2026-03-02T06:30:00Z', items: [] };
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		expect(r.evidence.window?.truncated).toBe(true);
		expect(r.evidence.limits[0]).toMatch(/Only the latest/);
	});

	it('dates an edition by its generated local_date even when composed_at is on the previous UTC day', async () => {
		setup(1);
		routes['/v1/papers/p1/editions'] = { items: [{ id: 'e1', number: 1, local_date: '2026-03-02', composed_at: '2026-03-01T23:30:00Z' }] };
		routes['/v1/editions/e1'] = { id: 'e1', number: 1, local_date: '2026-03-02', composed_at: '2026-03-01T23:30:00Z', items: [item(0, 'Wire Tech', 'A', 'v1', 'technology', 's1')] };
		const r = await readEvidence(event);
		if (!r.ok) throw new Error('read failed');
		expect(r.evidence.editions[0].date).toBe('2026-03-02');
		expect(r.evidence.appearances[0].date).toBe('2026-03-02');
		expect(r.evidence.window?.fromDate).toBe('2026-03-02');
	});

	it('fails with the status when the paper is not there', async () => {
		setup();
		delete routes['/v1/papers/p1'];
		const r = await readEvidence(event);
		expect(r).toEqual({ ok: false, status: 404 });
	});
});

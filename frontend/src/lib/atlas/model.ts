/**
 * The paper as it stood on one day: what to draw, with its evidence.
 *
 * Every mark carries the records it stands on, so a selection can always
 * answer "why is this here?" with dated titles. Nothing is invented: a source
 * appears on the day it first printed; a thing becomes a river once two
 * sources have printed it; a quiet source is one that has not printed for
 * 28 days, said as a date and never as a verdict.
 */
import { hash32, streamFor } from './hash';
import { STEEP_DAYS, landAt } from './field';
import type { Layout, PlacedShelf } from './place';
import { QUIET_DAYS, THING_MIN_PIECES, THING_MIN_SOURCES, type Facts, type Thing } from './terms';
import type { Appearance, Evidence, Highlight, Suggestion } from './types';

const DAY = 86_400_000;
export const toMs = (d: string) => Date.parse(`${d}T00:00:00Z`);
export const dayLabel = (d: string | number) => {
	const dt = new Date(typeof d === 'number' ? d : toMs(d));
	return dt.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
};
export const shortDay = (d: string) => new Date(toMs(d)).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

export interface Dwelling { x: number; y: number; r: number; lit: boolean }
export interface SourceMark {
	id: string; name: string; x: number; y: number; shelf: number; hue: string;
	firstDate: string; lastDate: string | null;
	editions: number; pieces: number; steep: number;
	/** Date of the last print, when 28+ days have passed at this moment. */
	quietSince: string | null;
	/** Days since arrival, for the birth moment. */
	age: number;
	dwellings: Dwelling[];
	/** Length of the smoke plume: recent printing. */
	smoke: number;
	followed: boolean;
	unfiled: boolean;
	priority: number;
	/** First printed since the reader last looked. A quiet ring, never a badge or a count. */
	fresh: boolean;
}
export interface RiverMark {
	id: string; label: string; basis: Thing['basis'];
	sourceIds: string[]; points: { x: number; y: number }[]; all: { x: number; y: number }[];
	pieces: number; first: string; last: string;
	planted: boolean; strength: number;
}
export interface KeepMark {
	id: string; kind: 'highlight' | 'note'; x: number; y: number; colour: Highlight['colour'] | null; rot: number;
	date: string; sourceId: string | null; label: string; fresh: boolean;
}
export interface ShelfMark { id: string; name: string; hue: string; x: number; y: number; w: number; h: number; sources: number; index: number; angle: number }
export interface GhostMark { id: string; name: string; x: number; y: number; reason: Suggestion['reason'] }

export interface Scene {
	at: number;
	edition: number | null;
	sources: SourceMark[];
	rivers: RiverMark[];
	keeps: KeepMark[];
	shelves: ShelfMark[];
	ghosts: GhostMark[];
}

export interface Index {
	bySource: Map<string, { t: number; edition: number; a: Appearance }[]>;
	apDate: Map<string, number>;
	apSource: Map<string, string>;
	editionAt: { t: number; n: number }[];
}

export function buildIndex(e: Evidence): Index {
	const bySource = new Map<string, { t: number; edition: number; a: Appearance }[]>();
	const apDate = new Map<string, number>();
	const apSource = new Map<string, string>();
	for (const a of e.appearances) {
		const t = toMs(a.date);
		apDate.set(a.id, t);
		apSource.set(a.id, a.sourceId);
		const list = bySource.get(a.sourceId) ?? [];
		list.push({ t, edition: a.editionNumber, a });
		bySource.set(a.sourceId, list);
	}
	for (const l of bySource.values()) l.sort((x, y) => x.t - y.t || x.edition - y.edition);
	const editionAt = e.editions.map((ed) => ({ t: toMs(ed.date), n: ed.number })).sort((a, b) => a.t - b.t);
	return { bySource, apDate, apSource, editionAt };
}

/** Index of the first element with t > at. */
function upper<T extends { t: number }>(list: T[], at: number): number {
	let lo = 0, hi = list.length;
	while (lo < hi) { const m = (lo + hi) >> 1; if (list[m].t <= at) lo = m + 1; else hi = m; }
	return lo;
}

const dwellingCache = new Map<string, Dwelling[]>();
function dwellingsFor(id: string, editions: number, lit: boolean): Dwelling[] {
	const n = Math.max(1, Math.min(8, 1 + Math.floor(Math.log2(1 + editions))));
	const key = `${id}:${n}:${lit}`;
	let hit = dwellingCache.get(key);
	if (!hit) { hit = buildDwellings(id, n, lit); if (dwellingCache.size > 4000) dwellingCache.clear(); dwellingCache.set(key, hit); }
	return hit;
}
function buildDwellings(id: string, n: number, lit: boolean): Dwelling[] {
	const rnd = streamFor(id, 'dwellings');
	const out: Dwelling[] = [];
	for (let i = 0; i < n; i++) {
		for (let tries = 0; tries < 24; tries++) {
			const ang = rnd() * Math.PI * 2;
			const rad = i === 0 ? 0 : 10 + rnd() * (8 + n * 1.5);
			const d = { x: Math.cos(ang) * rad * 1.15, y: Math.sin(ang) * rad * 0.9, r: 4.1 + rnd() * 1.9 + (i === 0 ? 1.6 : 0), lit: lit && rnd() < 0.7 };
			if (out.every((o) => Math.hypot(o.x - d.x, o.y - d.y) > o.r + d.r + 2)) { out.push(d); break; }
		}
	}
	return out;
}

export interface SceneOptions {
	planted?: Thing[];
	maxRivers?: number;
	/** The date of the reader's last look, so new marks can be named, never counted as a score. */
	since?: number | null;
}

/** Pieces printed in the 28 days up to `at`, as a 0..1 steeping per source, from the sorted index. */
export function steepingAt(idx: Index, at: number): Record<string, number> {
	const out: Record<string, number> = {};
	const from = at - STEEP_DAYS * DAY;
	for (const [id, list] of idx.bySource) {
		const n = upper(list, at) - upper(list, from);
		if (n > 0) out[id] = 1 - Math.exp(-n / 3);
	}
	return out;
}

export function sceneAt(e: Evidence, facts: Facts, lay: Layout, idx: Index, at: number, opt: SceneOptions = {}): Scene {
	const steeping = steepingAt(idx, at);
	const sources: SourceMark[] = [];
	for (const s of e.sources) {
		const f = facts.sources[s.id];
		const p = lay.points[s.id];
		if (!f?.firstDate || !p) continue;
		const born = toMs(f.firstDate);
		if (born > at) continue;
		const list = idx.bySource.get(s.id) ?? [];
		const n = upper(list, at);
		const seen = new Set<number>();
		for (let i = 0; i < n; i++) seen.add(list[i].edition);
		const last = n ? list[n - 1].t : null;
		const lastDate = last === null ? null : new Date(last).toISOString().slice(0, 10);
		const quiet = last !== null && (at - last) / DAY >= QUIET_DAYS ? lastDate : null;
		const st = steeping[s.id] ?? 0;
		const shelf = lay.shelves[p.shelf];
		sources.push({
			id: s.id, name: s.name, x: p.x, y: p.y, shelf: p.shelf, hue: shelf?.hue ?? 'slate', firstDate: f.firstDate, lastDate,
			editions: seen.size, pieces: n, steep: st, quietSince: quiet, age: (at - born) / DAY,
			dwellings: dwellingsFor(s.id, seen.size, st > 0.35), smoke: quiet ? 0 : st, followed: s.followed, unfiled: !!shelf?.unfiled, priority: s.priority, fresh: opt.since != null && born > opt.since
		});
	}
	const byId = new Map(sources.map((m) => [m.id, m]));

	// Things become rivers once two sources have printed them.
	const rivers: RiverMark[] = [];
	// Only the strongest names are considered each frame; a reader's own question always is.
	const consider = [...facts.things.slice(0, 80), ...(opt.planted ?? [])];
	for (const th of consider) {
		const live = th.appearanceIds.filter((id) => (idx.apDate.get(id) ?? Infinity) <= at);
		if (live.length < THING_MIN_PIECES && th.basis !== 'planted') continue;
		// Count only the sources that had printed it by `at`, and that are on the chart.
		const active = [...new Set(live.map((id) => idx.apSource.get(id)!))].filter((sid) => byId.has(sid)).sort();
		if (active.length < (th.basis === 'planted' ? 1 : THING_MIN_SOURCES)) continue;
		const perSrc = new Map<string, number>();
		for (const id of live) { const sid = idx.apSource.get(id)!; perSrc.set(sid, (perSrc.get(sid) ?? 0) + 1); }
		const ranked = [...active].sort((a, b) => (perSrc.get(b) ?? 0) - (perSrc.get(a) ?? 0) || a.localeCompare(b));
		const toPt = (sid: string) => ({ x: byId.get(sid)!.x, y: byId.get(sid)!.y });
		const pts = ranked.slice(0, 6).map(toPt);
		const allPts = active.map(toPt);
		const dates = live.map((id) => idx.apDate.get(id)!).sort((a, b) => a - b);
		rivers.push({
			id: th.id, label: th.label, basis: th.basis, sourceIds: active, points: pts, all: allPts, pieces: live.length,
			first: new Date(dates[0]).toISOString().slice(0, 10), last: new Date(dates[dates.length - 1]).toISOString().slice(0, 10),
			planted: th.basis === 'planted', strength: active.length * 2 + Math.log2(1 + live.length)
		});
	}
	rivers.sort((a, b) => Number(b.planted) - Number(a.planted) || b.strength - a.strength || a.id.localeCompare(b.id));

	// Keepsakes sit on the source they came from, in the reader's own colour.
	const keeps: KeepMark[] = [];
	for (const h of e.highlights) {
		const t = toMs(h.date);
		if (t > at || !h.sourceId) continue;
		const m = byId.get(h.sourceId);
		if (!m) continue;
		const rnd = streamFor(h.id, 'keep');
		const ang = rnd() * Math.PI * 2;
		keeps.push({ id: h.id, kind: 'highlight', x: m.x + Math.cos(ang) * (18 + rnd() * 8), y: m.y + Math.sin(ang) * (14 + rnd() * 6), colour: h.colour, rot: (rnd() - 0.5) * 80, date: h.date, sourceId: h.sourceId, label: h.quote, fresh: opt.since != null && t > opt.since });
	}
	for (const n of e.notes) {
		const t = toMs(n.date);
		if (t > at) continue;
		const hs = e.highlights.filter((h) => n.highlightIds.includes(h.id) && h.sourceId && byId.has(h.sourceId));
		if (!hs.length) continue;
		const m = byId.get(hs[0].sourceId!)!;
		keeps.push({ id: n.id, kind: 'note', x: m.x - 20, y: m.y - 22, colour: null, rot: -8, date: n.date, sourceId: m.id, label: n.title, fresh: opt.since != null && t > opt.since });
	}

	// Shelves: a label anchor at the centre of its sources, sized by how many it holds.
	const shelves: ShelfMark[] = lay.shelves
		.map((sh: PlacedShelf) => {
			const mine = sources.filter((m) => m.shelf === sh.index);
			if (!mine.length) return null;
			const x = mine.reduce((s, m) => s + m.x, 0) / mine.length;
			const y = mine.reduce((s, m) => s + m.y, 0) / mine.length;
			const xs = mine.map((m) => m.x), ys = mine.map((m) => m.y);
			// A slight, stable tilt keeps names from lining up like a table.
			const angle = ((hash32(sh.id) % 100) / 100 - 0.5) * 10;
			return { id: sh.id, name: sh.name, hue: sh.hue, x, y, w: Math.max(...xs) - Math.min(...xs) + 140, h: Math.max(...ys) - Math.min(...ys) + 120, sources: mine.length, index: sh.index, angle };
		})
		.filter((s): s is ShelfMark => s !== null);

	// Suggestions rest beyond the coast, on the side of the thing they are nearest to.
	const ghosts: GhostMark[] = [];
	const cx = sources.length ? sources.reduce((s, m) => s + m.x, 0) / sources.length : 0;
	const cy = sources.length ? sources.reduce((s, m) => s + m.y, 0) / sources.length : 0;
	for (const g of e.suggestions) {
		const near = facts.things.find((th) => th.id.endsWith(g.nearTerm) || th.label.toLowerCase().replace(/\s/g, '-') === g.nearTerm);
		const ms = near ? near.sourceIds.map((id) => byId.get(id)).filter((m): m is SourceMark => !!m) : [];
		if (!ms.length) continue;
		const mx = ms.reduce((s, m) => s + m.x, 0) / ms.length, my = ms.reduce((s, m) => s + m.y, 0) / ms.length;
		const dx = mx - cx, dy = my - cy, len = Math.hypot(dx, dy) || 1;
		// Walk outward from the middle until the land ends, then stand a little way out to sea.
		const ground = sources.map((m) => ({ x: m.x, y: m.y, age: m.age }));
		// The last stretch of land along that line, across any bays.
		let r = len;
		for (let q = len; q < 2600; q += 14) if (landAt(ground, cx + (dx / len) * q, cy + (dy / len) * q * 0.9) > 0.06) r = q;
		ghosts.push({ id: g.id, name: g.name, x: cx + (dx / len) * (r + 96), y: cy + (dy / len) * (r + 96) * 0.9, reason: g.reason });
	}

	let edition: number | null = null;
	const k = upper(idx.editionAt, at);
	if (k > 0) edition = idx.editionAt[k - 1].n;
	return { at, edition, sources, rivers: rivers.slice(0, opt.maxRivers ?? 6), keeps, shelves, ghosts };
}

/** Every river that exists at `at`, uncapped, for lookup by id. */
export function allRivers(e: Evidence, facts: Facts, lay: Layout, idx: Index, at: number, planted: Thing[]): RiverMark[] {
	return sceneAt(e, facts, lay, idx, at, { planted, maxRivers: 9999 }).rivers;
}


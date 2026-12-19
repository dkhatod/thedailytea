/**
 * The words and records behind a selection. A mark is a claim; this is where
 * the claim shows its evidence: dated pieces, the rule that made the link, and
 * what the Atlas does not know.
 */
import { dayLabel, toMs, type Index, type RiverMark, type Scene, type SourceMark } from './model';
import type { Layout } from './place';
import type { Facts, Thing, ThingBasis } from './terms';
import type { Appearance, Evidence, Highlight, NoteRecord } from './types';

export const BASIS: Record<ThingBasis, { short: string; how: string }> = {
	'name-in-titles': { short: 'a name in printed titles', how: 'The Atlas found this name, capitalised, in the titles of pieces this paper printed.' },
	'stated-topic': { short: 'a topic the sources state', how: 'These sources list this as a topic of the pieces they publish.' },
	'shared-credit': { short: 'the same credit', how: 'The same byline, as printed, appears in more than one source.' },
	planted: { short: 'a name you asked about', how: 'You asked about this word. The Atlas looked for it in printed titles, credits and topics.' }
};
export const CAVEAT = 'Printing the same name is not proof of the same story, person or influence.';

const upTo = (as: Appearance[], at: number) => as.filter((a) => toMs(a.date) <= at);

export interface SourceDetail {
	mark: SourceMark;
	shelf: string;
	recent: Appearance[];
	rivers: { id: string; label: string; basis: ThingBasis; count: number }[];
	keeps: Highlight[];
	notes: NoteRecord[];
	firstEdition: number | null;
	/** False when the first print seen is the first day read: it may have printed earlier. */
	firstKnown: boolean;
}

export function sourceDetail(e: Evidence, facts: Facts, idx: Index, lay: Layout, scene: Scene, id: string, rivers: RiverMark[]): SourceDetail | null {
	const mark = scene.sources.find((m) => m.id === id);
	if (!mark) return null;
	const list = (idx.bySource.get(id) ?? []).filter((x) => x.t <= scene.at);
	const recent = list.slice(-5).reverse().map((x) => x.a);
	const mine = rivers.filter((r) => r.sourceIds.includes(id)).map((r) => {
		const th = facts.things.find((t) => t.id === r.id);
		return { id: r.id, label: r.label, basis: r.basis, count: th?.perSource[id] ?? 0 };
	});
	const keeps = e.highlights.filter((h) => h.sourceId === id && toMs(h.date) <= scene.at);
	const hid = new Set(keeps.map((h) => h.id));
	const notes = e.notes.filter((n) => toMs(n.date) <= scene.at && n.highlightIds.some((x) => hid.has(x)));
	return { mark, shelf: lay.shelves[mark.shelf]?.name ?? 'Unfiled', recent, rivers: mine, keeps, notes, firstEdition: facts.sources[id]?.firstEdition ?? null, firstKnown: facts.sources[id]?.firstKnown ?? true };
}

export interface RiverDetail {
	river: RiverMark;
	perSource: { id: string; name: string; count: number; first: string }[];
	recent: Appearance[];
}
export function riverDetail(e: Evidence, facts: Facts, idx: Index, scene: Scene, thing: Thing, river: RiverMark): RiverDetail {
	const live = thing.appearanceIds.filter((id) => (idx.apDate.get(id) ?? Infinity) <= scene.at);
	const byAp = new Map(e.appearances.map((a) => [a.id, a]));
	const counts = new Map<string, { n: number; first: string }>();
	for (const id of live) {
		const a = byAp.get(id)!;
		const c = counts.get(a.sourceId) ?? { n: 0, first: a.date };
		c.n++;
		if (a.date < c.first) c.first = a.date;
		counts.set(a.sourceId, c);
	}
	const names = new Map(e.sources.map((s) => [s.id, s.name]));
	const perSource = [...counts].map(([id, c]) => ({ id, name: names.get(id) ?? id, count: c.n, first: c.first })).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
	const recent = live.map((id) => byAp.get(id)!).sort((a, b) => (a.date < b.date ? 1 : -1)).slice(0, 6);
	return { river, perSource, recent };
}

/** The steps from a note back to what it kept and to where that came from, oldest first. */
export interface Step { date: string; text: string; sub: string; sourceId: string | null }
export function walkBack(e: Evidence, facts: Facts, note: NoteRecord): Step[] {
	const steps: Step[] = [];
	const names = new Map(e.sources.map((s) => [s.id, s.name]));
	for (const hid of note.highlightIds) {
		const h = e.highlights.find((x) => x.id === hid);
		if (!h) continue;
		steps.push({ date: h.date, text: `You kept a passage from "${h.itemTitle}"`, sub: h.quote, sourceId: h.sourceId });
		if (h.sourceId) {
			const f = facts.sources[h.sourceId];
			if (f?.firstDate) steps.push({ date: f.firstDate, text: `${names.get(h.sourceId)} first printed in this paper`, sub: `Edition ${f.firstEdition}`, sourceId: h.sourceId });
		}
	}
	steps.push({ date: note.date, text: `You wrote "${note.title}"`, sub: 'The dates are the record. Whether one led to the other is for you to say.', sourceId: null });
	const seen = new Set<string>();
	return steps.filter((s) => { const k = s.date + s.text; if (seen.has(k)) return false; seen.add(k); return true; }).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
}

export interface Since { from: string; sources: { id: string; name: string; date: string }[]; rivers: { id: string; label: string; reached: number }[] }
/** What is new on the chart since a date: sources that first printed, and names that reached a source for the first time. */
export function since(scene: Scene, idx: Index, facts: Facts, sinceMs: number): Since | null {
	const sources = scene.sources.filter((m) => toMs(m.firstDate) > sinceMs).map((m) => ({ id: m.id, name: m.name, date: m.firstDate })).sort((a, b) => (a.date < b.date ? 1 : -1));
	const rivers: Since['rivers'] = [];
	for (const r of scene.rivers) {
		const th = facts.things.find((t) => t.id === r.id);
		if (!th) continue;
		const firstIn = new Map<string, number>();
		for (const ap of th.appearanceIds) {
			const t = idx.apDate.get(ap) ?? Infinity;
			if (t > scene.at) continue;
			const sid = idx.apSource.get(ap)!;
			if (t < (firstIn.get(sid) ?? Infinity)) firstIn.set(sid, t);
		}
		const reached = [...firstIn.values()].filter((t) => t > sinceMs).length;
		if (reached) rivers.push({ id: r.id, label: r.label, reached });
	}
	rivers.sort((a, b) => b.reached - a.reached || a.label.localeCompare(b.label));
	return { from: dayLabel(sinceMs), sources: sources.slice(0, 6), rivers: rivers.slice(0, 4) };
}

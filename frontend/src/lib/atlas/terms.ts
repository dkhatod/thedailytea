/**
 * What the evidence says, before anything is drawn.
 *
 * Two layers, kept apart on purpose:
 *   facts   exact counts and dates read straight from printed records;
 *   things  names, topics and credits that recur across sources. A thing is
 *           an inference from text and says so (`basis`). Two sources that
 *           share a phrase share a phrase; the Atlas never says they share a
 *           person, a story, or an influence (docs/product-direction.md).
 */
import type { Appearance, Evidence } from './types';

export interface SourceFacts {
	id: string;
	/** The first day this source printed in this paper. The only "arrival" the chart may draw. */
	firstDate: string | null;
	firstEdition: number | null;
	lastDate: string | null;
	printed: number;
	editionsPrinted: number;
	/** Set when a followed source has not printed for a month before "now". Never a score. */
	quietSince: string | null;
	/** False when the first print seen is the first day read, so it may have printed earlier. */
	firstKnown: boolean;
}

export type ThingBasis =
	| 'name-in-titles' // a capitalised name found in printed titles
	| 'stated-topic' // a topic word the source itself states
	| 'shared-credit' // the same byline, as printed, in more than one source
	| 'planted'; // a word the reader asked about

export interface Thing {
	id: string;
	label: string;
	basis: ThingBasis;
	sourceIds: string[];
	appearanceIds: string[];
	firstDate: string;
	lastDate: string;
	/** Pieces per source, for the strength of each source's tie to this thing. */
	perSource: Record<string, number>;
}

export interface Facts {
	sources: Record<string, SourceFacts>;
	things: Thing[];
	firstDate: string | null;
	lastDate: string | null;
}

/** A thing needs company before it is a river: at least this many sources and pieces. */
export const THING_MIN_SOURCES = 2;
export const THING_MIN_PIECES = 3;
export const QUIET_DAYS = 28;

const DAY = 86_400_000;
const days = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / DAY);

// Words that are capitalised by grammar, not by being a name.
const GRAMMAR = new Set(
	'a an the and or but of in on at to for from with by as is are was be why what how where who which when this that these those it its not no new now still late one two three episode scheduled notes reporting'.split(' ')
);

const WORD = /[\p{L}\p{N}][\p{L}\p{N}'’.-]*/gu;
const isCap = (w: string) => /^\p{Lu}/u.test(w) && !GRAMMAR.has(w.toLowerCase());

/** Maximal runs of capitalised words in one title, with whether the run opens a clause. */
function capitalisedRuns(title: string): { text: string; initial: boolean }[] {
	const runs: { text: string; initial: boolean }[] = [];
	// A clause starts at the title's beginning and after a colon.
	for (const clause of title.split(/[:—–]\s+/)) {
		const words = clause.match(WORD) ?? [];
		let run: string[] = [];
		let start = 0;
		const flush = (end: number) => {
			if (run.length) runs.push({ text: run.join(' '), initial: start === 0 });
			run = [];
			void end;
		};
		words.forEach((w, i) => {
			const clean = w.replace(/[’']s$/, '').replace(/[.,;!?]+$/, '');
			if (isCap(clean)) {
				if (!run.length) start = i;
				run.push(clean);
			} else flush(i);
		});
		flush(words.length);
	}
	return runs;
}

export function sourceFacts(e: Evidence): Record<string, SourceFacts> {
	const out: Record<string, SourceFacts> = {};
	for (const s of e.sources) out[s.id] = { id: s.id, firstDate: null, firstEdition: null, lastDate: null, printed: 0, editionsPrinted: 0, quietSince: null, firstKnown: true };
	const seen = new Set<string>();
	for (const a of e.appearances) {
		const f = out[a.sourceId];
		if (!f) continue;
		if (f.firstDate === null || a.date < f.firstDate) { f.firstDate = a.date; f.firstEdition = a.editionNumber; }
		if (f.lastDate === null || a.date > f.lastDate) f.lastDate = a.date;
		f.printed += 1;
		const key = `${a.sourceId}:${a.editionNumber}`;
		if (!seen.has(key)) { seen.add(key); f.editionsPrinted += 1; }
	}
	for (const s of e.sources) {
		const f = out[s.id];
		if (e.window?.truncated && f.firstDate && f.firstDate === e.window.fromDate) f.firstKnown = false;
		if (e.window?.gaps?.length && f.firstEdition !== null && e.window.gaps.some((n) => n <= f.firstEdition!)) f.firstKnown = false;
		if (s.followed && f.lastDate && days(f.lastDate, e.now) >= QUIET_DAYS) f.quietSince = f.lastDate;
	}
	return out;
}

const slug = (t: string) => t.toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');

function build(id: string, label: string, basis: ThingBasis, hits: Appearance[]): Thing | null {
	const perSource: Record<string, number> = {};
	const ids = new Set<string>();
	let first = '9999', last = '0000';
	for (const a of hits) {
		if (ids.has(a.id)) continue;
		ids.add(a.id);
		perSource[a.sourceId] = (perSource[a.sourceId] ?? 0) + 1;
		if (a.date < first) first = a.date;
		if (a.date > last) last = a.date;
	}
	return { id, label, basis, sourceIds: Object.keys(perSource).sort(), appearanceIds: [...ids], firstDate: first, lastDate: last, perSource };
}

const qualifies = (t: Thing) => t.sourceIds.length >= THING_MIN_SOURCES && t.appearanceIds.length >= THING_MIN_PIECES;

/** Names that recur in printed titles. A name must be capitalised mid-clause somewhere, or it is only grammar. */
function namesInTitles(e: Evidence): Thing[] {
	const confirmed = new Set<string>();
	// A word that opens many clauses followed by many different words is how titles are phrased, not a name.
	const nextWords = new Map<string, Set<string>>();
	const midCap = new Set<string>();
	const parsed = e.appearances.map((a) => ({ a, runs: capitalisedRuns(a.title) }));
	for (const { runs } of parsed) {
		for (const run of runs) {
			const words = run.text.split(' ');
			if (run.initial && words.length > 1) (nextWords.get(words[0]) ?? nextWords.set(words[0], new Set()).get(words[0])!).add(words[1]);
			if (!run.initial) for (const w of words) midCap.add(w);
		}
	}
	const grammar = (w: string) => !midCap.has(w) && (nextWords.get(w)?.size ?? 0) >= 3;
	const runsBy = new Map<string, Appearance[]>();
	for (const { a, runs } of parsed) {
		for (const run of runs) {
			let words = run.text.split(' ');
			while (run.initial && words.length && grammar(words[0])) words = words.slice(1);
			if (!words.length) continue;
			const text = words.join(' ');
			if (!run.initial || words.length > 1 || words.length < run.text.split(' ').length) confirmed.add(text);
			const list = runsBy.get(text) ?? [];
			list.push(a);
			runsBy.set(text, list);
		}
	}
	const out: Thing[] = [];
	for (const [text, hits] of runsBy) {
		if (!confirmed.has(text)) continue;
		const t = build(`name:${slug(text)}`, text, 'name-in-titles', hits);
		if (t && qualifies(t)) out.push(t);
	}
	return out;
}

function statedTopics(e: Evidence): Thing[] {
	const by = new Map<string, Appearance[]>();
	for (const a of e.appearances) for (const topic of a.topics) by.set(topic, [...(by.get(topic) ?? []), a]);
	const out: Thing[] = [];
	for (const [topic, hits] of by) {
		const t = build(`topic:${slug(topic)}`, topic, 'stated-topic', hits);
		if (t && qualifies(t)) out.push(t);
	}
	return out;
}

function sharedCredits(e: Evidence): Thing[] {
	const by = new Map<string, Appearance[]>();
	for (const a of e.appearances) if (a.author) by.set(a.author, [...(by.get(a.author) ?? []), a]);
	const out: Thing[] = [];
	for (const [author, hits] of by) {
		const t = build(`credit:${slug(author)}`, author, 'shared-credit', hits);
		if (t && qualifies(t)) out.push(t);
	}
	return out;
}

/** Ask the paper about a word. The reader's own question; no storage needed. */
export function plant(e: Evidence, query: string): Thing | null {
	const q = query.trim();
	if (q.length < 2) return null;
	const re = new RegExp(`(^|[^\\p{L}\\p{N}])${q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\p{L}\\p{N}])`, 'iu');
	const hits = e.appearances.filter((a) => re.test(a.title) || re.test(a.author ?? '') || a.topics.some((t) => re.test(t)));
	if (!hits.length) return null;
	return build(`planted:${slug(q)}`, q, 'planted', hits);
}

export function deriveFacts(e: Evidence): Facts {
	const things = [...namesInTitles(e), ...statedTopics(e), ...sharedCredits(e)];
	// A topic and a name with the same words are one thing; keep the name.
	const names = new Set(things.filter((t) => t.basis !== 'stated-topic').map((t) => t.label.toLowerCase()));
	const kept = things.filter((t) => t.basis !== 'stated-topic' || !names.has(t.label.toLowerCase()));
	kept.sort((a, b) => b.sourceIds.length - a.sourceIds.length || b.appearanceIds.length - a.appearanceIds.length || a.id.localeCompare(b.id));
	const dates = e.appearances.map((a) => a.date).sort();
	return { sources: sourceFacts(e), things: kept, firstDate: dates[0] ?? null, lastDate: dates[dates.length - 1] ?? null };
}

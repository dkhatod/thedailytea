//
// Note model for the notebook study. Mark arithmetic lives in annotations.ts;
// kept and setAside are per-note judgements about shared annotations.
import type { StudyProperty } from './propertiesTypes';

// The note model is the public surface for notes and their annotations, so the
// mark arithmetic is re-exported here. Implementation lives in annotations.ts.
export {
	findMerge,
	forget,
	markCounts,
	mergeMark,
	park,
	parkedIds,
	pin,
	validParking
} from './annotations';
export type { MarkCounts, Parkable, Parking } from './annotations';

export interface StudyNote {
	properties?: StudyProperty[];
	createdAt?: string;
	updatedAt?: string;
	id: string;
	/** Persisted link identity; absent for study notes whose id is already stable. */
	linkId?: string | null;
	title: string;
	body: string;
	tags: string[];
	sources: string[];
	saved: boolean;
	/** Set once, when the note is started from an article. Never edited. */
	articleId?: string;
	/** Pinned to the top of the margin. */
	kept: string[];
	// The per-note set-aside list is persisted alongside this record but is
	// declared in annotations.ts (Parkable), because it is mark ordering rather
	// than note identity.
}

export const sourceNoteId = 'source-attention';
export function initialNotes(): StudyNote[] {
	return [
		{ id: sourceNoteId, title: 'Attention needs an ending', body: '', tags: ['attention'], sources: ['Attention needs an ending'], saved: false, kept: [] },
		{ id: 'stop', title: 'A stopping point', body: 'An ending gives an experience a shape. It also leaves room to respond.\n\n- Finish reading before collecting more.\n- Give an unfinished thought somewhere to land.\n\n> [!question] A question to return to\n> Is a stopping point a constraint, or an invitation?\n\nThis connects to [[Walking makes room for thought]].', tags: ['attention', 'learning'], sources: ['Attention needs an ending'], saved: true, kept: [] },
		{ id: 'walk', title: 'Walking makes room for thought', body: 'Walking changes the pace at which I notice things. I often return with a question rather than an answer.\n\nThe connection to [[A stopping point]] is the unclaimed space after an activity ends.\n\n> [!note] My own observation\n> The useful part is not how far I go, but what I stop trying to solve.', tags: ['attention', 'learning'], sources: ['The long way home'], saved: true, kept: [] },
		{ id: 'friction', title: 'Friction can protect intention', body: 'Not every extra step is a defect. A small pause can protect a deliberate choice.\n\n- Helpful friction makes a choice clear.\n- Unhelpful friction makes the same choice repeatedly.\n\nCompare [[A stopping point]].', tags: ['design'], sources: [], saved: true, kept: [] },
		{ id: 'map', title: 'Attention — a map of my thoughts', body: 'I am collecting ideas about the space between taking something in and making it my own.\n\n## Places to begin\n\n- [[A stopping point]]\n- [[Walking makes room for thought]]\n\n## A useful tension\n\n[[Friction can protect intention]] complicates the idea that convenience is always better.', tags: ['attention', 'map'], sources: [], saved: true, kept: [] }
	];
}

type QueryTerm = { field: string; value: string };

function parseQuery(query: string): { terms: QueryTerm[]; error: string } {
	const terms: QueryTerm[] = [];
	const tokens = query.match(/\[(?:[^\]" ]|\s|"[^"]*")*\]|(?:[^\s"\[\]]|"[^"]*")+/g) ?? [];
	if (tokens.join('').replace(/\s/g, '') !== query.replace(/\s/g, '')) return { terms, error: 'Unclosed quote or property filter.' };
	for (const token of tokens) {
		const property = token.startsWith('[');
		const raw = property ? token.slice(1, -1) : token;
		const colon = raw.indexOf(':');
		const field = colon < 0 ? (property ? raw : '') : raw.slice(0, colon);
		const value = colon < 0 ? (property ? '' : raw) : raw.slice(colon + 1);
		if ((!property && field && !['title', 'tag', 'kept'].includes(field)) || (colon >= 0 && !value) || (property && !field.trim())) return { terms, error: 'Use plain text, title:, tag:, [property] or [property:value]. Path, file, line and section filters are not supported.' };
		terms.push({ field: property ? `property:${normalise(field)}` : field, value: normalise(value.replace(/^"|"$/g, '')) });
	}
	return { terms, error: '' };
}

export function queryError(query: string): string { return parseQuery(query).error; }

function matchesTerms(note: StudyNote, terms: QueryTerm[]): boolean {
	const properties = note.properties ?? [];
	const haystack = normalise([note.title, note.body, ...note.tags, ...note.sources, ...properties.map(p => p.value)].join(' '));
	return terms.every(({ field, value }) => {
		if (field === 'title') return normalise(note.title).includes(value);
		if (field === 'tag') return note.tags.some(tag => normalise(tag) === value);
		// `kept:` holds a mark (highlight) id. The magnifier on a comment inserts it, so
		// the search finds the other notes that pinned the same passage. It is a system
		// token, not something to type, so it stays out of the search hints.
		if (field === 'kept') return note.kept.some((id) => normalise(id) === value);
		if (field.startsWith('property:')) {
			const name = field.slice(9);
			if (name === 'tags') return !value || note.tags.some(tag => normalise(tag) === value);
			if (name === 'sources') return !value || note.sources.some(source => normalise(source).includes(value));
			return properties.some(p => normalise(p.name) === name && (!value || normalise(p.value).includes(value)));
		}
		return haystack.includes(value);
	});
}

export function searchNotes(notes: StudyNote[], query: string): StudyNote[] {
	// Development-only linear scan; parse once, not once per note. No index claim.
	const parsed = parseQuery(query);
	return parsed.error ? [] : notes.filter(n => n.saved && matchesTerms(n, parsed.terms));
}

/**
 * Link suggestions put the note you are naming first: a title that starts with
 * the query beats a word start, which beats a title that merely contains it,
 * which beats a match found only in the body. Alphabetical order is a tiebreak,
 * never the reason a body match outranks a title match.
 */
export function rankForLink(notes: StudyNote[], query: string, limit = 3): StudyNote[] {
	const needle = normalise(query);
	return notes
		// You are linking by name, so a body match is noise: "Un" must find
		// "Untitled", never a note that happens to use the word "unfinished".
		.filter((note) => normalise(note.title).includes(needle))
		.map((note) => {
			const title = normalise(note.title);
			const score = title.startsWith(needle) ? 0 : title.split(' ').some((word) => word.startsWith(needle)) ? 1 : title.includes(needle) ? 2 : 3;
			return { note, score, length: title.length };
		})
		.sort((a, b) => a.score - b.score || a.length - b.length || a.note.title.localeCompare(b.note.title))
		.slice(0, limit)
		.map((entry) => entry.note);
}

export function matchesQuery(note: StudyNote, query: string): boolean {
	const parsed = parseQuery(query);
	return !parsed.error && matchesTerms(note, parsed.terms);
}

/** The comparison key for titles. Exported so an index and `sameTitle` cannot
 *  disagree about what counts as the same title. */
export function normalise(value: string): string {
	return value.normalize('NFKC').trim().replace(/\s+/g, ' ').toLocaleLowerCase();
}

export function sameTitle(a: string, b: string): boolean {
	return normalise(a) === normalise(b);
}

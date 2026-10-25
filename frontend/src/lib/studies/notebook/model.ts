export interface StudyNote {
	id: string;
	title: string;
	body: string;
	tags: string[];
	sources: string[];
	saved: boolean;
	kept: string[];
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

export function searchNotes(notes: StudyNote[], query: string): StudyNote[] {
	const terms = normalise(query).split(/\s+/).filter(Boolean);
	return notes.filter((n) => n.saved && matchesQuery(n, terms.join(' ')));
}

export function matchesQuery(note: StudyNote, query: string): boolean {
	const haystack = normalise([note.title, note.body, ...note.tags, ...note.sources].join(' '));
	return normalise(query).split(/\s+/).filter(Boolean).every((term) => haystack.includes(term));
}

function normalise(value: string): string {
	return value.normalize('NFKC').trim().replace(/\s+/g, ' ').toLocaleLowerCase();
}

export function sameTitle(a: string, b: string): boolean {
	return normalise(a) === normalise(b);
}

import type { Mark } from '../../reader/marks';
import type { StudyMark } from './fixtures';

/**
 * Mark arithmetic for the notebook study.
 *
 * A mark is one annotation with an optional comment, so a total and a comment
 * count are a set and a subset. They must never be added together. Kept and set
 * aside are per-note opinions about shared annotations, so they live on notes.
 */

export interface MarkCounts {
	total: number;
	commented: number;
	plain: number;
}

export function markCounts(marks: StudyMark[]): MarkCounts {
	const commented = marks.filter((mark) => Boolean(mark.note)).length;
	return { total: marks.length, commented, plain: marks.length - commented };
}

function touches(
	a: { blockIndex: number; startOffset: number; endOffset: number },
	b: { blockIndex: number; startOffset: number; endOffset: number }
): boolean {
	return a.blockIndex === b.blockIndex && b.startOffset <= a.endOffset && b.endOffset >= a.startOffset;
}

/** The existing mark a new range would fuse with, if any. */
export function findMerge(
	marks: StudyMark[],
	incoming: Omit<Mark, 'id'>,
	sourceId: string
): StudyMark | undefined {
	return marks.find((mark) => mark.sourceId === sourceId && touches(mark, incoming));
}

/**
 * Touching ranges become one mark, the way a paper marker works. The earlier
 * note survives; a second note is appended rather than lost.
 */
export function mergeMark(
	existing: StudyMark,
	incoming: Omit<Mark, 'id'>,
	blockText?: string
): StudyMark {
	const startOffset = Math.min(existing.startOffset, incoming.startOffset);
	const endOffset = Math.max(existing.endOffset, incoming.endOffset);
	const quote = blockText?.slice(startOffset, endOffset) ?? existing.quote;
	const notes = [...new Set([existing.note, incoming.note].map((text) => text?.trim()).filter(Boolean))] as string[];
	return {
		...existing,
		startOffset,
		endOffset,
		quote,
		// A comment never recolours the passage it was written on.
		colour: incoming.note ? existing.colour : incoming.colour,
		note: notes.length ? notes.join('\n\n') : null
	};
}

/** The two per-note lists that order shared annotations. */
export interface Parking {
	kept: string[];
	setAside: string[];
}

export interface Parkable {
	kept: string[];
	setAside?: string[];
}

/** Pin an annotation for this note. Pinning removes a set-aside opinion. */
export function pin(note: Parkable, id: string): Parking {
	const parked = note.setAside ?? [];
	return {
		kept: note.kept.includes(id) ? note.kept.filter((value) => value !== id) : [...note.kept, id],
		setAside: parked.filter((value) => value !== id)
	};
}

/** Send an annotation to the bottom for this note. Pinning wins over parking. */
export function park(note: Parkable, id: string): Parking {
	const parked = note.setAside ?? [];
	return {
		kept: note.kept.filter((value) => value !== id),
		setAside: parked.includes(id) ? parked.filter((value) => value !== id) : [...parked, id]
	};
}

/** Drop every per-note relationship to a deleted annotation. */
export function forget(note: Parkable, id: string): Parking {
	return {
		kept: note.kept.filter((value) => value !== id),
		setAside: (note.setAside ?? []).filter((value) => value !== id)
	};
}

/** The set-aside ids for a note. Callers never read the field themselves. */
export function parkedIds(note: Parkable): string[] {
	return note.setAside ?? [];
}

/** Storage guard: the persisted list must be absent or all strings. */
export function validParking(note: unknown): boolean {
	const parked = (note as Parkable | null | undefined)?.setAside;
	return parked === undefined || (Array.isArray(parked) && parked.every((value) => typeof value === 'string'));
}

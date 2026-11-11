/**
 * Drawing a mark in the margin (ADR-0014, docs/reader-rebuild-design.md (Stories and annotations)).
 *
 * A highlight is stored as an offset range inside one body block, so drawing it
 * is splitting one string into runs. Pure: the overlay renders the runs and
 * computes no text geometry of its own.
 *
 * Overlapping marks keep the first one. Text is never printed twice, which is
 * the one failure a reader would notice immediately.
 */

import type { BodyBlock } from '../layout/types';

/** The four inks the API keeps; anything else is a bug in the caller. */
export type MarkColour = 'amber' | 'sage' | 'sky' | 'rose';

export interface Mark {
	id: string;
	blockIndex: number;
	startOffset: number;
	endOffset: number;
	quote: string;
	colour: MarkColour | string;
	note: string | null;
}

/**
 * A block whose text can carry a mark: prose, a heading or a quote. A list, a
 * code block and an image are drawn, not annotated.
 */
export function isMarkable(block: BodyBlock): boolean {
	return block.kind === 'paragraph' || block.kind === 'heading' || block.kind === 'quote';
}

export interface Segment {
	text: string;
	/** Present when this run is inside a mark. */
	markId?: string;
	colour?: string;
}

export function segmentBlock(text: string, marks: Mark[]): Segment[] {
	// A range that now runs past the text means the text changed under the mark.
	// Clamping would highlight the wrong words, which is worse than not drawing
	// it: the quote is stored, so the mark can still be shown in a list.
	const usable = marks
		.filter(
			(mark) =>
				mark.startOffset >= 0 &&
				mark.endOffset > mark.startOffset &&
				mark.endOffset <= text.length
		)
		.sort((a, b) => a.startOffset - b.startOffset || b.endOffset - a.endOffset);

	const segments: Segment[] = [];
	let cursor = 0;
	for (const mark of usable) {
		// Overlap: the first mark wins, and its text is already inside `cursor`.
		if (mark.startOffset < cursor) continue;
		if (mark.startOffset > cursor) segments.push({ text: text.slice(cursor, mark.startOffset) });
		// A selection often ends on a space. Drawing it would underline the empty
		// rest of the line, so the space stays outside the mark.
		const raw = text.slice(mark.startOffset, mark.endOffset);
		const core = raw.trim();
		if (!core) {
			segments.push({ text: raw });
			cursor = mark.endOffset;
			continue;
		}
		const leading = raw.length - raw.trimStart().length;
		if (leading) segments.push({ text: raw.slice(0, leading) });
		segments.push({ text: core, markId: mark.id, colour: mark.colour });
		const trailing = raw.length - raw.trimEnd().length;
		if (trailing) segments.push({ text: raw.slice(raw.length - trailing) });
		cursor = mark.endOffset;
	}
	if (cursor < text.length) segments.push({ text: text.slice(cursor) });
	return segments;
}

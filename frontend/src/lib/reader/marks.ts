import type { BodyBlock } from '../layout/types';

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

export function isMarkable(block: BodyBlock): boolean {
	return block.kind === 'paragraph' || block.kind === 'heading' || block.kind === 'quote';
}

export interface Segment {
	text: string;
	markId?: string;
	colour?: string;
}

export function segmentBlock(text: string, marks: Mark[]): Segment[] {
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
		if (mark.startOffset < cursor) continue;
		if (mark.startOffset > cursor) segments.push({ text: text.slice(cursor, mark.startOffset) });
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

export function segmentItems(items: string[], marks: Mark[]): Segment[][] {
	const out: Segment[][] = items.map(() => []);
	const whole = segmentBlock(items.join(''), marks);
	const bounds: Array<{ start: number; end: number }> = [];
	let offset = 0;
	for (const item of items) {
		bounds.push({ start: offset, end: offset + item.length });
		offset += item.length;
	}
	let index = 0;
	let cursor = 0;
	for (const segment of whole) {
		const start = cursor;
		const end = cursor + segment.text.length;
		cursor = end;
		let at = start;
		while (index < bounds.length && at < end) {
			const bound = bounds[index];
			if (at >= bound.end) {
				index++;
				continue;
			}
			const takeEnd = Math.min(end, bound.end);
			const text = segment.text.slice(at - start, takeEnd - start);
			if (text) {
				out[index].push(segment.markId
					? { text, markId: segment.markId, colour: segment.colour }
					: { text });
			}
			at = takeEnd;
			if (at >= bound.end) index++;
		}
	}
	return out;
}

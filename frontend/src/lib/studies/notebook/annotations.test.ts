import { describe, expect, it } from 'vitest';
import { findMerge, forget, markCounts, mergeMark, park, pin, type Parkable } from './annotations';
import { initialMarks, type StudyMark } from './fixtures';

const blockText = 'A useful margin gives half-formed responses somewhere to land.';
const base: StudyMark = {
	sourceId: 'source-article',
	id: 'mark-a',
	blockIndex: 2,
	startOffset: 0,
	endOffset: 10,
	quote: blockText.slice(0, 10),
	colour: 'amber',
	note: null
};
const range = (startOffset: number, endOffset: number, note: string | null = null) => ({
	blockIndex: 2,
	startOffset,
	endOffset,
	quote: blockText.slice(startOffset, endOffset),
	colour: 'amber',
	note
});

describe('mark counting', () => {
	it('reports comments as a subset, never as a separate total', () => {
		const marks = initialMarks().filter((mark) => mark.sourceId === 'source-article');
		const counts = markCounts(marks);
		expect(counts.total).toBe(3);
		expect(counts.commented).toBe(2);
		expect(counts.plain).toBe(1);
		expect(counts.commented + counts.plain).toBe(counts.total);
	});
	it('counts nothing for no marks', () => {
		expect(markCounts([])).toEqual({ total: 0, commented: 0, plain: 0 });
	});
});

describe('merging touching ranges', () => {
	it('finds an overlapping or abutting range only in the same block', () => {
		expect(findMerge([base], range(5, 20), 'source-article')?.id).toBe('mark-a');
		expect(findMerge([base], range(10, 20), 'source-article')?.id).toBe('mark-a');
		expect(findMerge([base], range(11, 20), 'source-article')).toBeUndefined();
		expect(findMerge([base], { ...range(0, 10), blockIndex: 3 }, 'source-article')).toBeUndefined();
		expect(findMerge([base], range(0, 10), 'source-walk')).toBeUndefined();
	});
	it('fuses into one mark with the union range and a fresh quote', () => {
		const merged = mergeMark(base, range(5, 20), blockText);
		expect(merged.id).toBe('mark-a');
		expect(merged.startOffset).toBe(0);
		expect(merged.endOffset).toBe(20);
		expect(merged.quote).toBe(blockText.slice(0, 20));
	});
	it('keeps both comments rather than dropping one', () => {
		const merged = mergeMark({ ...base, note: 'First thought.' }, range(5, 20, 'Second thought.'), blockText);
		expect(merged.note).toBe('First thought.\n\nSecond thought.');
	});
	it('does not duplicate an identical comment', () => {
		const merged = mergeMark({ ...base, note: 'Same.' }, range(5, 20, 'Same.'), blockText);
		expect(merged.note).toBe('Same.');
	});
	it('promotes a comment-only mark to the highlight colour but keeps it when marking a comment', () => {
		const commentMark = { ...base, colour: 'comment' };
		expect(mergeMark(commentMark, range(5, 20), blockText).colour).toBe('amber');
		expect(mergeMark(base, { ...range(5, 20, 'x'), colour: 'comment' }, blockText).colour).toBe('amber');
	});
});

describe('per-note ordering of shared marks', () => {
	const note: Parkable = { kept: [], setAside: [] };
	it('keeps, brings back and never holds one note in both lists', () => {
		const kept = pin(note, 'mark-a');
		expect(kept).toEqual({ kept: ['mark-a'], setAside: [] });
		const parked = park({ ...note, ...kept }, 'mark-a');
		expect(parked).toEqual({ kept: [], setAside: ['mark-a'] });
		const back = park({ ...note, ...parked }, 'mark-a');
		expect(back).toEqual({ kept: [], setAside: [] });
	});
	it('pinning from the set-aside list removes the parked opinion', () => {
		const parked = park(note, 'mark-a');
		expect(pin({ ...note, ...parked }, 'mark-a')).toEqual({ kept: ['mark-a'], setAside: [] });
	});
	it('keeps notes without a set-aside list valid', () => {
		expect(park({ kept: [] }, 'mark-a')).toEqual({ kept: [], setAside: ['mark-a'] });
	});
	it('forgets every relationship when a mark is deleted', () => {
		expect(forget({ kept: ['mark-a', 'mark-b'], setAside: ['mark-a'] }, 'mark-a')).toEqual({ kept: ['mark-b'], setAside: [] });
	});
});

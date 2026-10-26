import { describe, expect, it } from 'vitest';
import { segmentBlock, type Mark } from './marks';

const mark = (startOffset: number, endOffset: number, id = 'm1'): Mark => ({ id, blockIndex: 0, startOffset, endOffset, quote: '', colour: 'amber', note: null });

describe('segmentBlock', () => {
	it('splits a block into plain and marked runs', () => {
		expect(segmentBlock('one two', [mark(0, 3)])).toEqual([
			{ text: 'one', markId: 'm1', colour: 'amber' },
			{ text: ' two' }
		]);
	});

	it('keeps a trailing space outside the mark so the underline stops at the word', () => {
		// The bug: a selection ending on a space underlined the rest of the line.
		expect(segmentBlock('one two three', [mark(4, 8)])).toEqual([
			{ text: 'one ' },
			{ text: 'two', markId: 'm1', colour: 'amber' },
			{ text: ' ' },
			{ text: 'three' }
		]);
	});

	it('keeps a leading space outside the mark too', () => {
		// ' two' — the range opens on the space before the word.
		expect(segmentBlock('one two', [mark(3, 7)])).toEqual([
			{ text: 'one' },
			{ text: ' ' },
			{ text: 'two', markId: 'm1', colour: 'amber' }
		]);
	});

	it('draws no mark at all when the range is only whitespace', () => {
		const segments = segmentBlock('one  two', [mark(3, 5)]);
		expect(segments.every((segment) => !segment.markId)).toBe(true);
		expect(segments.map((segment) => segment.text).join('')).toBe('one  two');
	});

	it('ignores a range that runs past the text', () => {
		expect(segmentBlock('one', [mark(1, 40)])).toEqual([{ text: 'one' }]);
	});
});

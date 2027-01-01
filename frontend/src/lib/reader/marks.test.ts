import { describe, expect, it } from 'vitest';
import { isMarkable, segmentBlock, segmentItems, type Mark } from './marks';

function mark(over: Partial<Mark> = {}): Mark {
	return {
		id: 'm1',
		blockIndex: 0,
		startOffset: 0,
		endOffset: 4,
		quote: 'text',
		colour: 'amber',
		note: null,
		...over
	};
}

describe('a paragraph with marks in it', () => {
	it('is one plain run when nothing is marked', () => {
		expect(segmentBlock('Nothing marked here', [])).toEqual([
			{ text: 'Nothing marked here' }
		]);
	});

	it('splits around a marked range', () => {
		expect(segmentBlock('one two three', [mark({ startOffset: 4, endOffset: 7 })])).toEqual([
			{ text: 'one ' },
			{ text: 'two', markId: 'm1', colour: 'amber' },
			{ text: ' three' }
		]);
	});

	it('handles a mark at the very start', () => {
		expect(segmentBlock('one two', [mark({ startOffset: 0, endOffset: 3 })])).toEqual([
			{ text: 'one', markId: 'm1', colour: 'amber' },
			{ text: ' two' }
		]);
	});

	it('handles a mark at the very end', () => {
		expect(segmentBlock('one two', [mark({ startOffset: 4, endOffset: 7 })])).toEqual([
			{ text: 'one ' },
			{ text: 'two', markId: 'm1', colour: 'amber' }
		]);
	});

	it('drops a range that cannot exist rather than drawing it wrong', () => {
		expect(segmentBlock('one two', [mark({ startOffset: 5, endOffset: 40 })])).toEqual([
			{ text: 'one two' }
		]);
		expect(segmentBlock('one two', [mark({ startOffset: 3, endOffset: 3 })])).toEqual([
			{ text: 'one two' }
		]);
	});

	it('keeps the first of two overlapping marks so text is never printed twice', () => {
		const segments = segmentBlock('abcdef', [
			mark({ id: 'first', startOffset: 1, endOffset: 4 }),
			mark({ id: 'second', startOffset: 3, endOffset: 5 })
		]);
		expect(segments.map((s) => s.text).join('')).toBe('abcdef');
		expect(segments.filter((s) => s.markId).map((s) => s.markId)).toEqual(['first']);
	});

	it('handles several marks in one paragraph, in order', () => {
		const segments = segmentBlock('one two three four', [
			mark({ id: 'b', startOffset: 12, endOffset: 16, colour: 'sky' }),
			mark({ id: 'a', startOffset: 4, endOffset: 7 })
		]);
		expect(segments.map((s) => s.text).join('')).toBe('one two three four');
		expect(segments.filter((s) => s.markId).map((s) => s.markId)).toEqual(['a', 'b']);
	});
});

describe('segmentBlock whitespace', () => {
	// A selection often ends on a space; drawing it underlined the empty rest of
	// the line, so the space stays outside the mark.
	it('stops the mark at the last word when the range ends on a space', () => {
		expect(segmentBlock('one two three', [mark({ startOffset: 4, endOffset: 8 })])).toEqual([
			{ text: 'one ' },
			{ text: 'two', markId: 'm1', colour: 'amber' },
			{ text: ' ' },
			{ text: 'three' }
		]);
	});

	it('leaves a leading space outside the mark', () => {
		expect(segmentBlock('one two', [mark({ startOffset: 3, endOffset: 7 })])).toEqual([
			{ text: 'one' },
			{ text: ' ' },
			{ text: 'two', markId: 'm1', colour: 'amber' }
		]);
	});

	it('draws nothing when the range is only whitespace', () => {
		const segments = segmentBlock('one  two', [mark({ startOffset: 3, endOffset: 5 })]);
		expect(segments.some((segment) => segment.markId)).toBe(false);
		expect(segments.map((segment) => segment.text).join('')).toBe('one  two');
	});
});

describe('a list of items marked by one concatenated range', () => {
	it('keeps the item boundaries and prints each marked slice once', () => {
		const items = ['First step', 'Second step'];
		const marked = mark({ startOffset: 10, endOffset: 16, quote: 'Second' });
		const result = segmentItems(items, [marked]);
		expect(result.map((segments) => segments.map((segment) => segment.text).join(''))).toEqual(items);
		expect(result.flat().filter((segment) => segment.markId).map((segment) => segment.text)).toEqual(['Second']);
	});

	it('allows a mark to cross from one item into the next', () => {
		const items = ['First', 'Second'];
		const marked = mark({ startOffset: 3, endOffset: 8, quote: 'stSec' });
		const result = segmentItems(items, [marked]);
		expect(result.flat().filter((segment) => segment.markId).map((segment) => segment.text)).toEqual(['st', 'Sec']);
	});
});

describe('which blocks a mark can anchor to', () => {
	it('takes prose, headings and quotes', () => {
		expect(isMarkable({ kind: 'paragraph', text: 'words' })).toBe(true);
		expect(isMarkable({ kind: 'heading', level: 2, text: 'A heading' })).toBe(true);
		expect(isMarkable({ kind: 'quote', text: 'A quote' })).toBe(true);
	});

	it('leaves the blocks that are drawn, not annotated', () => {
		expect(isMarkable({ kind: 'list', ordered: false, items: ['one'] })).toBe(false);
		expect(isMarkable({ kind: 'code', text: 'run --now' })).toBe(false);
		expect(isMarkable({ kind: 'image', url: 'https://x.test/a.png', alt: 'a' })).toBe(false);
	});
});

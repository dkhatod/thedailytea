import { describe, expect, it } from 'vitest';
import { blockText, highlightLineRuns, initialIsMarked, resolvePrintedPassage, type PrintedLineRange } from './printedPassage';

type AnyRecord = Record<string, unknown>;
const page = (n: number, primitives: AnyRecord[]) => ({ n, primitives });
const text = (itemId: string, groupId: string, lines: string[]) => ({
	type: 'text',
	item_id: itemId,
	group_id: groupId,
	lines: lines.map((text) => ({ text, width_px: 10 }))
});
const rows = (itemId: string, groupId: string, lines: string[]) => ({
	type: 'rows',
	item_id: itemId,
	group_id: groupId,
	lines: lines.map((text) => ({ text, width_px: 10 }))
});
const sourceBody = [
	{ kind: 'paragraph', text: 'The harbour board met on Tuesday. The harbour board met again.' },
	{ kind: 'list', ordered: false, items: ['First step', 'Second step'] },
	{ kind: 'paragraph', text: 'A note 🙂 follows the tide.' },
	{ kind: 'heading', level: 2, text: 'Why the ebb' }
];
const editionItems = [{ itemId: 'story', itemVersionId: 'v-old' }];
const target = (over: Partial<{ versionId: string; blockIndex: number; startOffset: number; endOffset: number }> = {}) => ({
	versionId: 'v-old', blockIndex: 0, startOffset: 0, endOffset: 11, ...over
});

describe('resolvePrintedPassage', () => {
	it('reconstructs one split block across lines and pages and maps the exact range', () => {
		const plan = {
			frame_id: 'a4',
			pages: [
				page(1, [text('story', 'body:0', ['The harbour board met on', 'Tuesday. The harbour board'])]),
				page(2, [text('story', 'body:0', ['met again.'])])
			]
		};
		const result = resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 38, endOffset: 51 }), sourceBody);
		expect(result.status).toBe('exact');
		if (result.status !== 'exact') return;
		expect(result.pageN).toBe(1);
		expect(result.fragments).toEqual([
			{ pageN: 1, primitiveIndex: 0, lineIndex: 1, start: 13, end: 26 }
		]);
		const runs = highlightLineRuns('Tuesday. The harbour board', result.fragments.filter((f) => f.pageN === 1 && f.primitiveIndex === 0 && f.lineIndex === 1));
		expect(runs.map((run) => run.text).join('')).toBe('Tuesday. The harbour board');
		expect(runs.find((run) => run.marked)?.text).toBe('harbour board');
	});

	it('uses block identity, not a repeated quote, so the second block maps only to its own primitive', () => {
		const plan = {
			pages: [
				page(1, [text('story', 'body:0', ['The harbour board met on', 'Tuesday. The harbour board', 'met again.'])]),
				page(2, [text('story', 'body:3', ['Why the ebb'])])
			]
		};
		const repeated = resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 38, endOffset: 51 }), sourceBody);
		expect(repeated.status).toBe('exact');
		if (repeated.status === 'exact') {
			expect(repeated.fragments.every((f) => f.pageN === 1 && f.primitiveIndex === 0)).toBe(true);
		}
		const heading = resolvePrintedPassage(plan, editionItems, target({ blockIndex: 3, startOffset: 0, endOffset: 11 }), sourceBody);
		expect(heading.status).toBe('exact');
		if (heading.status === 'exact') expect(heading.pageN).toBe(2);
	});

	it('maps list rows without inventing separators and refuses a range shifted by an emoji substitution', () => {
		const listPlan = { pages: [page(1, [rows('story', 'body:1', ['First step', 'Second step'])])] };
		const list = resolvePrintedPassage(listPlan, editionItems, target({ blockIndex: 1, startOffset: 10, endOffset: 21 }), sourceBody);
		expect(list.status).toBe('exact');
		if (list.status === 'exact') {
			expect(list.fragments).toEqual([{ pageN: 1, primitiveIndex: 0, lineIndex: 1, start: 0, end: 11 }]);
			expect(highlightLineRuns('Second step', list.fragments.filter((f) => f.lineIndex === 1)).find((run) => run.marked)?.text).toBe('Second step');
		}
		const emojiPlan = {
			pages: [
				page(1, [text('story', 'body:2', ['A note ? follows the']), text('story', 'body:2', ['tide.'])])
			]
		};
		const substituted = resolvePrintedPassage(emojiPlan, editionItems, target({ blockIndex: 2, startOffset: 10, endOffset: 21 }), sourceBody);
		expect(substituted).toEqual({ status: 'unavailable', reason: 'unverifiable-print' });
		const exactEmoji = {
			pages: [page(1, [text('story', 'body:2', ['A note 🙂 follows the tide.'])])]
		};
		const drawn = resolvePrintedPassage(exactEmoji, editionItems, target({ blockIndex: 2, startOffset: 10, endOffset: 21 }), sourceBody);
		expect(drawn.status).toBe('exact');
		if (drawn.status === 'exact') {
			expect(highlightLineRuns('A note 🙂 follows the tide.', drawn.fragments).find((r) => r.marked)?.text).toBe('follows the');
		}
	});

	it('maps a chrome-heavy stored block 29 to its printed body:29, not an earlier stored block', () => {
		const chromeHeavy = Array.from({ length: 30 }, (_, index) =>
			index === 29
				? { kind: 'paragraph', text: 'The lighthouse keeper logged the tide at dawn.' }
				: { kind: 'paragraph', text: `Page furniture ${index}.` }
		);
		const plan = {
			pages: [
				page(1, [
					text('story', 'body:0', ['Page furniture 0.']),
					text('story', 'body:29', ['The lighthouse keeper logged the', 'tide at dawn.'])
				])
			]
		};
		const result = resolvePrintedPassage(plan, editionItems, target({ blockIndex: 29, startOffset: 4, endOffset: 14 }), chromeHeavy);
		expect(result.status).toBe('exact');
		if (result.status !== 'exact') return;
		expect(result.pageN).toBe(1);
		expect(result.fragments).toEqual([{ pageN: 1, primitiveIndex: 1, lineIndex: 0, start: 4, end: 14 }]);
		expect(highlightLineRuns('The lighthouse keeper logged the', result.fragments.filter((f) => f.primitiveIndex === 1 && f.lineIndex === 0)).find((run) => run.marked)?.text).toBe('lighthouse');
		expect(resolvePrintedPassage(plan, editionItems, target({ blockIndex: 21, startOffset: 0, endOffset: 4 }), chromeHeavy)).toEqual({ status: 'unavailable', reason: 'not-in-frame' });
	});

	it('reconstructs a drop-cap block from initial_text and the carved lines and maps the cap and text', () => {
		const dropCapBody = [{ kind: 'paragraph', text: 'The lighthouse keeper logged the tide at dawn.' }];
		const plan = {
			pages: [
				page(1, [
					{
						...text('story', 'body:0', ['he lighthouse keeper logged']),
						initial_text: 'T',
						initial_lines: 3
					}
				]),
				page(2, [text('story', 'body:0', ['the tide at dawn.'])])
			]
		};
		const result = resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 4, endOffset: 14 }), dropCapBody);
		expect(result.status).toBe('exact');
		if (result.status !== 'exact') return;
		expect(result.pageN).toBe(1);
		expect(result.fragments).toEqual([{ pageN: 1, primitiveIndex: 0, lineIndex: 0, start: 3, end: 13 }]);
		expect(highlightLineRuns('he lighthouse keeper logged', result.fragments.filter((f) => f.lineIndex === 0)).find((run) => run.marked)?.text).toBe('lighthouse');

		const withInitial = resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 0, endOffset: 3 }), dropCapBody);
		expect(withInitial.status).toBe('exact');
		if (withInitial.status !== 'exact') return;
		expect(withInitial.fragments).toEqual([
			{ pageN: 1, primitiveIndex: 0, start: 0, end: 1, initial: true },
			{ pageN: 1, primitiveIndex: 0, lineIndex: 0, start: 0, end: 2 }
		]);
		expect(highlightLineRuns('he lighthouse keeper logged', withInitial.fragments.filter((f) => f.lineIndex === 0)).find((run) => run.marked)?.text).toBe('he');

		const onlyInitial = resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 0, endOffset: 1 }), dropCapBody);
		expect(onlyInitial).toEqual({
			status: 'exact',
			pageN: 1,
			fragments: [{ pageN: 1, primitiveIndex: 0, start: 0, end: 1, initial: true }]
		});
		expect(resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 0, endOffset: 11 }), [{ kind: 'paragraph', text: 'Wrong opening.' }])).toEqual({ status: 'unavailable', reason: 'unverifiable-print' });
	});

	it('marks the carved initial through one shared predicate and refuses both discriminators at once', () => {
		expect(initialIsMarked('T', [{ pageN: 1, primitiveIndex: 0, start: 0, end: 1, initial: true }])).toBe(true);
		expect(initialIsMarked('T', [{ pageN: 1, primitiveIndex: 0, lineIndex: 0, start: 0, end: 1 }])).toBe(false);
		expect(initialIsMarked('T', null)).toBe(false);
		const both: PrintedLineRange = {
			pageN: 1,
			primitiveIndex: 0,
			lineIndex: 0,
			start: 0,
			end: 1,
			// @ts-expect-error A carved initial is not one of the primitive's printed lines.
			initial: true
		};
		expect(both.pageN).toBe(1);
	});

	it('refuses a corrected version, an omitted frame, unverifiable whitespace and out-of-range offsets', () => {
		const plan = { pages: [page(1, [text('story', 'body:0', ['The harbour board met on', 'Tuesday. The harbour board', 'met again.'])])] };
		expect(resolvePrintedPassage(plan, editionItems, target({ versionId: 'v-new' }), sourceBody)).toEqual({ status: 'unavailable', reason: 'version-not-in-edition' });
		expect(resolvePrintedPassage({ pages: [page(1, [text('story', 'body:3', ['Why the ebb'])])] }, editionItems, target({ blockIndex: 0 }), sourceBody)).toEqual({ status: 'unavailable', reason: 'not-in-frame' });
		const collapsedSource = [{ kind: 'paragraph', text: 'two  spaces' }];
		expect(resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 0, endOffset: 3 }), collapsedSource)).toEqual({ status: 'unavailable', reason: 'unverifiable-print' });
		expect(resolvePrintedPassage(plan, editionItems, target({ blockIndex: 0, startOffset: 5, endOffset: 999 }), sourceBody)).toEqual({ status: 'unavailable', reason: 'range-outside' });
		expect(blockText(sourceBody[1])).toBe('First stepSecond step');
	});
});

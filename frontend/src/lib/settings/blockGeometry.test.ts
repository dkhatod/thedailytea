import { describe, expect, it } from 'vitest';
import { DERIVED, type Block, type Layout } from '../paper/layout';
import {
	carryResolved,
	chooseGeometry,
	derivedLabel,
	derivedNote,
	derivedSentence,
	fieldValue,
	isChosen,
	isSized,
	printedLook,
	printedWidth
} from './blockGeometry';

/** A block as a fixture writes it: the style alone, nothing derived. */
const lead = (extra: Partial<Block> = {}): Block => ({ key: 'lead', style: 'lead', max: 1, ...extra });

/** The server's answer for that block (ADR-0076): story, and automatic geometry. */
const resolvedLead = (): Partial<Block> => ({
	resolved: { look: 'story', width: 'auto', height: 'auto', because: 'style:lead' }
});

describe('what a block prints as', () => {
	it('names the look the server resolved for a block that chose none', () => {
		expect(printedLook(lead(resolvedLead()))).toBe('story');
		expect(printedWidth(lead(resolvedLead()))).toBe('auto');
	});

	it('says the composer decides when the server has not said', () => {
		// The surface cannot see item kinds, so it must not guess a look: `auto`
		// is true — the composer picks from the items it places.
		expect(printedLook(lead())).toBe('auto');
		expect(printedWidth(lead())).toBe('auto');
	});

	it('keeps a look the reader chose', () => {
		expect(printedLook(lead({ look: 'tile' }))).toBe('tile');
	});

	it('offers a size only on a look of whole entries', () => {
		expect(isSized(lead(resolvedLead()))).toBe(false);
		expect(isSized(lead({ resolved: { look: 'tile', width: 'auto', height: 'auto' } }))).toBe(true);
		expect(isSized(lead({ look: 'contents' }))).toBe(true);
	});

	it('leaves a server-sent default out of the chosen keys', () => {
		const block = lead(resolvedLead());
		expect(isChosen(block, 'look')).toBe(false);
		expect(fieldValue(block, 'look')).toBe(DERIVED);
		expect(fieldValue(block, 'width')).toBe(DERIVED);
		expect(fieldValue({ ...block, width: 'half' }, 'width')).toBe('half');
	});
});

describe('the row note', () => {
	it('names the look and the width a silent block prints at', () => {
		expect(derivedNote(lead(resolvedLead()))).toBe('prints as Story · automatic width');
	});

	it('says only what the block left to the composer', () => {
		expect(derivedNote(lead({ ...resolvedLead(), look: 'tile' }))).toBe('automatic width');
		expect(derivedNote(lead({ ...resolvedLead(), width: 'full' }))).toBe('prints as Story');
		expect(derivedNote(lead({ ...resolvedLead(), look: 'tile', width: 'full' }))).toBe('');
	});

	it('does not invent a look when the server sent none', () => {
		expect(derivedNote(lead())).toBe('prints as Automatic · automatic width');
	});
});

describe('choosing and returning to the paper’s answer', () => {
	it('stores the value the reader picked', () => {
		const block = lead(resolvedLead());
		chooseGeometry(block, 'look', 'tile');
		expect(block.look).toBe('tile');
	});

	it('deletes the key, rather than writing the derived value in', () => {
		const block = lead({ look: 'tile', width: 'full', height: 'half' });
		chooseGeometry(block, 'look', DERIVED);
		chooseGeometry(block, 'width', DERIVED);
		chooseGeometry(block, 'height', DERIVED);
		// A stored default would freeze today's answer into every saved paper.
		expect('look' in block).toBe(false);
		expect('width' in block).toBe(false);
		expect('height' in block).toBe(false);
	});

	it('leaves a block that never chose anything without the keys', () => {
		const block = lead();
		chooseGeometry(block, 'look', DERIVED);
		expect(block).toEqual({ key: 'lead', style: 'lead', max: 1 });
	});
});

describe('the words the panel uses', () => {	it('names the resting option, and what it prints as', () => {
		expect(derivedLabel(lead(resolvedLead()), 'look')).toBe('No choice — the paper prints Story');
		expect(derivedLabel(lead(), 'look')).toBe('No choice — the paper decides');
		expect(derivedLabel(lead(resolvedLead()), 'width')).toBe(
			'No choice — the composer chooses the width'
		);
		expect(derivedLabel(lead(resolvedLead()), 'height')).toBe(
			'No choice — the entries decide the height'
		);
	});

	it('states each derived field in one sentence, without promising a span', () => {
		expect(derivedSentence(lead(resolvedLead()), 'look')).toBe(
			'Prints as Story. The page may still narrow it.'
		);
		expect(derivedSentence(lead(), 'look')).toBe('The composer picks the look the items suit.');
		expect(derivedSentence(lead(resolvedLead()), 'width')).toBe(
			'Automatic: the composer chooses the width.'
		);
		expect(derivedSentence(lead(resolvedLead()), 'height')).toBe(
			'As needed: the entries decide how tall it is.'
		);
	});
});

describe('carrying the server’s answer across a save', () => {
	const layoutOf = (block: Block): Layout => ({
		schema: 3,
		name: 'The daily tea',
		sections: [{ key: 'front', title: 'Front', pages: 1, blocks: [block] }]
	});
	const saved = layoutOf(lead(resolvedLead()));

	it('keeps the answer a written layout does not repeat', () => {
		const written = layoutOf({ key: 'lead', style: 'lead', max: 3 });
		const carried = carryResolved(saved, written);
		expect(carried.sections[0].blocks?.[0]?.resolved?.look).toBe('story');
	});

	it('does not lend an answer to a block that reused the key for another role', () => {
		const replaced = layoutOf({ key: 'lead', style: 'panel', max: 1 });
		expect(carryResolved(saved, replaced).sections[0].blocks?.[0]?.resolved).toBeUndefined();
	});

	it('does not lend an answer to another style of the same key', () => {
		const mediaOf = (media: string): Layout =>
			layoutOf({ key: 'lead', style: 'panel', max: 1, selection: { media } });
		const video = carryResolved(mediaOf('video'), mediaOf('audio'));
		expect(video.sections[0].blocks?.[0]?.resolved).toBeUndefined();
	});

	it('leaves an answer the new layout already carries', () => {
		const fresh = layoutOf({
			key: 'lead',
			style: 'lead',
			max: 1,
			resolved: { look: 'brief', width: 'auto', height: 'auto' }
		});
		expect(carryResolved(saved, fresh).sections[0].blocks?.[0]?.resolved?.look).toBe('brief');
	});
});

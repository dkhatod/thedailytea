import { describe, expect, it } from 'vitest';
import { DERIVED, type Block, type Layout } from '../paper/layout';
import {
	chooseGeometry,
	derivedLabel,
	derivedNote,
	derivedSentence,
	fieldValue,
	isChosen,
	isSized,
	lookClaim,
	printedLook,
	printedWidth
} from './blockGeometry';

/** A block as a fixture writes it: the style alone, nothing derived. */
const lead = (extra: Partial<Block> = {}): Block => ({ key: 'lead', style: 'lead', max: 1, ...extra });

/** The server's answer for that block (ADR-0076): story, and automatic geometry. */
const resolvedLead = (): Partial<Block> => ({
	resolved: { look: 'story', width: 'auto', height: 'auto', because: 'style:lead' }
});

/** A block whose selection pins one kind: the answer holds only if it prints (Q63). */
const pinned = (kind: string, look: string): Partial<Block> => ({
	resolved: { look, width: 'auto', height: 'auto', because: `selection-pins:${kind}` }
});

/** The server declining to name a geometry, with the reason it cannot (Q65). */
const declined = (because: 'depends-on-items' | 'nothing-to-print'): Partial<Block> => ({
	resolved: { look: null, width: null, height: null, because }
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
		expect(
			isSized(
				lead({ resolved: { look: 'tile', width: 'auto', height: 'auto', because: 'explicit' } })
			)
		).toBe(true);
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

/**
 * Q65: the surface reads `because` to say how much the answer is worth. A pinned
 * look is a conditional — the composer reads the kinds of the items it placed, not
 * the kinds the selection names — and a declined one has to say why.
 */
describe('how much the answer is worth', () => {
	it('reads each because value as one kind of claim', () => {
		expect(lookClaim(lead(resolvedLead())).kind).toBe('stated');
		expect(lookClaim(lead(pinned('video', 'tile'))).kind).toBe('pinned');
		expect(lookClaim(lead(declined('depends-on-items'))).kind).toBe('items');
		expect(lookClaim(lead(declined('nothing-to-print'))).kind).toBe('nothing');
		// A payload from before the answer carried a reason is read as a decline:
		// the words are the same ones a reader saw yesterday.
		expect(lookClaim(lead()).kind).toBe('items');
	});

	it('never prints a conditional as a flat “prints as”', () => {
		const conditional = lead(pinned('video', 'tile'));
		expect(derivedNote(conditional)).toBe('prints as Covers if it prints · automatic width');
		expect(derivedNote(conditional)).toContain('if it prints');
		expect(derivedLabel(conditional, 'look')).toBe('No choice — prints as Covers if it prints');
		expect(derivedSentence(conditional, 'look')).toBe(
			'Prints as Covers if it prints: the paper picks from the items it finds.'
		);
		// A fact still reads as a fact: the condition belongs to the pin alone.
		expect(derivedNote(lead(resolvedLead()))).not.toContain('if it prints');
	});

	it('says why it cannot name a look the day’s items decide', () => {
		const open = lead(declined('depends-on-items'));
		expect(printedLook(open)).toBe('auto');
		expect(derivedLabel(open, 'look')).toBe('No choice — the paper decides');
		expect(derivedSentence(open, 'look')).toBe('The composer picks the look the items suit.');
	});

	it('says a block that can print nothing prints nothing', () => {
		// `max: 0` is a bound, not a prediction: “the paper decides” would promise a
		// look on a slot that never fills.
		const barren = lead(declined('nothing-to-print'));
		expect(derivedNote(barren)).toBe('prints nothing · automatic width');
		expect(derivedLabel(barren, 'look')).toBe('No choice — this block prints nothing');
		expect(derivedSentence(barren, 'look')).toBe('Prints nothing: this block allows no items.');
	});
});

import { describe, expect, it } from 'vitest';
import { mutedColour, textTone, type Primitive } from './page-plan';

/**
 * The reader's two colour decisions (plan §2.10, page kit §6): which palette slot a
 * text primitive draws in, and what a muted ink is. Both are decided here, not in a
 * component, so a shot and a test read the same rule.
 */

function primitive(role: Primitive['role'], tone?: Primitive['tone']): Primitive {
	return { type: 'text', x_px: 0, y_px: 0, w_px: 10, h_px: 10, role, tone };
}

describe('textTone', () => {
	it('draws a furniture label and a note in the accent', () => {
		expect(textTone(primitive('label'))).toBe('accent');
		expect(textTone(primitive('note'))).toBe('accent');
	});

	it('draws the words a reader reads in the ink', () => {
		expect(textTone(primitive('body'))).toBe('ink');
		expect(textTone(primitive('title'))).toBe('ink');
		expect(textTone(primitive('credit'))).toBe('ink');
	});

	it('lets the plan state the slot: a summary the style mutes is soft, not gold', () => {
		expect(textTone(primitive('label', 'soft'))).toBe('soft');
		expect(textTone(primitive('body', 'soft'))).toBe('soft');
		expect(textTone(primitive('body', 'accent'))).toBe('accent');
	});

	it('reads chalk and ink as the page own readable ink', () => {
		// A stock cover states `chalk`; the page has already resolved ink for its ground.
		expect(textTone(primitive('title', 'chalk'))).toBe('ink');
		expect(textTone(primitive('title', 'ink'))).toBe('ink');
	});
});

describe('mutedColour', () => {
	it('keeps the page own ink and lowers its strength', () => {
		expect(mutedColour('#1b221f')).toBe('#1b221f9e');
	});

	it('takes a strength, and 1 keeps the ink whole', () => {
		expect(mutedColour('#000000', 1)).toBe('#000000ff');
		expect(mutedColour('#ffffff', 0.5)).toBe('#ffffff80');
	});

	it('leaves a colour it cannot read alone, rather than inventing one', () => {
		expect(mutedColour('color-mix(in srgb, #000 50%, #fff)')).toBe(
			'color-mix(in srgb, #000 50%, #fff)'
		);
	});
});

import { describe, expect, it } from 'vitest';
import {
	accentOn,
	matOn,
	mutedColour,
	headingLevel,
	ruleTone,
	textTone,
	frameOf,
	type Palette,
	type ReaderPagePlan,
	type ReaderPrimitive
} from './page-plan';

/**
 * The reader's two colour decisions (plan §2.10, page kit §6): which palette slot a
 * text primitive draws in, and what a muted ink is. Both are decided here, not in a
 * component, so a shot and a test read the same rule.
 */

function primitive(role: ReaderPrimitive['role'], tone?: ReaderPrimitive['tone']): ReaderPrimitive {
	return { type: 'text', x_px: 0, y_px: 0, w_px: 10, h_px: 10, role, tone };
}

function drawn(role: ReaderPrimitive['role'], tone?: ReaderPrimitive['tone']): ReaderPrimitive {
	return { type: 'rule', x_px: 0, y_px: 0, w_px: 300, h_px: 1, role, tone };
}

/** The Paper Look's palette: the one Look whose stock is dark and whose sheet is cream. */
const PAPER: Palette = {
	stock: '#31423a',
	accent: '#e0b26a',
	accent_paper: '#876223',
	paper: '#f2eee4',
	ink: '#1b221f',
	chalk: '#efe9db',
	soft: '#5b6e57',
	mat: '#e5ddcd',
	mat_stock: '#7d857a'
};

// WCAG 2.1 relative luminance, so a test can prove the floor the owner asked for (§6c).
function luminance(hex: string): number {
	const [r, g, b] = [1, 3, 5].map((at) => {
		const channel = Number.parseInt(hex.slice(at, at + 2), 16) / 255;
		return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
	});
	return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function ratio(one: string, other: string): number {
	const [hi, lo] = [luminance(one), luminance(other)].sort((a, b) => b - a);
	return (hi + 0.05) / (lo + 0.05);
}

/** A translucent hex over its ground, as the browser composites it. */
function over(hex: string, ground: string): string {
	const share = Number.parseInt(hex.slice(7, 9), 16) / 255;
	return [1, 3, 5]
		.map((at) => {
			const fg = Number.parseInt(hex.slice(at, at + 2), 16);
			const bg = Number.parseInt(ground.slice(at, at + 2), 16);
			return Math.round(fg * share + bg * (1 - share))
				.toString(16)
				.padStart(2, '0');
		})
		.reduce((all, pair) => all + pair, '#');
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

	it('draws a stated chalk as chalk: type over art is the palette light ink', () => {
		// Cover A: the composer states `chalk` for a masthead on a photograph, and folding it
		// back to `ink` printed the masthead invisibly (round 3). The stated slot wins; the
		// house pages state `ink`, so nothing they draw moves.
		expect(textTone(primitive('title', 'chalk'))).toBe('chalk');
		expect(textTone(primitive('title', 'ink'))).toBe('ink');
		// A stock cover's own words still resolve to the pane's light ink through the palette.
		expect(textTone(primitive('masthead', 'paper'))).toBe('paper');
	});
});

describe('mutedColour', () => {
	it('keeps the page own ink and lowers its strength', () => {
		// 0.68, not 0.62: the owner's floor is 4.5 and 0.62 composites to 4.34 on cream (§6c).
		expect(mutedColour('#1b221f')).toBe('#1b221fad');
	});

	it('mutes to a colour that still reads on the cream sheet', () => {
		expect(ratio(over(mutedColour('#1b221f'), '#f2eee4'), '#f2eee4')).toBeGreaterThanOrEqual(4.5);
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

describe('accentOn', () => {
	it('keeps the light gold on the dark stock: the cover does not move', () => {
		expect(accentOn(PAPER, PAPER.stock)).toBe('#e0b26a');
	});

	it('takes the sheet accent on the cream sheet (ADR-0088 §6c, 4.77:1)', () => {
		expect(accentOn(PAPER, PAPER.paper)).toBe('#876223');
		expect(ratio(accentOn(PAPER, PAPER.paper), PAPER.paper)).toBeGreaterThanOrEqual(4.5);
	});

	it('keeps the accent a plan stored before the field existed states', () => {
		const old = { ...PAPER, accent_paper: undefined };
		expect(accentOn(old, PAPER.paper)).toBe('#e0b26a');
	});

	it('keeps an accent that already reads on the sheet', () => {
		const grid = { ...PAPER, accent: '#3c5680', accent_paper: '#3c5680' };
		expect(accentOn(grid, '#efe9db')).toBe('#3c5680');
	});

	it('does not trust a sheet accent that cannot read there', () => {
		const bad = { ...PAPER, accent_paper: '#ffe9a8' };
		expect(accentOn(bad, PAPER.paper)).toBe('#e0b26a');
	});

	it('leaves a colour it cannot read alone, rather than inventing one', () => {
		const named = { ...PAPER, accent: 'navy', accent_paper: 'navy' };
		expect(accentOn(named, PAPER.paper)).toBe('navy');
	});
});

describe('matOn', () => {
	it('reads the pale slot for the page ground', () => {
		expect(matOn(PAPER, PAPER.paper)).toBe('#e5ddcd');
		expect(matOn(PAPER, PAPER.stock)).toBe('#7d857a');
	});

	it('never resolves to the muted ink', () => {
		expect(matOn(PAPER, PAPER.paper)).not.toBe(PAPER.soft);
		expect(luminance(matOn(PAPER, PAPER.stock))).toBeGreaterThan(luminance(PAPER.stock));
	});

	it('keeps an old plan on its ground rather than inventing a colour', () => {
		const old = { ...PAPER, mat: null, mat_stock: null };
		expect(matOn(old, old.paper)).toBe(old.paper);
		expect(matOn(old, old.stock)).toBe(old.stock);
	});
});

describe('ruleTone', () => {
	it('draws a rule in the slot the plan states', () => {
		expect(ruleTone(drawn('rule', 'ink'))).toBe('ink');
		expect(ruleTone(drawn('rule', 'accent'))).toBe('accent');
		expect(ruleTone(drawn('rule', 'soft'))).toBe('soft');
		expect(ruleTone(drawn('rule', 'mat'))).toBe('mat');
	});

	it('draws a stated chalk rule as chalk: a cream rule on a dark ground', () => {
		// DT1: the list omitted chalk, so a cover's cream rules drew ink. The stated slot wins.
		expect(ruleTone(drawn('rule', 'chalk'))).toBe('chalk');
	});

	it('draws a rule that states no tone in the ink', () => {
		expect(ruleTone(drawn('rule'))).toBe('ink');
	});
});

describe('headingLevel', () => {
	it('draws each heading role as a heading element', () => {
		expect(headingLevel('masthead')).toBe(1);
		expect(headingLevel('title')).toBe(2);
		expect(headingLevel('heading')).toBe(3);
	});

	it('does not turn a label or a picture into a heading', () => {
		expect(headingLevel('label')).toBeNull();
		expect(headingLevel('picture')).toBeNull();
		expect(headingLevel('numeral')).toBeNull();
	});
});

describe('frameOf', () => {
	const plan = (over: Partial<ReaderPagePlan>): ReaderPagePlan => ({
		schema_version: '16',
		edition_id: 'fixture',
		frame_id: 'a4',
		palette: PAPER,
		pages: [{ n: 1, role: 'body', primitives: [] }],
		...over
	});

	it('reads the frame box the plan carries for a data-only frame', () => {
		expect(
			frameOf(plan({ frame_id: 'tabloid', frame_box: { width_px: 1000, height_px: 1414 } }))
		).toEqual({ width_px: 1000, height_px: 1414 });
	});

	it('keeps a frozen plan at its style frame box from the generated export', () => {
		expect(frameOf(plan({ frame_id: 'a4' }))).toEqual({ width_px: 794, height_px: 1123 });
		expect(frameOf(plan({ frame_id: 'phone' }))).toEqual({ width_px: 390, height_px: 844 });
	});

	it('measures an unknown legacy frame from its primitives when no box is stated', () => {
		const measured = plan({
			frame_id: 'custom',
			pages: [
				{
					n: 1,
					role: 'body',
					primitives: [
						{ type: 'rule', x_px: 4, y_px: 6, w_px: 300, h_px: 2, role: 'rule' }
					]
				}
			]
		});
		expect(frameOf(measured)).toEqual({ width_px: 304, height_px: 8 });
	});
});

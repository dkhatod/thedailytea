import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import LookPicker from './LookPicker.svelte';
import SpanPicker from './SpanPicker.svelte';
import { HEIGHT_CHOICES, LOOK_CHOICES, WIDTH_CHOICES } from '../paper/layout';

/**
 * The menus are drawings, not words (TASK-DK0105).
 *
 * A test can see three things a screenshot cannot: that a choice is drawn at
 * all, that its hint is text a screen reader reaches (never a `title`), and that
 * the drawing says the same span the composer will use.
 */
const picker = (value: string, axis: 'width' | 'height') =>
	render(axis === 'width' ? SpanPicker : SpanPicker, {
		props: {
			name: `blocks.0.${axis}`,
			value,
			label: 'Lead story',
			axis,
			choices: axis === 'width' ? WIDTH_CHOICES : HEIGHT_CHOICES,
			onchange: () => {}
		}
	}).body;

/** The rendered tile for one choice: its drawing, its name and its hint. */
function tile(page: string, label: string): string {
	const at = page.indexOf(`>${label}</span>`);
	expect(at, `${label} is drawn`).toBeGreaterThan(-1);
	return page.slice(page.lastIndexOf('<label', at), page.indexOf('</label>', at));
}

describe('the look menu', () => {
	const page = render(LookPicker, {
		props: { name: 'blocks.0.look', value: 'tile', label: 'Lead story', onchange: () => {} }
	}).body;

	it('draws one tile per look, and no choice is a word alone', () => {
		for (const choice of LOOK_CHOICES) {
			expect(page).toContain(`data-look="${choice.value}"`);
			expect(page).toContain(choice.label);
		}
	});

	it('says the hint as text, not as an invisible title', () => {
		expect(page).not.toContain('title="A grid of pictures');
		expect(page).not.toMatch(/title=/);
		// The chosen look's sentence prints under the menu.
		expect(page).toContain('A grid of pictures');
	});

	it('describes every radio with its own hint, so the words are reachable', () => {
		for (const choice of LOOK_CHOICES) {
			expect(page).toContain(`aria-describedby="blocks.0.look-hint-${choice.value}"`);
			expect(page).toContain(`id="blocks.0.look-hint-${choice.value}"`);
		}
	});

	it('checks the reader’s choice and nothing else', () => {
		expect(page.match(/checked/g) ?? []).toHaveLength(1);
	});
});

describe('the width menu', () => {
	const page = picker('half', 'width');

	it('inks the share of the page the choice takes', () => {
		// The page is one box; the ink says how much of it a width fills.
		expect(tile(page, 'Half')).toContain('--share: 0.5');
		expect(tile(page, 'Narrow')).toContain(`--share: ${4 / 12}`);
		expect(tile(page, 'Full')).toContain('--share: 1');
	});

	it('draws Automatic with no share at all: the composer decides', () => {
		expect(tile(page, 'Automatic').match(/data-on="true"/g) ?? []).toHaveLength(0);
	});

	it('prints the chosen hint and hides no hint in a title', () => {
		expect(page).toContain('Six columns: half the page.');
		expect(page).not.toMatch(/title=/);
	});
});

describe('the size menu', () => {
	it('fills the share of the page a size takes', () => {
		const page = picker('quarter', 'height');
		expect(tile(page, 'A quarter')).toContain('--share: 0.25');
		expect(tile(page, 'Whole page')).toContain('--share: 1');
		expect(tile(page, 'Half')).toContain('--share: 0.5');
	});

	it('leaves As needed empty, and still names the choice in text', () => {
		const page = picker('auto', 'height');
		expect(tile(page, 'As needed')).toContain('data-on="false"');
		expect(page).toContain('The entries decide how tall the block is.');
	});
});

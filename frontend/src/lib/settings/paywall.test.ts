/**
 * Why a section's posts are missing from the draft (ADR-0070).
 *
 * The counts are the ones the composer put on the section's fill reading, which
 * is scoped to that section. These cases pin the reader's words for each cause,
 * that a section with nothing refused says nothing, and that every line has its
 * own key: two sources may share a display name and the same counts.
 */
import { describe, expect, it } from 'vitest';
import { heldBackLines, type HeldBack } from './paywall';

const held = (overrides: Partial<HeldBack> = {}): HeldBack => ({
	source: 'long-margin',
	name: 'The Long Margin',
	paid: 0,
	unverified: 0,
	...overrides
});

describe('the sentence beside a section', () => {
	it('says nothing when every post was printable', () => {
		expect(heldBackLines([])).toEqual([]);
	});

	it('names the count, the cause and the rule for an unproven post', () => {
		expect(heldBackLines([held({ unverified: 4 })])).toEqual([
			{
				key: 'source:long-margin',
				text: 'The Long Margin held back 4 posts (4 it could not vouch for).'
			},
			{
				key: 'hint:unverified',
				text: 'The paper prints only a post it can prove is whole, and this one could not say.'
			}
		]);
	});

	it('names the login as the way to print the posts the reader pays for', () => {
		const lines = heldBackLines([held({ paid: 1 })]);
		expect(lines[0].text).toBe('The Long Margin held back 1 post (1 for paying subscribers).');
		expect(lines.at(-1)?.text).toContain('login');
	});

	it('reports both causes for a source that has both', () => {
		const lines = heldBackLines([held({ paid: 2, unverified: 1 })]);
		expect(lines[0].text).toBe(
			'The Long Margin held back 3 posts (2 for paying subscribers, 1 it could not vouch for).'
		);
	});

	it('gives one line per source, and each hint once', () => {
		const lines = heldBackLines([
			held({ unverified: 2 }),
			held({ source: 'harbour', name: 'Harbour Review', paid: 1, unverified: 1 })
		]);
		expect(lines).toHaveLength(4); // two sources, two hints
		expect(lines.filter((line) => line.key === 'hint:unverified')).toHaveLength(1);
		expect(lines.filter((line) => line.key === 'hint:paid')).toHaveLength(1);
	});

	it('keys two equally named sources apart', () => {
		// A shared display name and the same counts used to produce identical
		// paragraphs, and a keyed each throws on a duplicate key.
		const lines = heldBackLines([
			held({ source: 'alpha', name: 'Same Name', unverified: 1 }),
			held({ source: 'beta', name: 'Same Name', unverified: 1 })
		]);
		expect(new Set(lines.map((line) => line.key)).size).toBe(lines.length);
	});

	it('falls back to the alias when the name is blank', () => {
		const lines = heldBackLines([held({ name: '  ' })]);
		expect(lines[0].text).toContain('long-margin');
	});

	it('never prints a code as prose', () => {
		const text = heldBackLines([held({ paid: 1, unverified: 1 })])
			.map((line) => line.text)
			.join(' ');
		for (const code of ['refused_paid', 'refused_unverified', 'paywall', 'payload']) {
			expect(text).not.toContain(code);
		}
	});
});

/**
 * Why a source's posts are missing from the draft (ADR-0070).
 *
 * The counts are the ones `frozen_sources[alias].paywall` carries. These cases
 * pin the reader's words for each cause, and that a source with nothing refused
 * says nothing at all — a warning nobody can act on is noise.
 */
import { describe, expect, it } from 'vitest';
import { heldBackNote, heldBackOf } from './paywall';

function snapshot(paywall: Record<string, number>, name = 'The Long Margin') {
	return {
		'long-margin': { name, priority: 3, fresh: true, paywall },
		'harbour': { name: 'Harbour Review', priority: 2, fresh: false }
	};
}

describe('what a source held back', () => {
	it('reads the counts off the frozen snapshot', () => {
		expect(
			heldBackOf(snapshot({ printable: 3, refused_paid: 1, refused_unverified: 2 }))
		).toEqual([{ source: 'The Long Margin', paid: 1, unverified: 2 }]);
	});

	it('says nothing about a source with no refusals', () => {
		expect(
			heldBackOf({
				'harbour': {
					name: 'Harbour Review',
					paywall: { printable: 4, refused_paid: 0, refused_unverified: 0 }
				}
			})
		).toEqual([]);
	});

	it('says nothing about a source with no paywall at all', () => {
		expect(heldBackOf({ alpha: { name: 'Alpha', priority: 3, fresh: true } })).toEqual([]);
	});

	it('survives a snapshot it does not recognise', () => {
		for (const odd of [null, undefined, 7, 'x', [], { alpha: 'x' }, { alpha: { paywall: 3 } }]) {
			expect(heldBackOf(odd)).toEqual([]);
		}
	});

	it('falls back to the alias when the name is missing', () => {
		expect(heldBackOf({ alpha: { paywall: { refused_paid: 2 } } })).toEqual([
			{ source: 'alpha', paid: 2, unverified: 0 }
		]);
	});
});

describe('the sentence the preview prints', () => {
	it('says nothing when every post was printable', () => {
		expect(heldBackNote([])).toEqual([]);
	});

	it('names the count, the cause and the rule for an unproven post', () => {
		const lines = heldBackNote([{ source: 'The Long Margin', paid: 0, unverified: 4 }]);
		expect(lines).toEqual([
			'The Long Margin held back 4 posts (4 it could not vouch for).',
			'The paper prints only a post it can prove is whole, and this one could not say.'
		]);
	});

	it('names the login as the way to print the posts the reader pays for', () => {
		const lines = heldBackNote([{ source: 'The Long Margin', paid: 1, unverified: 0 }]);
		expect(lines[0]).toBe('The Long Margin held back 1 post (1 for paying subscribers).');
		expect(lines.at(-1)).toContain('login');
	});

	it('reports both causes for a source that has both', () => {
		const lines = heldBackNote([{ source: 'The Long Margin', paid: 2, unverified: 1 }]);
		expect(lines[0]).toBe(
			'The Long Margin held back 3 posts (2 for paying subscribers, 1 it could not vouch for).'
		);
	});

	it('gives one line per source, and each hint once', () => {
		const lines = heldBackNote([
			{ source: 'The Long Margin', paid: 0, unverified: 2 },
			{ source: 'Harbour Review', paid: 1, unverified: 1 }
		]);
		expect(lines).toHaveLength(4); // two sources, two hints
		expect(lines[0]).toContain('The Long Margin');
		expect(lines[1]).toContain('Harbour Review');
		expect(lines.filter((line) => line.includes('could not say'))).toHaveLength(1);
	});

	it('never prints a code as prose', () => {
		const text = heldBackNote([{ source: 'x', paid: 1, unverified: 1 }]).join(' ');
		for (const code of ['refused_paid', 'refused_unverified', 'paywall', 'payload']) {
			expect(text).not.toContain(code);
		}
	});
});

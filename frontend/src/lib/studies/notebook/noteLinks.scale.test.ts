import { describe, expect, it } from 'vitest';
import { backlinks } from './noteLinks';

/**
 * A scale guard, not a benchmark. `backlinks` runs on every keystroke while the
 * links tab is open, so its shape matters: resolving each link against the whole
 * note list made it cubic and cost 409 ms at this size (measured). The current
 * one-index-per-scan form costs ~2 ms here, so this budget leaves 75x headroom for
 * a noisy CI box while still failing loudly if the cubic lookup comes back.
 */
const BUDGET_MS = 150;

function corpus(size: number) {
	return Array.from({ length: size }, (_, i) => ({
		id: `n${i}`,
		title: `Note ${i}`,
		body: Array.from({ length: 12 }, (_, p) =>
			`Paragraph ${p}: the reading was good, and [[Note ${(i + p) % size}]] stayed with me.`
		).join('\n\n')
	}));
}

describe('backlinks at notebook scale', () => {
	it('finds the referring notes in one pass, not one per link', () => {
		const notes = corpus(500);
		const started = performance.now();
		const found = backlinks(notes, 'n1');
		const elapsed = performance.now() - started;
		expect(found.length).toBeGreaterThan(0);
		expect(found.every((note) => note.body.includes('[[Note 1]]'))).toBe(true);
		expect(elapsed).toBeLessThan(BUDGET_MS);
	});

	it('still refuses to resolve a title two notes share', () => {
		const notes = [
			{ id: 'a', title: 'Twins', body: '' },
			{ id: 'b', title: 'twins', body: '' },
			{ id: 'c', title: 'Reader', body: '[[Twins]]' }
		];
		expect(backlinks(notes, 'a')).toEqual([]);
		expect(backlinks(notes, 'b')).toEqual([]);
	});

	it('resolves an aliased and a raw id link through the same index', () => {
		const notes = [
			{ id: 'a', title: 'A note', body: '' },
			{ id: 'b', title: 'Reader', body: '[[id:a|shown as]] and [[a note]]' }
		];
		expect(backlinks(notes, 'a').map((note) => note.id)).toEqual(['b']);
	});
});

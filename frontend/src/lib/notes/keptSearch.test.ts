import { describe, expect, it, vi } from 'vitest';
import type { KeptMaterial } from '../api/notes';
import { notesKeepingMark, type KeptCandidate } from './keptSearch';

const material = (markIds: string[]): KeptMaterial => ({
	sources: [],
	marks: markIds.map((highlightId) => ({
		highlightId,
		itemVersionId: 'v1',
		blockIndex: 0,
		quote: 'q',
		colour: 'yellow',
		itemTitle: 'A story',
		itemUrl: null
	})),
	aside: []
});

const candidates: KeptCandidate[] = [
	{ key: 'n1', id: 'id1' },
	{ key: 'n2', id: 'id2' },
	{ key: 'n3', id: 'id3' },
	{ key: 'local', id: null }
];

describe('notesKeepingMark', () => {
	it('returns the notes that pin the mark, in the caller’s order', async () => {
		const read = vi.fn(async (id: string) => material(id === 'id1' || id === 'id3' ? ['mark-a'] : ['mark-z']));
		const result = await notesKeepingMark('mark-a', candidates, read);
		expect(result).toEqual({ keys: ['n1', 'n3'], incomplete: false });
		// The device-only note has no server id, so it is never read.
		expect(read).not.toHaveBeenCalledWith(null);
		expect(read).toHaveBeenCalledTimes(3);
	});

	it('treats an unreadable note as incomplete, not as a wrong answer', async () => {
		const read = vi.fn(async (id: string) => (id === 'id2' ? null : material(['mark-a'])));
		const result = await notesKeepingMark('mark-a', candidates, read);
		expect(result).toEqual({ keys: ['n1', 'n3'], incomplete: true });
	});

	it('swallows a throwing read into incomplete', async () => {
		const read = vi.fn(async (id: string) => {
			if (id === 'id1') throw new Error('offline');
			return material(['mark-a']);
		});
		const result = await notesKeepingMark('mark-a', candidates, read);
		expect(result.keys).toEqual(['n2', 'n3']);
		expect(result.incomplete).toBe(true);
	});

	it('bounds concurrency and returns empty for no candidates', async () => {
		let inFlight = 0;
		let peak = 0;
		const read = async () => {
			inFlight += 1;
			peak = Math.max(peak, inFlight);
			await Promise.resolve();
			inFlight -= 1;
			return material([]);
		};
		const many: KeptCandidate[] = Array.from({ length: 20 }, (_, i) => ({ key: `k${i}`, id: `i${i}` }));
		const result = await notesKeepingMark('mark-a', many, read, 4);
		expect(result.keys).toEqual([]);
		expect(peak).toBeLessThanOrEqual(4);
		expect(await notesKeepingMark('mark-a', [], read)).toEqual({ keys: [], incomplete: false });
	});
});

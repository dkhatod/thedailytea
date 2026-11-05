import { describe, expect, it, vi } from 'vitest';
import type { KeptMaterial } from '../api/notes';
import { relatedNotes } from './relatedNotes';

const material = (items: string[] = [], versions: string[] = []): KeptMaterial => ({
	sources: items.map(itemId => ({ itemId, itemTitle: 'The same title', itemUrl: null })),
	marks: versions.map(itemVersionId => ({ highlightId: itemVersionId, itemVersionId, blockIndex: 0, quote: 'Saved.', colour: 'amber', itemTitle: 'The same title', itemUrl: null })),
	aside: []
});
const candidates = ['b', 'c', 'd'].map(key => ({ key, id: 'server-' + key }));

describe('per-note reading relationships', () => {
	it('uses actual item identities across versions and deduplicates version reads', async () => {
		const kept = vi.fn(async (id: string) => id === 'server-b' ? material([], ['old']) : id === 'server-c' ? material(['unrelated']) : material([], ['old']));
		const item = vi.fn(async (_id: string) => 'article');
		expect(await relatedNotes(material(['article']), candidates, undefined, { kept, item })).toEqual({ keys: ['b', 'd'], incomplete: false });
		expect(item).toHaveBeenCalledTimes(1);
		expect(item).toHaveBeenCalledWith('old');
		expect(kept.mock.calls.map(([id]) => id)).toEqual(candidates.map(n => n.id));
	});
	it('retains verified matches and reports failed notes and unresolved versions', async () => {
		const kept = async (id: string) => id === 'server-b' ? material(['article'], ['missing']) : id === 'server-c' ? null : material(['unrelated']);
		expect(await relatedNotes(material(['article']), candidates, undefined, { kept, item: async () => null })).toEqual({ keys: ['b'], incomplete: true });
	});
	it('does not request every note when the active note has no saved reading', async () => {
		const kept = vi.fn(async () => material());
		expect(await relatedNotes(material(), candidates, undefined, { kept, item: async () => null })).toEqual({ keys: [], incomplete: false });
		expect(kept).not.toHaveBeenCalled();
	});
	it('bounds outstanding note reads and stops scheduling after cancellation', async () => {
		const controller = new AbortController();
		let finish: () => void = () => {};
		const waiting = new Promise<void>(resolve => finish = resolve);
		const kept = vi.fn(async () => { await waiting; return material(['article']); });
		const pending = relatedNotes(material(['article']), Array.from({ length: 12 }, (_, i) => ({ key: String(i), id: String(i) })), controller.signal, { kept, item: async () => null });
		await vi.waitFor(() => expect(kept).toHaveBeenCalledTimes(4));
		controller.abort();
		finish();
		expect(await pending).toBeNull();
		expect(kept).toHaveBeenCalledTimes(4);
	});
});

import { afterEach, describe, expect, it, vi } from 'vitest';
import { loadSource } from './itemVersions';
import { loadMarksResult } from './highlights';

afterEach(() => vi.unstubAllGlobals());
const version = { item_version_id: 'old', item_id: 'item', type: 'article', title: 'Same title', url: null, published_at: null, payload: { body: [{ kind: 'paragraph', text: 'Original café.\nSame offsets.' }, { kind: 'list', ordered: false, items: ['A'] }, { kind: 'paragraph', text: 'Third block' }] } };

describe('notebook source recovery', () => {
	it('uses version identity and leaves block order and text untouched', async () => {
		const fetch = vi.fn().mockResolvedValue(Response.json(version)); vi.stubGlobal('fetch', fetch);
		const source = await loadSource({ kind: 'version', id: 'old', title: 'Same title' });
		expect(fetch).toHaveBeenCalledWith('/api/item-versions/old');
		expect(source?.id).toBe('old');
		expect(source?.item.body).toEqual(version.payload.body);
	});
	it('does not label an exact discovery candidate as a marked version', async () => {
		vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(version)));
		const source = await loadSource({ kind: 'version', id: 'old', title: 'Same title', provenance: 'preview' });
		expect(source?.item.sectionKey).toBe('Saved version');
	});
	it('uses an explicit latest-saved door only for item-level attachments', async () => {
		const fetch = vi.fn().mockResolvedValue(Response.json(version)); vi.stubGlobal('fetch', fetch);
		expect((await loadSource({ kind: 'item', id: 'item', title: 'Same title' }))?.id).toBe('old');
		expect(fetch).toHaveBeenCalledWith('/api/items/item/latest-version');
	});
	it('never substitutes another version or item and never filters away an unknown block', async () => {
		for (const body of [version, { ...version, item_version_id: 'wanted', payload: { body: [{ kind: 'unknown' }, ...version.payload.body] } }]) {
			vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(body)));
			expect(await loadSource({ kind: 'version', id: 'wanted', title: 'Same title' })).toBeNull();
		}
		vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(version)));
		expect(await loadSource({ kind: 'item', id: 'other', title: 'Same title' })).toBeNull();
	});
	it('distinguishes unavailable annotations from a genuinely empty list', async () => {
		vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ items: [] })));
		expect(await loadMarksResult('old')).toEqual([]);
		vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 503 })));
		expect(await loadMarksResult('old')).toBeNull();
		vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ unrelated: [] })));
		expect(await loadMarksResult('old')).toBeNull();
	});
});

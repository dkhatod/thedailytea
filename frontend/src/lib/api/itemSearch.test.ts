import { afterEach, describe, expect, it, vi } from 'vitest';
import { searchItems } from './itemSearch';

afterEach(() => vi.unstubAllGlobals());

describe('saved reading search', () => {
	it('posts a typed bounded request and returns metadata', async () => {
		const page = { items: [{ item_id: 'one', item_version_id: 'v1', source_id: 's1', source_name: 'Press', type: 'audio', title: null, url: null, published_at: null, fetched_at: '2026-01-01T00:00:00Z' }], next_cursor: null };
		const fetch = vi.fn().mockResolvedValue(Response.json(page));
		vi.stubGlobal('fetch', fetch);
		expect(await searchItems({ query: 'memory', limit: 20, cursor: null })).toEqual({ ok: true, page });
		expect(fetch).toHaveBeenCalledWith('/api/items/search', expect.objectContaining({ method: 'POST', body: JSON.stringify({ query: 'memory', limit: 20, cursor: null }) }));
	});

	it('distinguishes invalid queries, unavailable service, and malformed success', async () => {
		const fetch = vi.fn().mockResolvedValueOnce(Response.json({ code: 'validation_error' }, { status: 422 })).mockResolvedValueOnce(new Response(null, { status: 503 })).mockResolvedValueOnce(Response.json({ items: null }));
		vi.stubGlobal('fetch', fetch);
		const input = { query: 'x', limit: 20 };
		expect(await searchItems(input)).toEqual({ ok: false, kind: 'invalid' });
		expect(await searchItems(input)).toEqual({ ok: false, kind: 'unavailable' });
		expect(await searchItems(input)).toEqual({ ok: false, kind: 'unavailable' });
	});
});

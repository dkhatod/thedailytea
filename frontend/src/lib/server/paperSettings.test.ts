import { describe, expect, it, vi } from 'vitest';
import { readPaperSettings } from './paperSettings';
import { apiFetch } from './api';

vi.mock('./api', () => ({ apiFetch: vi.fn(), messageFor: () => 'Unavailable' }));

const source = { id: '1', alias: 'demo', name: 'Demo', tags: [], channels: [] };

describe('paper settings loader', () => {
	it('loads bounded choices and resolves draft aliases without reading the whole library', async () => {
		vi.mocked(apiFetch).mockImplementation(async (_event, path, options) => {
			if (path.endsWith('/schedule')) return { ok: true, data: {} } as never;
			if (path.endsWith('/layout')) return { ok: true, data: { layout: { sections: [{ key: 'news', feed: { aliases: ['demo', 'missing'] } }] }, presets: {} } } as never;
			if (path.endsWith('/settings/sources')) return { ok: true, data: { items: [], next_cursor: null } } as never;
			if (path.endsWith('/settings/tags')) return { ok: true, data: { items: [], next_cursor: null } } as never;
			if (path.endsWith('/settings/sources/lookup')) {
				expect(options?.body).toEqual({ aliases: ['demo', 'missing'] });
				return { ok: true, data: { items: [source] } } as never;
			}
			if (path.endsWith('/settings/coverage')) return { ok: true, data: { total: 1, routed: 1, silent: 0, sections: [{ key: 'news', sources: 1 }] } } as never;
			if (path === '/v1/profiles/default') return { ok: true, data: { name: 'Paper' } } as never;
			throw new Error(`Unexpected API read: ${path}`);
		});
		const event = { params: { slug: 'paper' }, url: new URL('https://tea.example/papers/paper/settings'), cookies: { get: () => 'session' } } as unknown as Parameters<typeof readPaperSettings>[0];
		const data = await readPaperSettings(event);
		expect(data.sources).toEqual([]);
		expect(data.selectedSources).toEqual([source]);
		expect(data.coverage?.total).toBe(1);
	});
});

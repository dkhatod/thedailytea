import { expect, it, vi } from 'vitest';
import { load } from './+page.server';

const fetchMock = vi.hoisted(() => vi.fn());
vi.mock('../../../../lib/server/api', () => ({ apiFetch: fetchMock, messageFor: () => 'error' }));

const paper = { id: 'paper-b', name: 'Second' };
const schedule = { days: [], time: '07:00', timezone: 'UTC' };
const memory = { placed: 0, opened: 0, editions: 0 };
const sections = { rooms: [], sections: [], routes: [], graph: { groups: [], relations: [] } };
const event = { params: { slug: 'paper-b' }, cookies: { get: () => 'session' }, url: new URL('http://localhost/papers/paper-b/settings') };

function libraryPage(index: number) {
	return {
		items: [{
			id: `id-${index}`,
			name: `source-${index}`,
			alias: null,
			in_paper: true,
			desk: null,
			treatment: null,
			muted: false,
			kinds: [],
			tags: [],
			health: 'unknown',
			failing: false,
			quiet: true,
			changed: false
		}],
		total: 52,
		next_name: index < 51 ? `source-${index}` : null,
		next_id: index < 51 ? `id-${index}` : null,
		summary: index === 0
			? { total: 52, in_paper: 52, changed: 0, failing: 0, quiet: 52, by_desk: [], by_kind: [] }
			: null
	};
}

it('names and loads the paper in the route, not the default paper', async () => {
	fetchMock.mockImplementation(async (_event: unknown, path: string) => {
		if (path === '/v1/papers/paper-b') return { ok: true, data: paper };
		if (path === '/v1/papers/default') return { ok: true, data: { id: 'paper-a', name: 'First' } };
		if (path.endsWith('/schedule')) return { ok: true, data: schedule };
		if (path.endsWith('/memory')) return { ok: true, data: memory };
		if (path.endsWith('/sections')) return { ok: true, data: sections };
		if (path.includes('/library/sources')) return { ok: true, data: { ...libraryPage(0), next_name: null, next_id: null } };
		if (path.endsWith('/editions?limit=1')) return { ok: true, data: [] };
		return { ok: true, data: [] };
	});
	const result = await load(event as never);
	expect(result).toMatchObject({ paperName: 'Second' });
});

it('follows every library cursor past fifty pages and keeps every source in order', async () => {
	const libraryCalls: string[] = [];
	fetchMock.mockImplementation(async (_event: unknown, path: string) => {
		if (path === '/v1/papers/paper-b') return { ok: true, data: paper };
		if (path.endsWith('/schedule')) return { ok: true, data: schedule };
		if (path.endsWith('/memory')) return { ok: true, data: memory };
		if (path.endsWith('/sections')) return { ok: true, data: sections };
		if (path.includes('/library/sources')) {
			libraryCalls.push(path);
			const query = new URL(`http://localhost${path}`).searchParams;
			const index = Number((query.get('after_name') ?? 'source-0').replace('source-', '')) + (query.has('after_name') ? 1 : 0);
			return { ok: true, data: libraryPage(index) };
		}
		if (path.endsWith('/editions?limit=1')) return { ok: true, data: [{ number: 9 }] };
		return { ok: true, data: [] };
	});
	const result = (await load(event as never)) as {
		sources: { name: string }[];
		summary: unknown;
		latest: number | null;
	};
	expect(libraryCalls).toHaveLength(52);
	expect(libraryCalls[0]).toBe('/v1/papers/paper-b/library/sources?limit=100&all_sources=true');
	expect(libraryCalls[1]).toContain('after_name=source-0');
	expect(result.sources.map((source) => source.name)).toEqual(
		Array.from({ length: 52 }, (_, i) => `source-${i}`)
	);
	expect(result.summary).toMatchObject({ total: 52, in_paper: 52 });
	expect(result.latest).toBe(9);
});

it('refuses a repeated library cursor instead of looping forever', async () => {
	fetchMock.mockImplementation(async (_event: unknown, path: string) => {
		if (path === '/v1/papers/paper-b') return { ok: true, data: paper };
		if (path.endsWith('/schedule')) return { ok: true, data: schedule };
		if (path.endsWith('/memory')) return { ok: true, data: memory };
		if (path.endsWith('/sections')) return { ok: true, data: sections };
		if (path.includes('/library/sources')) {
			return { ok: true, data: { ...libraryPage(0), next_name: 'stuck', next_id: 'same' } };
		}
		if (path.endsWith('/editions?limit=1')) return { ok: true, data: [] };
		return { ok: true, data: [] };
	});
	await expect(load(event as never)).rejects.toMatchObject({ status: 502 });
});

it.each([
	[401, 303, '/login'],
	[404, 404, undefined],
	[422, 404, undefined],
	[503, 502, undefined]
])('keeps the library error contract for status %i', async (status, expectedStatus, location) => {
	fetchMock.mockImplementation(async (_event: unknown, path: string) => {
		if (path === '/v1/papers/paper-b') return { ok: true, data: paper };
		if (path.endsWith('/schedule')) return { ok: true, data: schedule };
		if (path.endsWith('/memory')) return { ok: true, data: memory };
		if (path.endsWith('/sections')) return { ok: true, data: sections };
		if (path.includes('/library/sources')) return { ok: false, status, code: 'unavailable' };
		if (path.endsWith('/editions?limit=1')) return { ok: true, data: [] };
		return { ok: true, data: [] };
	});
	await expect(load(event as never)).rejects.toMatchObject({
		status: expectedStatus,
		...(location ? { location } : {})
	});
});

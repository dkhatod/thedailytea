import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { todayCounts } from './summary';
import { render } from 'svelte/server';
import Home from './+page.svelte';
import { load } from './+page.server';
const api = vi.hoisted(() => vi.fn());
vi.mock('../../lib/server/api', () => ({ apiFetch: api, messageFor: () => 'Unavailable' }));
function event(path = '/home', session = 'session', pending?: string) {
	const values = new Map<string, string>([['tdt_session', session]]);
	if (pending !== undefined) values.set('tdt_pending_delivery', pending);
	return { url: new URL(`http://localhost${path}`), cookies: { get: (name: string) => values.get(name), delete: vi.fn((name: string) => values.delete(name)) }, request: new Request('http://localhost/home'), fetch: vi.fn() } as unknown as Parameters<typeof load>[0];
}
beforeEach(() => { api.mockReset(); });
afterEach(() => vi.useRealTimers());
describe('newsstand loader', () => {
	it('consumes pending delivery once, without rearming on a later load', async () => {
		api.mockResolvedValue({ ok: true, data: { id: 'paper', items: [] } });
		const request = event('/home', 'session', '1');
		expect(await load(request)).toMatchObject({ showDelivery: true });
		expect(request.cookies.delete).toHaveBeenCalledWith('tdt_pending_delivery', { path: '/home' });
		expect(await load(request)).toMatchObject({ showDelivery: false });
		expect(request.cookies.delete).toHaveBeenCalledTimes(1);
	});
	it('requires a session without reading data', async () => {
		await expect(load(event('/home', ''))).rejects.toMatchObject({ status: 303, location: '/login' });
		expect(api).not.toHaveBeenCalled();
	});
	it.each(['/home?settings=a%2Fb', '/home?job=42'])('preserves old source bookmarks: %s', async (path) => {
		await expect(load(event(path))).rejects.toMatchObject({ status: 303, location: path.replace('/home', '/sources') });
		expect(api).not.toHaveBeenCalled();
	});
	it('loads the latest real edition', async () => {
		api.mockResolvedValueOnce({ ok: true, data: { id: 'paper', name: 'My Tea' } }).mockResolvedValueOnce({ ok: true, data: { username: 'ada' } }).mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'edition', number: 7, item_count: 4 }] } });
		expect(await load(event())).toMatchObject({ username: 'ada', paper: { id: 'paper' }, latest: { number: 7 }, error: null, showDelivery: false });
		expect(api).toHaveBeenCalledWith(expect.anything(), '/v1/profiles/paper/editions');
	});
	it('follows every cursor and preserves the latest edition', async () => {
			api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } })
				.mockResolvedValueOnce({ ok: true, data: { username: null } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'a', number: 3 }], next_cursor: 'a/b' } })
				.mockResolvedValueOnce({ ok: true, data: { status: null, notes: [] } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'b', number: 2 }], next_cursor: 'next' } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'c', number: 1 }], next_cursor: null } });
			const data = await load(event());
			expect(data.editions).toHaveLength(3);
			expect(data.latest?.number).toBe(3);
			expect(api).toHaveBeenCalledWith(expect.anything(), '/v1/profiles/paper/editions?cursor=a%2Fb');
		});
		it.each(['failure', 'cycle', 'malformed'])('marks incomplete pagination unavailable: %s', async (mode) => {
			api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } })
				.mockResolvedValueOnce({ ok: true, data: { username: null } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'a', number: 3 }], next_cursor: 'next' } })
				.mockResolvedValueOnce({ ok: true, data: { status: null, notes: [] } })
				.mockResolvedValueOnce(mode === 'failure' ? { ok: false, status: 503 } : { ok: true, data: mode === 'cycle' ? { items: [], next_cursor: 'next' } : {} });
			expect(await load(event())).toMatchObject({ editions: null, latest: { number: 3 }, error: null });
		});
	it('reads the paper status alongside the editions lookup, and leaves it out when it fails', async () => {
		const status = { status: { kind: 'paper_status', code: 'running_late', params: {} }, notes: [] };
		api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } }).mockResolvedValueOnce({ ok: true, data: { username: 'ada' } }).mockResolvedValueOnce({ ok: true, data: [] }).mockResolvedValueOnce({ ok: true, data: status });
		expect(await load(event())).toMatchObject({ username: 'ada', paperStatus: status, error: null });
		expect(api.mock.calls.map((call) => call[1])).toEqual(['/v1/profiles/default', '/v1/me', '/v1/profiles/paper/editions', '/v1/profiles/paper/status']);
		api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } }).mockResolvedValueOnce({ ok: true, data: { username: 'ada' } }).mockResolvedValueOnce({ ok: true, data: [] }).mockResolvedValueOnce({ ok: false, status: 503 });
		expect(await load(event())).toMatchObject({ paperStatus: null, error: null });
	});
		it('keeps an empty shelf distinct from a failed edition lookup', async () => {
		api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } }).mockResolvedValueOnce({ ok: true, data: { username: null } }).mockResolvedValueOnce({ ok: true, data: [] });
		expect(await load(event())).toMatchObject({ latest: null, error: null });
		api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } }).mockResolvedValueOnce({ ok: true, data: { username: null } }).mockResolvedValueOnce({ ok: false, status: 503 });
		expect(await load(event())).toMatchObject({ latest: null, error: 'Unavailable' });
	});
	it.each([0, 1, 2])('redirects expired authentication at lookup %i', async (step) => {
		if (step >= 1) api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } });
		if (step === 2) {
			// The reader's name is read under the editions loop; both 401s redirect.
			api.mockResolvedValueOnce({ ok: false, status: 401 });
			api.mockResolvedValueOnce({ ok: true, data: { items: [] } });
		} else if (step === 1) {
			api.mockResolvedValueOnce({ ok: true, data: { username: null } });
			api.mockResolvedValueOnce({ ok: false, status: 401 });
		} else {
			api.mockResolvedValueOnce({ ok: false, status: 401 });
		}
		await expect(load(event())).rejects.toMatchObject({ status: 303, location: '/login' });
	});
	it('stops paging once a page cannot hold any reader-local today', async () => {
		vi.useFakeTimers();
		vi.setSystemTime(new Date('2026-12-21T12:00:00Z'));
		const start = Date.parse('2026-12-19T11:00:00Z');
		const items = Array.from({ length: 20 }, (_, i) => ({ id: `e${i}`, number: 400 - i, composed_at: new Date(start - i * 86400000).toISOString(), item_count: 1 }));
		api.mockImplementation((_, path: string) => Promise.resolve(path === '/v1/profiles/default' ? { ok: true, data: { id: 'paper' } } : path === '/v1/me' ? { ok: true, data: { username: 'ada' } } : path.endsWith('/status') ? { ok: true, data: { status: null, notes: [] } } : path.includes('cursor=') ? { ok: false, status: 503 } : { ok: true, data: { items, next_cursor: 'older' } }));
		const data = await load(event());
		expect(data.editions).toHaveLength(20);
		expect(data.error).toBeNull();
		expect(data.latest?.number).toBe(400);
		expect(api.mock.calls.map((call) => call[1])).toEqual(['/v1/profiles/default', '/v1/me', '/v1/profiles/paper/editions', '/v1/profiles/paper/status']);
	});
	it('keeps paging while today can still be an older local day across DST', async () => {
		vi.useFakeTimers();
		vi.setSystemTime(new Date('2026-11-02T04:59:59Z'));
		const page1 = { items: [{ id: 'late', number: 2, composed_at: '2026-11-01T04:30:00Z', item_count: 0 }], next_cursor: 'older' };
		const page2 = { items: [{ id: 'old', number: 1, composed_at: '2026-10-30T04:30:00Z', item_count: 1 }], next_cursor: null };
		api.mockImplementation((_, path: string) => Promise.resolve(path === '/v1/profiles/default' ? { ok: true, data: { id: 'paper' } } : path === '/v1/me' ? { ok: true, data: { username: null } } : path.endsWith('/status') ? { ok: true, data: { status: null, notes: [] } } : path.includes('cursor=') ? { ok: true, data: page2 } : { ok: true, data: page1 }));
		const data = await load(event());
		expect(data.editions).toHaveLength(2);
		expect(data.latest?.number).toBe(2);
		expect(todayCounts(data.editions, new Date('2026-11-02T04:59:59Z'), 'America/New_York')).toEqual({ fresh: 0, quiet: 1 });
	});
	it('starts the account and status reads before the first editions page settles', async () => {
		let release!: () => void;
		const gate = new Promise<void>((resolve) => { release = resolve; });
		api.mockImplementation((_, path: string) => path === '/v1/profiles/default' ? Promise.resolve({ ok: true, data: { id: 'paper' } }) : path === '/v1/me' ? Promise.resolve({ ok: true, data: { username: 'ada' } }) : path.endsWith('/status') ? Promise.resolve({ ok: true, data: { status: null, notes: [] } }) : gate.then(() => ({ ok: true, data: { items: [{ id: 'e', number: 1 }] } })));
		const loading = load(event());
		await Promise.resolve();
		await Promise.resolve();
		expect(api.mock.calls.map((call) => call[1])).toContain('/v1/profiles/paper/status');
		release();
		expect(await loading).toMatchObject({ username: 'ada', latest: { number: 1 } });
	});
	it('leaves the status out without redirecting when it alone returns 401', async () => {
		api.mockImplementation((_, path: string) => Promise.resolve(path === '/v1/profiles/default' ? { ok: true, data: { id: 'paper' } } : path === '/v1/me' ? { ok: true, data: { username: 'ada' } } : path.endsWith('/status') ? { ok: false, status: 401 } : { ok: true, data: { items: [{ id: 'e', number: 1 }] } }));
		expect(await load(event())).toMatchObject({ username: 'ada', paperStatus: null, error: null, latest: { number: 1 } });
	});
	it('keeps the shelf when only the account read fails', async () => {
		api.mockImplementation((_, path: string) => Promise.resolve(path === '/v1/profiles/default' ? { ok: true, data: { id: 'paper' } } : path === '/v1/me' ? { ok: false, status: 503 } : path.endsWith('/status') ? { ok: true, data: { status: { kind: 'paper_status', code: 'running_late', params: {} }, notes: [] } } : { ok: true, data: { items: [{ id: 'e', number: 1 }] } }));
		expect(await load(event())).toMatchObject({ username: null, error: null, latest: { number: 1 }, paperStatus: { status: { code: 'running_late' } } });
	});
	it('redirects when a later in-window page expires', async () => {
		vi.useFakeTimers();
		vi.setSystemTime(new Date('2026-12-21T12:00:00Z'));
		api.mockImplementation((_, path: string) => Promise.resolve(path === '/v1/profiles/default' ? { ok: true, data: { id: 'paper' } } : path === '/v1/me' ? { ok: true, data: { username: null } } : path.endsWith('/status') ? { ok: true, data: { status: null, notes: [] } } : path.includes('cursor=') ? { ok: false, status: 401 } : { ok: true, data: { items: [{ id: 'a', number: 2, composed_at: '2026-12-21T11:00:00Z', item_count: 1 }], next_cursor: 'older' } }));
		await expect(load(event())).rejects.toMatchObject({ status: 303, location: '/login' });
	});
	it('keeps the first-page latest when a later in-window page fails', async () => {
		vi.useFakeTimers();
		vi.setSystemTime(new Date('2026-12-21T12:00:00Z'));
		api.mockImplementation((_, path: string) => Promise.resolve(path === '/v1/profiles/default' ? { ok: true, data: { id: 'paper' } } : path === '/v1/me' ? { ok: true, data: { username: null } } : path.endsWith('/status') ? { ok: true, data: { status: null, notes: [] } } : path.includes('cursor=') ? { ok: false, status: 503 } : { ok: true, data: { items: [{ id: 'a', number: 2, composed_at: '2026-12-21T11:00:00Z', item_count: 1 }], next_cursor: 'older' } }));
		expect(await load(event())).toMatchObject({ editions: null, latest: { number: 2 }, error: null });
	});
	it('keeps paging past an invalid date and keeps it in the counts input', async () => {
		vi.useFakeTimers();
		vi.setSystemTime(new Date('2026-12-21T12:00:00Z'));
		const page1 = { items: [{ id: 'bad', number: 2, item_count: 1 }, { id: 'old', number: 1, composed_at: '2026-12-18T11:00:00Z', item_count: 1 }], next_cursor: 'older' };
		const page2 = { items: [{ id: 'older', number: 0, composed_at: '2026-12-10T11:00:00Z', item_count: 1 }], next_cursor: null };
		api.mockImplementation((_, path: string) => Promise.resolve(path === '/v1/profiles/default' ? { ok: true, data: { id: 'paper' } } : path === '/v1/me' ? { ok: true, data: { username: null } } : path.endsWith('/status') ? { ok: true, data: { status: null, notes: [] } } : path.includes('cursor=') ? { ok: true, data: page2 } : { ok: true, data: page1 }));
		const data = await load(event());
		expect(data.editions).toHaveLength(3);
		expect(api.mock.calls.some((call) => String(call[1]).includes('cursor=older'))).toBe(true);
		expect(todayCounts(data.editions, new Date('2026-12-21T12:00:00Z'), 'UTC')).toBeNull();
	});
});

function html(latest: { id: string; number: number; item_count: number } | null, error: string | null = null, editions: import('../../lib/paper/types').EditionSummary[] | null = null) {
	return render(Home, { props: { data: { paper: { id: 'paper', name: 'My Tea', schedule_rrule: null }, latest, editions, error, today: '2026-10-26T12:00:00Z' }, form: null, params: {} } } as never).body;
}
describe('newsstand rendering', () => {
	it('renders explicit UTC counts before hydration, including zero and quiet', () => {
		expect(html(null, null, [])).toContain('0 new, 0 quiet');
		const body = html(null, null, [{ id: 'quiet', number: 1, composed_at: '2026-10-26T03:00:00Z', item_count: 0 }]);
		expect(body).toContain('Today’s editions (UTC)');
		expect(body).toContain('0 new, 1 quiet');
	});
	it('links a real paper to the canonical reader', () => {
		const body = html({ id: 'edition', number: 3, item_count: 5 });
		expect(body).toContain('href="/papers/paper/editions/3"');
		expect(body).toContain('My Tea');

		expect(body).toContain('5 items');
		expect(body).toContain('Welcome');
					expect(body).toContain('Today’s editions (UTC)');
					expect(body).toContain('Counts unavailable');
		expect(body).not.toContain('Latest edition');
		expect(body).not.toContain('Your latest edition');
	});
	it('renders an honest empty state with source management', () => {
		const body = html(null);
		expect(body).toContain('Your newsstand is waiting.');
		expect(body).toContain('href="/sources"');
		expect(body).not.toContain('class="cover"');
	});
	it('renders failures rather than misleading empty states', () => {
		const body = html(null, 'Unavailable');
		expect(body).toContain('role="alert"');
		expect(body).toContain('The newsstand is unavailable.');
		expect(body).not.toContain('Your newsstand is waiting.');
	});
});

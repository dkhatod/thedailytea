import { beforeEach, describe, expect, it, vi } from 'vitest';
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
beforeEach(() => api.mockReset());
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
		expect(api).toHaveBeenCalledWith(expect.anything(), '/v1/papers/paper/editions');
	});
	it('follows every cursor and preserves the latest edition', async () => {
			api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } })
				.mockResolvedValueOnce({ ok: true, data: { username: null } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'a', number: 3 }], next_cursor: 'a/b' } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'b', number: 2 }], next_cursor: 'next' } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'c', number: 1 }], next_cursor: null } });
			const data = await load(event());
			expect(data.editions).toHaveLength(3);
			expect(data.latest?.number).toBe(3);
			expect(api).toHaveBeenCalledWith(expect.anything(), '/v1/papers/paper/editions?cursor=a%2Fb');
		});
		it.each(['failure', 'cycle', 'malformed'])('marks incomplete pagination unavailable: %s', async (mode) => {
			api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } })
				.mockResolvedValueOnce({ ok: true, data: { username: null } })
				.mockResolvedValueOnce({ ok: true, data: { items: [{ id: 'a', number: 3 }], next_cursor: 'next' } })
				.mockResolvedValueOnce(mode === 'failure' ? { ok: false, status: 503 } : { ok: true, data: mode === 'cycle' ? { items: [], next_cursor: 'next' } : {} });
			expect(await load(event())).toMatchObject({ editions: null, latest: { number: 3 }, error: null });
		});
	it('reads the paper status last, and leaves it out when it fails', async () => {
		const status = { status: { kind: 'paper_status', code: 'running_late', params: {} }, notes: [] };
		api.mockResolvedValueOnce({ ok: true, data: { id: 'paper' } }).mockResolvedValueOnce({ ok: true, data: { username: 'ada' } }).mockResolvedValueOnce({ ok: true, data: [] }).mockResolvedValueOnce({ ok: true, data: status });
		expect(await load(event())).toMatchObject({ username: 'ada', paperStatus: status, error: null });
		expect(api).toHaveBeenLastCalledWith(expect.anything(), '/v1/papers/paper/status');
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
});

function html(latest: { id: string; number: number; item_count: number } | null, error: string | null = null, editions: import('../../lib/paper/types').EditionSummary[] | null = null) {
	return render(Home, { props: { data: { paper: { id: 'paper', name: 'My Tea', schedule_rrule: null }, latest, editions, error, today: '2026-10-26T12:00:00Z' }, form: null, params: {} } } as never).body;
}
describe('newsstand rendering', () => {
	it('renders explicit UTC counts before hydration, including zero and quiet', () => {
		expect(html(null, null, [])).toContain('0 new, 0 quiet');
		const body = html(null, null, [{ id: 'quiet', number: 1, local_date: '2026-10-26', composed_at: '2026-10-26T03:00:00Z', status: 'ready', item_count: 0, cut_window_count: 0, cut_seen_count: 0, cut_count: 0 }]);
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

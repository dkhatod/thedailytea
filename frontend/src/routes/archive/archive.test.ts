import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { load } from './+page.server';
import { GET } from './data/+server';
import { dayLabel, filterEditions, groupDays, monthBounds, monthLabel, moveMonth } from './grouping';
import { markEditionViewed, readEditionView, VIEW_STORAGE_PREFIX } from '../../lib/paper/editionViews';
import type { ArchiveEdition } from './types';

const api = vi.hoisted(() => vi.fn());
vi.mock('../../lib/server/api', () => ({
	apiFetch: api,
	messageFor: (code: string | undefined) => `error: ${code}`
}));

const edition = (id: string, paper_id: string, number: number, archive_date: string): ArchiveEdition => ({
	id, paper_id, number, archive_date, composed_at: `${archive_date}T23:30:00Z`,
	item_count: 1, headline: null, source: null, reading_minutes: null
});
const first = edition('first', 'paper/a', 1, '2024-02-29');
const second = edition('second', 'paper/b', 2, '2024-03-01');
const third = edition('third', 'paper/a', 3, '2024-02-29');
const papers = [{ id: 'paper/a', name: 'Tea', accent: 'red', style: 'classic' }];
const months = { total: 1, months: [{ month: '2024-02', count: 1 }] };
const page = { items: [first], next_cursor: 'older+/=', total: 1 };
const ok = (data: unknown) => ({ ok: true, status: 200, data });

function event(path = '/archive', session = 'session') {
	return {
		url: new URL(`http://localhost${path}`),
		cookies: { get: vi.fn(() => session) },
		setHeaders: vi.fn(),
		request: new Request(`http://localhost${path}`),
		fetch: vi.fn()
	} as unknown as Parameters<typeof load>[0];
}

beforeEach(() => api.mockReset());
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe('UTC archive grouping', () => {
	it('uses exclusive month bounds across leap days and year boundaries', () => {
		expect(monthBounds('2024-02')).toEqual({ start: '2024-02-01', end: '2024-03-01' });
		expect(monthBounds('2024-12')).toEqual({ start: '2024-12-01', end: '2025-01-01' });
		expect(moveMonth('2024-01', -1)).toBe('2023-12');
		expect(moveMonth('2024-12', 2)).toBe('2025-02');
		expect(dayLabel('2024-02-29')).toBe('Thursday, February 29, 2024');
		expect(monthLabel('2024-02')).toBe('February 2024');
	});

	it('groups by archive date, retaining input order and every edition', () => {
		const groups = groupDays([first, second, third]);
		expect([...groups.entries()]).toEqual([
			['2024-02-29', [first, third]], ['2024-03-01', [second]]
		]);
		expect([...groupDays([])]).toEqual([]);
	});
});

describe('paper and locally known unread filters', () => {
	it('filters by exact paper identity and includes only explicitly unread editions', () => {
		const entries = [first, second, third];
		const unread = (item: ArchiveEdition) => item === first ? true : item === second ? false : null;
		expect(filterEditions(entries, 'all', unread)).toEqual(entries);
		expect(filterEditions(entries, 'paper/a', unread)).toEqual([first, third]);
		expect(filterEditions(entries, 'missing', unread)).toEqual([]);
		expect(filterEditions(entries, 'unread', unread)).toEqual([first]);
	});

	it('transitions from unread to read and excludes unknown or unavailable storage', () => {
		const values = new Map<string, string>();
		const storage = {
			getItem: (key: string) => values.get(key) ?? null,
			setItem: (key: string, value: string) => { values.set(key, value); }
		};
		vi.stubGlobal('window', { localStorage: storage });
		const unread = (item: ArchiveEdition) => {
			const viewed = readEditionView(item.paper_id, item.number);
			return viewed === null ? null : !viewed;
		};
		values.set(`${VIEW_STORAGE_PREFIX}paper%2Fa:3`, 'invalid');
		expect(filterEditions([first, third], 'unread', unread)).toEqual([first]);
		expect(markEditionViewed(first.paper_id, first.number)).toBe(true);
		expect(values.get(`${VIEW_STORAGE_PREFIX}paper%2Fa:1`)).toBe('1');
		expect(filterEditions([first, third], 'unread', unread)).toEqual([]);
		vi.stubGlobal('window', { get localStorage() { throw new Error('denied'); } });
		expect(readEditionView(first.paper_id, first.number)).toBeNull();
		expect(markEditionViewed(first.paper_id, first.number)).toBe(false);
		expect(filterEditions([first], 'unread', unread)).toEqual([]);
	});
});

describe('archive loader', () => {
	it('requires a session without caching or making API calls', async () => {
		const request = event('/archive', '');
		await expect(load(request)).rejects.toMatchObject({ status: 303, location: '/login' });
		expect(request.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
		expect(api).not.toHaveBeenCalled();
	});

	it('loads one bounded current UTC month page and preserves its cursor', async () => {
		vi.useFakeTimers();
		vi.setSystemTime(new Date('2024-02-29T23:59:59Z'));
		api.mockResolvedValueOnce(ok({ items: papers })).mockResolvedValueOnce(ok(months)).mockResolvedValueOnce(ok(page));
		const request = event();
		expect(await load(request)).toEqual({ papers, months, initial: page, month: '2024-02', today: '2024-02-29T23:59:59.000Z', error: null });
		expect(api.mock.calls.map((call) => call[1])).toEqual([
			'/v1/archive/papers', '/v1/archive/months',
			'/v1/archive/editions?start=2024-02-01&end=2024-03-01&limit=100'
		]);
		expect(request.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
	});

	it('distinguishes an empty archive from an unavailable one', async () => {
		const emptyMonths = { total: 0, months: [] };
		const emptyPage = { items: [], next_cursor: null, total: 0 };
		api.mockResolvedValueOnce(ok({ items: [] })).mockResolvedValueOnce(ok(emptyMonths)).mockResolvedValueOnce(ok(emptyPage));
		expect(await load(event())).toMatchObject({ papers: [], months: emptyMonths, initial: emptyPage, error: null });
	});

	it.each([0, 1, 2])('reports a failed resource at position %i while preserving successful data', async (failed) => {
		const results: unknown[] = [ok({ items: papers }), ok(months), ok(page)];
		results[failed] = { ok: false, status: 503, code: 'unavailable' };
		for (const result of results) api.mockResolvedValueOnce(result);
		expect(await load(event())).toMatchObject({
			papers: failed === 0 ? [] : papers,
			months: failed === 1 ? null : months,
			initial: failed === 2 ? null : page,
			error: 'error: unavailable'
		});
	});

	it.each([0, 1, 2])('redirects when resource %i reports an expired session', async (failed) => {
		const results: unknown[] = [ok({ items: papers }), ok(months), ok(page)];
		results[failed] = { ok: false, status: 401, code: 'session_expired' };
		for (const result of results) api.mockResolvedValueOnce(result);
		await expect(load(event())).rejects.toMatchObject({ status: 303, location: '/login' });
	});
});

describe('archive data proxy', () => {
	it('forwards search, paper and opaque paging parameters without forwarding resource', async () => {
		api.mockResolvedValueOnce(ok(page));
		const request = event('/archive/data?resource=editions&q=green+tea&paper_id=paper%2Fa&limit=20&cursor=a%2B%2F%3D');
		const response = await GET(request as unknown as Parameters<typeof GET>[0]);
		expect(api).toHaveBeenCalledOnce();
		expect(api).toHaveBeenCalledWith(request, '/v1/archive/editions?q=green+tea&paper_id=paper%2Fa&limit=20&cursor=a%2B%2F%3D');
		expect(response.status).toBe(200);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(await response.json()).toEqual(page);
	});

	it('rejects missing sessions and invalid resources without calling the API', async () => {
		const unauthorized = await GET(event('/archive/data?resource=editions', '') as unknown as Parameters<typeof GET>[0]);
		expect(unauthorized.status).toBe(401);
		expect(await unauthorized.json()).toEqual({ code: 'session_expired' });
		const invalid = await GET(event('/archive/data?resource=other') as unknown as Parameters<typeof GET>[0]);
		expect(invalid.status).toBe(400);
		expect(await invalid.json()).toEqual({ code: 'invalid_request' });
		expect(api).not.toHaveBeenCalled();
	});

	it('propagates upstream failures without exposing response data', async () => {
		api.mockResolvedValueOnce({ ok: false, status: 400, code: 'invalid_cursor' });
		const response = await GET(event('/archive/data?resource=editions&cursor=bad') as unknown as Parameters<typeof GET>[0]);
		expect(response.status).toBe(400);
		expect(await response.json()).toEqual({ code: 'invalid_cursor' });
	});
});

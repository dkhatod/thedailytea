import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'svelte/server';
import Home from './+page.svelte';
import { load } from './+page.server';

const api = vi.hoisted(() => vi.fn());
vi.mock('../../lib/server/api', () => ({ apiFetch: api, messageFor: () => 'Unavailable' }));

const paper = {
	id: 'paper',
	name: 'My Tea',
	timezone: 'UTC',
	as_of: '2026-10-26T12:00:00Z',
	today: '2026-10-26'
};
const status = { as_of: '2026-10-26T12:00:00Z', status: null, notes: [] };
const edition = (number: number) => ({
	id: `e${number}`,
	number,
	local_date: '2026-10-26',
	composed_at: '2026-10-26T11:00:00Z',
	status: 'ready',
	item_count: 4,
	cut_window_count: 0,
	cut_seen_count: 0,
	cut_count: 0
});
const observation = (overrides: Record<string, unknown> = {}) => ({
	paper,
	latest: edition(7),
	counts: { fresh: 3, quiet: 4 },
	status,
	...overrides
});

function event(path = '/home', session = 'session', pending?: string) {
	const values = new Map<string, string>([['tdt_session', session]]);
	if (pending !== undefined) values.set('tdt_pending_delivery', pending);
	return {
		url: new URL(`http://localhost${path}`),
		cookies: {
			get: (name: string) => values.get(name),
			delete: vi.fn((name: string) => values.delete(name))
		},
		request: new Request('http://localhost/home'),
		fetch: vi.fn()
	} as unknown as Parameters<typeof load>[0];
}

function installApi(options: {
	editions?: number;
	paper?: unknown;
	me?: unknown;
	home?: unknown;
} = {}) {
	const calls: string[] = [];
	const rows = Array.from({ length: options.editions ?? 7 }, (_, i) => edition((options.editions ?? 7) - i));
	api.mockImplementation(async (_event: unknown, path: string) => {
		calls.push(path);
		if (path === '/v1/papers/default') return options.paper ?? { ok: true, data: paper };
		if (path === '/v1/me') return options.me ?? { ok: true, data: { username: 'ada' } };
		if (path === '/v1/papers/paper/home') {
			return options.home ?? { ok: true, data: observation({ latest: rows[0] ?? null }) };
		}
		if (path === '/v1/papers/paper/status') return { ok: true, data: status };
		const editions = path.match(/^\/v1\/papers\/paper\/editions(?:\?cursor=(\d+))?$/);
		if (editions) {
			const offset = Number(editions[1] ?? 0);
			const items = rows.slice(offset, offset + 20);
			return {
				ok: true,
				data: { items, next_cursor: offset + 20 < rows.length ? String(offset + 20) : null }
			};
		}
		return { ok: false, status: 404, code: 'not_found' };
	});
	return calls;
}

beforeEach(() => {
	api.mockReset();
});

describe('newsstand loader', () => {
	it('consumes pending delivery once, without rearming on a later load', async () => {
		installApi();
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
	it.each([30, 365, 400])('reads Home as one bounded observation at %i editions', async (n) => {
		const calls = installApi({ editions: n });
		const data = await load(event());
		expect(calls).toHaveLength(3);
		expect(calls.filter((path) => path.includes('/editions'))).toEqual([]);
		expect(calls).toContain('/v1/papers/paper/home');
		expect(data).toMatchObject({
			username: 'ada',
			paper: { id: 'paper' },
			latest: { number: n },
			counts: { fresh: 3, quiet: 4 },
			paperStatus: status,
			error: null,
			showDelivery: false
		});
	});
	it('leaves the reader name out when the account read fails', async () => {
		installApi({ me: { ok: false, status: 503 } });
		expect(await load(event())).toMatchObject({ username: null, error: null });
	});
	it('keeps an empty shelf distinct from a failed observation', async () => {
		installApi({ editions: 0, home: { ok: true, data: observation({ latest: null, counts: { fresh: 0, quiet: 0 } }) } });
		expect(await load(event())).toMatchObject({ latest: null, counts: { fresh: 0, quiet: 0 }, error: null });
		installApi({ home: { ok: false, status: 503, code: 'unavailable' } });
		expect(await load(event())).toMatchObject({
			paper: { id: 'paper' },
			latest: null,
			counts: null,
			paperStatus: null,
			error: 'Unavailable'
		});
	});
	it('redirects expired authentication from paper, account or observation', async () => {
		installApi({ paper: { ok: false, status: 401 } });
		await expect(load(event())).rejects.toMatchObject({ status: 303, location: '/login' });
		installApi({ me: { ok: false, status: 401 } });
		await expect(load(event())).rejects.toMatchObject({ status: 303, location: '/login' });
		installApi({ home: { ok: false, status: 401 } });
		await expect(load(event())).rejects.toMatchObject({ status: 303, location: '/login' });
	});
	it('renders a failed paper lookup as unavailable without an observation', async () => {
		const calls = installApi({ paper: { ok: false, status: 503, code: 'unavailable' } });
		expect(await load(event())).toMatchObject({
			username: null,
			paper: null,
			latest: null,
			counts: null,
			paperStatus: null,
			error: 'Unavailable'
		});
		expect(calls).not.toContain('/v1/papers/paper/home');
	});
});

type HomeRenderData = {
	paper: { id: string; name: string; timezone: string; as_of: string; today: string } | null;
	latest: { id: string; number: number; item_count: number } | null;
	counts: { fresh: number; quiet: number } | null;
	paperStatus: {
		as_of: string;
		status: { kind: string; code: string; params: Record<string, unknown> } | null;
		notes: unknown[];
	} | null;
	error: string | null;
};

function html(data: Partial<HomeRenderData> = {}) {
	return render(Home, {
		props: {
			data: {
				username: null,
				paper: paper,
				latest: null,
				counts: null,
				paperStatus: null,
				error: null,
				today: '2026-10-26T12:00:00Z',
				showDelivery: false,
				...data
			},
			form: null,
			params: {}
		}
	} as never).body;
}

describe('newsstand rendering', () => {
	it('renders the observation counts before hydration, including zero and quiet', () => {
		expect(html({ counts: { fresh: 0, quiet: 0 } })).toContain('0 new, 0 quiet');
		const body = html({ counts: { fresh: 0, quiet: 1 } });
		expect(body).toContain('Today’s editions');
		expect(body).not.toContain('(UTC)');
		expect(body).toContain('0 new, 1 quiet');
	});
	it('links a real paper to the canonical reader', () => {
		const body = html({ latest: { id: 'edition', number: 3, item_count: 5 }, counts: { fresh: 1, quiet: 0 } });
		expect(body).toContain('href="/papers/paper/editions/3"');
		expect(body).toContain('My Tea');
		expect(body).toContain('5 items');
		expect(body).toContain('Welcome');
		expect(body).toContain('1 new, 0 quiet');
		expect(body).not.toContain('Latest edition');
		expect(body).not.toContain('Your latest edition');
	});
	it('renders Counts unavailable when the observation has no paper-local day', () => {
		const body = html({ latest: { id: 'edition', number: 3, item_count: 5 }, counts: null });
		expect(body).toContain('Counts unavailable');
	});
	it('renders the paper status from the same observation', () => {
		const body = html({
			latest: { id: 'edition', number: 3, item_count: 5 },
			counts: { fresh: 1, quiet: 0 },
			paperStatus: {
				as_of: '2026-10-26T12:00:00Z',
				status: { kind: 'paper_status', code: 'running_late', params: {} },
				notes: []
			}
		});
		expect(body).toContain('Your paper is running late');
	});
	it('renders an honest empty state with source management', () => {
		const body = html();
		expect(body).toContain('Your newsstand is waiting.');
		expect(body).toContain('href="/sources"');
		expect(body).not.toContain('class="cover"');
	});
	it('renders failures rather than misleading empty states', () => {
		const body = html({ paper: null, error: 'Unavailable' });
		expect(body).toContain('role="alert"');
		expect(body).toContain('The newsstand is unavailable.');
		expect(body).not.toContain('Your newsstand is waiting.');
	});
});

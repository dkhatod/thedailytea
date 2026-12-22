import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createAppearanceOwner, type AppearanceState } from './appearance';

const response = (value: string, saved = true, user_id = 'reader', etag = `"etag-${user_id}-${value}-${saved}"`) => Response.json({ user_id, saved, preferences: { time_preference: value } }, { headers: { etag } });
let values: Map<string, string>;
let state: AppearanceState;
let applied: string[];

beforeEach(() => {
	values = new Map(); state = { value: 'auto', ready: false, busy: false, error: '', candidate: null }; applied = [];
	const localStorage = { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => values.set(key, value), removeItem: (key: string) => values.delete(key) };
	vi.stubGlobal('window', { localStorage, addEventListener: vi.fn(), removeEventListener: vi.fn() });
	vi.stubGlobal('document', { addEventListener: vi.fn(), removeEventListener: vi.fn(), visibilityState: 'visible' });
	vi.stubGlobal('BroadcastChannel', class { postMessage() {} close() {} });
});
afterEach(() => vi.unstubAllGlobals());

function setup(fetcher: typeof fetch) { return createAppearanceOwner(state, (value) => applied.push(value), fetcher); }
const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

describe('account appearance owner', () => {
	it('immediately restores the last confirmed device choice while offline', async () => {
		values.set('dailytea-appearance-last-v1', JSON.stringify({ version: 1, value: 'night' }));
		let fail!: (reason: Error) => void;
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => new Promise((_resolve, reject) => { fail = reject; }));
		const owner = setup(fetcher);
		expect(state.value).toBe('night');
		const started = owner.start(); expect(state.value).toBe('night'); fail(new Error('offline')); await started;
		expect(state.value).toBe('night'); expect(state.ready).toBe(false); owner.destroy();
	});
	it('ignores invalid or inaccessible device cache', async () => {
		values.set('dailytea-appearance-last-v1', '{invalid');
		const fetcher = vi.fn<typeof fetch>().mockRejectedValue(new Error('offline'));
		const owner = setup(fetcher); expect(state.value).toBe('auto'); await owner.start(); expect(state.value).toBe('auto'); owner.destroy();
		vi.stubGlobal('window', { get localStorage() { throw new Error('blocked'); }, addEventListener: vi.fn(), removeEventListener: vi.fn() });
		const blocked = setup(fetcher); await blocked.start(); expect(state.value).toBe('auto'); blocked.destroy();
	});
	it('writes the device fallback only after a server-confirmed save', async () => {
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
		const owner = setup(fetcher); await owner.start(); owner.select('night');
		expect(JSON.parse(values.get('dailytea-appearance-last-v1')!).value).toBe('day');
		finish(response('night')); await tick(); expect(JSON.parse(values.get('dailytea-appearance-last-v1')!).value).toBe('night'); owner.destroy();
	});
	it('drains a new account selection after an old account write finishes', async () => {
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; })).mockResolvedValueOnce(response('night', true, 'other')).mockResolvedValueOnce(response('day'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); await owner.start();
		state.ready = true; owner.select('day'); finish(response('night')); await tick(); await tick();
		expect(fetcher.mock.calls.some(([, init]) => init?.method === 'PUT' && init.body === '{"time_preference":"day"}')).toBe(true); owner.destroy();
	});
	it('ignores an older preference response after a newer start', async () => {
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; })).mockResolvedValueOnce(response('night', true, 'new'));
		const owner = setup(fetcher); const old = owner.start(); await owner.start();
		finish(response('day', true, 'old')); await old;
		expect(state.value).toBe('night'); expect(fetcher).toHaveBeenCalledTimes(2); owner.destroy();
	});
	it('does not apply a failed save reconciliation after switching accounts', async () => {
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockRejectedValueOnce(new Error('offline')).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; })).mockResolvedValueOnce(response('night', true, 'other'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); await tick();
		const switching = owner.start(); await tick(); applied.length = 0; finish(response('day')); await switching; await tick();
		expect(applied).not.toContain('day'); expect(state.value).toBe('night'); expect(JSON.parse(values.get('dailytea-appearance-v1:other')!).value).toBe('night'); owner.destroy();
	});
	it('consumes an unsuccessful preference response', async () => {
		const failed = new Response('{"code":"session_expired"}', { status: 401 });
		const owner = setup(vi.fn<typeof fetch>().mockResolvedValue(failed));
		await owner.start(); expect(failed.bodyUsed).toBe(true); owner.destroy();
	});
	it.each([401, 503])('uses the legacy device choice when the read returns %s', async (status) => {
		values.set('dailytea-time-preference', 'night');
		const owner = setup(vi.fn<typeof fetch>().mockResolvedValue(new Response(null, { status })));
		await owner.start(); expect(state.value).toBe('night'); expect(state.ready).toBe(false); expect(state.error).toBeTruthy(); owner.destroy();
	});
	it('retains the device cache when preferences cannot be loaded', async () => {
		values.set('dailytea-appearance-last-v1', JSON.stringify({ version: 1, value: 'night' }));
		const fetcher = vi.fn<typeof fetch>().mockRejectedValueOnce(new Error('offline'));
		const owner = setup(fetcher); await owner.start(); expect(state.value).toBe('night'); expect(state.ready).toBe(false); owner.destroy();
	});
	it('uses the device fallback when the preference read reports an expired session', async () => {
		values.set('dailytea-time-preference', 'day');
		values.set('dailytea-appearance-v1:reader', JSON.stringify({ version: 1, value: 'night' }));
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(new Response(null, { status: 401 }));
		const owner = setup(fetcher); await owner.start(); expect(state.value).toBe('day'); expect(state.ready).toBe(false); owner.destroy();
	});
	it('keeps a confirmed account choice on transient identity failure', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('night')).mockRejectedValueOnce(new Error('offline'));
		const owner = setup(fetcher); await owner.start(); await owner.start(); expect(state.value).toBe('night'); expect(state.ready).toBe(false); owner.destroy();
	});
	it('flushes a choice made while migration is pending', async () => {
		values.set('dailytea-time-preference', 'night');
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; })).mockResolvedValueOnce(response('night')).mockResolvedValueOnce(response('day'));
		const owner = setup(fetcher); await owner.start(); const migrating = owner.migrate(true); owner.select('day'); finish(response('auto', false)); await migrating; await tick();
		expect(fetcher).toHaveBeenCalledTimes(4); expect(state.value).toBe('day'); owner.destroy();
	});
	it('shows the device cache while fetching, then adopts the account', async () => {
		values.set('dailytea-appearance-last-v1', JSON.stringify({ version: 1, value: 'night' }));
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
		const owner = setup(fetcher); const loading = owner.start(); await tick();
		expect(state.value).toBe('night'); expect(state.ready).toBe(false);
		finish(response('day')); await loading;
		expect(state.value).toBe('day'); expect(state.ready).toBe(true);
		expect(JSON.parse(values.get('dailytea-appearance-v1:reader')!).value).toBe('day'); owner.destroy();
	});
	it('attributes a switched read to its returned account', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockResolvedValueOnce(response('night', true, 'other'));
		const owner = setup(fetcher); await owner.start(); await owner.start();
		expect(state.value).toBe('night');
		expect(JSON.parse(values.get('dailytea-appearance-v1:reader')!).value).toBe('day');
		expect(JSON.parse(values.get('dailytea-appearance-v1:other')!).value).toBe('night');
		expect(fetcher.mock.calls.every(([url]) => url === '/api/appearance/prefs')).toBe(true); owner.destroy();
	});
	it('sends the strong ETag precondition with a normal save', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockResolvedValueOnce(response('night'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); await tick();
		expect(fetcher.mock.calls[1][1]).toMatchObject({ headers: { 'if-match': '"etag-reader-day-true"' }, body: '{"time_preference":"night"}' }); owner.destroy();
	});
	it('creates unsaved preferences with If-None-Match: *', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('night'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); await tick();
		expect(fetcher.mock.calls[1][1]).toMatchObject({ headers: { 'if-none-match': '*' }, body: '{"time_preference":"night"}' });
		expect(fetcher.mock.calls[1][1]?.headers).not.toHaveProperty('if-match'); owner.destroy();
	});
	it('discards queued selections on session conflict and reloads without retrying', async () => {
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; })).mockResolvedValueOnce(response('auto', true, 'other'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); owner.select('day');
		finish(new Response(null, { status: 412 })); await tick(); await tick();
		expect(fetcher).toHaveBeenCalledTimes(3); expect(fetcher.mock.calls[2][1]).toEqual({ cache: 'no-store' });
		expect(state.value).toBe('auto'); expect(state.error).toBe('Your session changed — your choice wasn’t saved.');
		expect(JSON.parse(values.get('dailytea-appearance-v1:reader')!).value).toBe('day'); owner.destroy();
	});
	it('does not retry or enable writes when the conflict reload fails', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockResolvedValueOnce(new Response(null, { status: 412 })).mockRejectedValueOnce(new Error('offline'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); await tick();
		expect(state.value).toBe('day'); expect(state.ready).toBe(false); expect(state.error).toContain('Could not save appearance');
		owner.select('night'); expect(fetcher).toHaveBeenCalledTimes(3); owner.destroy();
	});
	it('attributes a switched save to the returned account without sending a user id', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockResolvedValueOnce(response('night', true, 'other'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); await tick();
		expect(JSON.parse(values.get('dailytea-appearance-v1:reader')!).value).toBe('day');
		expect(JSON.parse(values.get('dailytea-appearance-v1:other')!).value).toBe('night');
		expect(fetcher.mock.calls[1][1]?.body).toBe('{"time_preference":"night"}'); owner.destroy();
	});
	it('does not import a prior account choice after the session changes', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto', false, 'other'));
		const owner = setup(fetcher); await owner.start(); await owner.migrate(true);
		expect(fetcher).toHaveBeenCalledTimes(2); expect(values.get('dailytea-time-preference')).toBe('night'); owner.destroy();
	});
	it('reloads and keeps the legacy choice on import session conflict', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(new Response(null, { status: 412 })).mockResolvedValueOnce(response('day', true, 'other'));
		const owner = setup(fetcher); await owner.start(); await owner.migrate(true);
		expect(fetcher.mock.calls[2][1]).toMatchObject({ headers: { 'if-none-match': '*' } });
		expect(fetcher.mock.calls[2][1]?.headers).not.toHaveProperty('x-appearance-token');
		expect(fetcher).toHaveBeenCalledTimes(4); expect(state.value).toBe('day'); expect(state.error).toBe('');
		expect(values.get('dailytea-time-preference')).toBe('night'); owner.destroy();
	});
	it('keeps the legacy choice if the session changes during import save', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('night', true, 'other'));
		const owner = setup(fetcher); await owner.start(); await owner.migrate(true);
		expect(values.get('dailytea-time-preference')).toBe('night');
		expect(JSON.parse(values.get('dailytea-appearance-v1:other')!).value).toBe('night'); owner.destroy();
	});
	it('rejects reads without a strong ETag', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ user_id: 'reader', saved: true, preferences: { time_preference: 'night' } }));
		const owner = setup(fetcher); await owner.start(); expect(state.ready).toBe(false); owner.select('day'); expect(fetcher).toHaveBeenCalledTimes(1); owner.destroy();
	});
	it('rejects responses without a session identity', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ saved: true, preferences: { time_preference: 'night' } }));
		const owner = setup(fetcher); await owner.start();
		expect(state.ready).toBe(false); expect(values.has('dailytea-appearance-last-v1')).toBe(false); owner.destroy();
	});
	it('offers legacy only for an unsaved account and re-reads before import', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('night'));
		const owner = setup(fetcher); await owner.start(); expect(state.candidate).toBe('night');
		await owner.migrate(true);
		expect(fetcher.mock.calls[2][1]).toMatchObject({ method: 'PUT', headers: { 'content-type': 'application/json', 'if-none-match': '*' }, body: '{"time_preference":"night"}' });
		expect(values.has('dailytea-time-preference')).toBe(false); expect(state.value).toBe('night'); owner.destroy();
	});
	it('adopts an account value saved before import and retains the legacy choice', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('day'));
		const owner = setup(fetcher); await owner.start(); await owner.migrate(true);
		expect(fetcher).toHaveBeenCalledTimes(2); expect(state.value).toBe('day'); expect(values.get('dailytea-time-preference')).toBe('night'); owner.destroy();
	});
	it('refreshes the account after a conditional import conflict without deleting legacy', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(new Response(null, { status: 412 })).mockResolvedValueOnce(response('day'));
		const owner = setup(fetcher); await owner.start(); await owner.migrate(true);
		expect(state.value).toBe('day'); expect(state.candidate).toBeNull(); expect(values.get('dailytea-time-preference')).toBe('night'); owner.destroy();
	});
	it('persists decline as auto and removes the legacy choice only after success', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto'));
		const owner = setup(fetcher); await owner.start(); await owner.migrate(false);
		expect(fetcher.mock.calls[2][1]).toMatchObject({ method: 'PUT', body: '{"time_preference":"auto"}' });
		expect(values.has('dailytea-time-preference')).toBe(false); expect(state.candidate).toBeNull(); owner.destroy();
	});
	it('retains the legacy choice when import fails', async () => {
		values.set('dailytea-time-preference', 'night');
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('auto', false)).mockResolvedValueOnce(response('auto', false)).mockRejectedValueOnce(new Error('offline'));
		const owner = setup(fetcher); await owner.start(); await owner.migrate(true);
		expect(values.get('dailytea-time-preference')).toBe('night'); expect(state.candidate).toBe('night'); expect(state.error).toContain('Could not save'); owner.destroy();
	});
	it('reverts a failed optimistic write after reconciling with the server', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(response('day'));
		const owner = setup(fetcher); await owner.start(); owner.select('night'); expect(state.value).toBe('night'); await tick();
		expect(state.value).toBe('day'); expect(state.error).toContain('Could not save'); owner.destroy();
	});
	it('defers navigation refresh until pending selections are saved', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>()
			.mockResolvedValueOnce(response('auto'))
			.mockReturnValueOnce(promise)
			.mockResolvedValueOnce(response('night'));
		const owner = setup(fetcher);
		await owner.start();
		owner.select('night');
		await owner.refresh();
		expect(state.value).toBe('night');
		expect(fetcher).toHaveBeenCalledTimes(2);
		resolve(response('night'));
		await tick();
		expect(fetcher).toHaveBeenCalledTimes(3);
		expect(state.value).toBe('night');
		expect(state.busy).toBe(false);
		owner.destroy();
	});
	it.each(['before failure', 'during reconciliation'])('keeps a failed save visible after navigation %s', async (timing) => {
		const write = Promise.withResolvers<Response>();
		const reconciliation = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>()
			.mockResolvedValueOnce(response('day'))
			.mockReturnValueOnce(write.promise);
		if (timing === 'during reconciliation') fetcher.mockReturnValueOnce(reconciliation.promise);
		fetcher.mockResolvedValueOnce(response('day'));
		const owner = setup(fetcher);
		await owner.start();
		owner.select('night');
		if (timing === 'during reconciliation') {
			write.resolve(new Response(null, { status: 503 }));
			await tick();
		}
		await owner.refresh();
		if (timing === 'before failure') write.resolve(new Response(null, { status: 503 }));
		else reconciliation.resolve(response('day'));
		await tick();
		expect(state.ready).toBe(true);
		expect(state.value).toBe('day');
		expect(state.error).toContain('Could not save appearance');
		expect(fetcher).toHaveBeenCalledTimes(timing === 'before failure' ? 3 : 4);
		owner.destroy();
	});
	it('reports both save and deferred refresh failures', async () => {
		const write = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>()
			.mockResolvedValueOnce(response('day'))
			.mockReturnValueOnce(write.promise)
			.mockRejectedValueOnce(new Error('offline'));
		const owner = setup(fetcher);
		await owner.start();
		owner.select('night');
		await owner.refresh();
		write.resolve(new Response(null, { status: 503 }));
		await tick();
		expect(state.ready).toBe(false);
		expect(state.error).toContain('Could not save appearance');
		expect(state.error).toContain('Could not load account appearance');
		owner.destroy();
	});
	it('blocks selections while a navigation refresh checks the active account', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockResolvedValueOnce(response('day')).mockReturnValueOnce(promise);
		const owner = setup(fetcher);
		await owner.start();
		const loading = owner.refresh();
		expect(state.ready).toBe(false);
		owner.select('night');
		expect(fetcher).toHaveBeenCalledTimes(2);
		resolve(response('auto', true, 'other'));
		await loading;
		expect(state.ready).toBe(true);
		expect(state.value).toBe('auto');
		owner.destroy();
	});
	it('rechecks the session when navigation occurs during conflict reconciliation', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>()
			.mockResolvedValueOnce(response('day'))
			.mockResolvedValueOnce(new Response(null, { status: 412 }))
			.mockReturnValueOnce(promise)
			.mockResolvedValueOnce(response('night', true, 'latest'));
		const owner = setup(fetcher);
		await owner.start();
		owner.select('night');
		await tick();
		await owner.refresh();
		resolve(response('auto', true, 'intermediate'));
		await tick();
		expect(fetcher).toHaveBeenCalledTimes(4);
		expect(state.value).toBe('night');
		expect(state.ready).toBe(true);
		expect(state.error).toBe('Your session changed — your choice wasn’t saved.');
		owner.destroy();
	});
});

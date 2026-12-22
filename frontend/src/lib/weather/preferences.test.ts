import { describe, expect, it, vi } from 'vitest';
import { createPreferenceOwner, loadPreferences, WeatherSessionExpired } from './preferences';

const place = { version: 1 as const, label: 'Paris', latitude: 48.86, longitude: 2.35 };
const prefs = { location: place, unit: 'C' as const, mode: 'manual' as const };
const precondition = (etag = '"etag-a"', saved = true, userId = 'reader-a') => ({ userId, etag, saved });
function answer(body: unknown = prefs, options: { saved?: boolean; userId?: string; etag?: string | null } = {}) {
	const { saved = true, userId = 'reader-a', etag = '"etag-a"' } = options;
	return new Response(JSON.stringify({ user_id: userId, saved, preferences: body }), {
		headers: etag === null ? {} : { etag }
	});
}

describe('account weather preferences', () => {
	it('requires a valid strong ETag and saved flag on reads', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(answer());
		await expect(loadPreferences(fetcher)).resolves.toEqual({ ...prefs, userId: 'reader-a', saved: true, etag: '"etag-a"' });
		expect(fetcher).toHaveBeenCalledWith('/api/weather/prefs', { cache: 'no-store' });
		for (const response of [
			new Response(JSON.stringify({ user_id: 'reader-a', saved: true, preferences: prefs }), { headers: { etag: 'weak' } }),
			answer(prefs, { etag: null }),
			answer(prefs, { etag: '"bad"tag"' }),
			new Response(JSON.stringify({ user_id: '', saved: true, preferences: prefs }), { headers: { etag: '"etag-a"' } }),
			new Response(JSON.stringify({ user_id: 'reader-a', preferences: prefs }), { headers: { etag: '"etag-a"' } }),
			answer({ ...prefs, mode: 'other' })
		]) {
			await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(response))).rejects.toThrow();
		}
	});
	it('distinguishes expired sessions from transient failures', async () => {
		const unauthorized = vi.fn<typeof fetch>().mockResolvedValue(new Response('', { status: 401 }));
		const unavailable = vi.fn<typeof fetch>().mockResolvedValue(new Response('', { status: 503 }));
		await expect(loadPreferences(unauthorized)).rejects.toBeInstanceOf(WeatherSessionExpired);
		await expect(loadPreferences(unavailable)).rejects.not.toBeInstanceOf(WeatherSessionExpired);
	});
	it('defaults legacy mode to manual and rejects unavailable or malformed reads', async () => {
		const data = { location: place, unit: 'C' };
		await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(answer(data)))).resolves.toEqual({ ...prefs, userId: 'reader-a', saved: true, etag: '"etag-a"' });
		await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(answer({ location: place, unit: 'C', mode: 'device' })))).resolves.toMatchObject({ mode: 'device' });
		for (const response of [new Response('', { status: 503 }), answer({ unit: 'F' })]) {
			await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(response))).rejects.toThrow();
		}
	});
	it('orders writes and a remount read behind the previous panel write', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise).mockResolvedValue(answer());
		const owner = createPreferenceOwner(fetcher);
		owner.save(prefs, precondition(), vi.fn());
		const loading = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		expect(fetcher.mock.calls[0][1]?.headers).toEqual(expect.objectContaining({ 'if-match': '"etag-a"' }));
		resolve(answer());
		await loading;
		expect(fetcher).toHaveBeenCalledTimes(2);
		expect(fetcher.mock.calls[1][1]?.method).toBeUndefined();
	});
	it('uses create-only precondition for unsaved preferences', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(answer({ location: null, unit: 'F', mode: 'manual' }, { saved: true }));
		const owner = createPreferenceOwner(fetcher);
		const done = vi.fn();
		owner.save({ location: null, unit: 'F', mode: 'manual' }, precondition('"default"', false), done);
		await vi.waitFor(() => expect(done).toHaveBeenCalledWith('saved'));
		expect(fetcher.mock.calls[0][1]?.headers).toEqual(expect.objectContaining({ 'if-none-match': '*' }));
		expect(fetcher.mock.calls[0][1]?.headers).not.toHaveProperty('if-match');
	});
	it('sends the remounted panel choice after the old panel finishes', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => answer());
		const owner = createPreferenceOwner(fetcher);
		owner.save(prefs, precondition(), vi.fn());
		const loading = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		resolve(answer());
		const restored = await loading;
		const done = vi.fn();
		owner.save({ location: null, unit: restored.unit, mode: 'manual' }, precondition(restored.etag, restored.saved, restored.userId), done);
		await vi.waitFor(() => expect(done).toHaveBeenCalledWith('saved'));
		expect(fetcher.mock.calls.map((call) => call[1]?.method ?? 'GET')).toEqual(['PUT', 'GET', 'PUT']);
		expect(JSON.parse(String(fetcher.mock.calls[2][1]?.body)).location).toBeNull();
	});
	it('keeps independent layout owners isolated', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const firstFetch = vi.fn<typeof fetch>().mockReturnValue(promise);
		const secondFetch = vi.fn<typeof fetch>().mockResolvedValue(answer());
		const first = createPreferenceOwner(firstFetch);
		const second = createPreferenceOwner(secondFetch);
		first.save(prefs, precondition(), vi.fn());
		await expect(second.load()).resolves.toMatchObject({ userId: 'reader-a', etag: '"etag-a"' });
		expect(firstFetch).toHaveBeenCalledTimes(1);
		expect(secondFetch).toHaveBeenCalledTimes(1);
		resolve(answer());
	});
	it('allows one automatic device refresh per identity and layout', () => {
		const owner = createPreferenceOwner();
		expect(owner.claimDeviceRefresh('')).toBe(false);
		expect(owner.claimDeviceRefresh('session-a')).toBe(true);
		owner.invalidate();
		expect(owner.claimDeviceRefresh('session-a')).toBe(false);
		expect(owner.claimDeviceRefresh('session-b')).toBe(true);
		expect(createPreferenceOwner().claimDeviceRefresh('session-a')).toBe(true);
	});
	it('rejects an in-flight read after identity invalidation', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockReturnValue(promise);
		const owner = createPreferenceOwner(fetcher);
		const listener = vi.fn();
		const unsubscribe = owner.subscribe(listener);
		const stale = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.invalidate();
		expect(listener).toHaveBeenCalledOnce();
		resolve(answer());
		await expect(stale).rejects.toThrow('Weather session changed');
		unsubscribe();
		owner.invalidate();
		expect(listener).toHaveBeenCalledOnce();
	});
	it('loads the new session even if an invalidated old read ignores abort', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => answer(prefs, { etag: '"etag-b"', userId: 'reader-b' }));
		const owner = createPreferenceOwner(fetcher);
		const stale = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.invalidate();
		expect((fetcher.mock.calls[0][1]?.signal as AbortSignal).aborted).toBe(true);
		await expect(owner.load()).resolves.toMatchObject({ userId: 'reader-b', etag: '"etag-b"' });
		resolve(answer());
		await expect(stale).rejects.toThrow('Weather session changed');
	});
	it('does not report a stale 401 as expiration of the replacement session', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => answer(prefs, { etag: '"etag-b"', userId: 'reader-b' }));
		const owner = createPreferenceOwner(fetcher);
		const stale = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.invalidate();
		await expect(owner.load()).resolves.toMatchObject({ etag: '"etag-b"' });
		resolve(new Response('', { status: 401 }));
		await expect(stale).rejects.toThrow('Weather session changed');
	});
	it('re-reads if a write starts while a read is in flight', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementationOnce(async () => answer())
			.mockImplementationOnce(async () => answer({ ...prefs, unit: 'F' }, { etag: '"etag-c"' }));
		const owner = createPreferenceOwner(fetcher);
		const loading = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.save({ ...prefs, unit: 'F' }, precondition(), vi.fn());
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
		resolve(answer());
		await expect(loading).resolves.toMatchObject({ unit: 'F' });
		expect(fetcher).toHaveBeenCalledTimes(3);
	});
	it('refreshes only after pending writes settle', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => answer());
		const owner = createPreferenceOwner(fetcher);
		const report = vi.fn();
		owner.save(prefs, precondition(), report);
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.invalidate();
		const refresh = owner.load();
		expect(fetcher).toHaveBeenCalledTimes(1);
		resolve(answer());
		await expect(refresh).resolves.toMatchObject({ etag: '"etag-a"' });
		expect(report).toHaveBeenCalledWith('saved');
		expect(fetcher).toHaveBeenCalledTimes(2);
	});
	it.each([401, 412])('drops queued writes after session failure %s without retrying', async (status) => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise);
		const owner = createPreferenceOwner(fetcher);
		const second = vi.fn();
		owner.save(prefs, precondition(), vi.fn());
		owner.save({ ...prefs, location: null }, precondition(), second);
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		resolve(new Response('', { status }));
		await vi.waitFor(() => expect(second).toHaveBeenCalledWith('session'));
		expect(fetcher).toHaveBeenCalledTimes(1);
	});
	it('rejects a successful response belonging to a different session or missing its ETag', async () => {
		for (const response of [answer(prefs, { userId: 'reader-b' }), answer(prefs, { etag: null })]) {
			const owner = createPreferenceOwner(vi.fn<typeof fetch>().mockResolvedValue(response));
			const report = vi.fn();
			owner.save(prefs, precondition(), report);
			await vi.waitFor(() => expect(report).toHaveBeenCalledWith('session'));
		}
	});
});

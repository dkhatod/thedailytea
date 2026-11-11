import { describe, expect, it, vi } from 'vitest';
import { createPreferenceOwner, loadPreferences, WeatherSessionExpired } from './preferences';

const place = { version: 1 as const, label: 'Paris', latitude: 48.86, longitude: 2.35 };
const prefs = { location: place, unit: 'C' as const, mode: 'manual' as const };
const envelope = (token = 'token-a') => ({ user_id: 'reader-a', saved: true, write_token: token, preferences: prefs });

describe('account weather preferences', () => {
	it('requires a valid session token on reads', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(envelope())));
		await expect(loadPreferences(fetcher)).resolves.toEqual({ ...prefs, userId: 'reader-a', writeToken: 'token-a' });
		expect(fetcher).toHaveBeenCalledWith('/api/weather/prefs', { cache: 'no-store' });
		for (const data of [{ ...envelope(), user_id: '' }, { ...envelope(), write_token: '' }, { ...envelope(), write_token: undefined }, { ...envelope(), preferences: { ...prefs, mode: 'other' } }]) {
			await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(data))))).rejects.toThrow();
		}
	});
	it('distinguishes expired sessions from transient failures', async () => {
		const unauthorized = vi.fn<typeof fetch>().mockResolvedValue(new Response('', { status: 401 }));
		const unavailable = vi.fn<typeof fetch>().mockResolvedValue(new Response('', { status: 503 }));
		await expect(loadPreferences(unauthorized)).rejects.toBeInstanceOf(WeatherSessionExpired);
		await expect(loadPreferences(unavailable)).rejects.not.toBeInstanceOf(WeatherSessionExpired);
	});
	it('defaults legacy mode to manual and rejects unavailable or malformed reads', async () => {
		const data = { ...envelope(), preferences: { location: place, unit: 'C' } };
		const device = { ...envelope(), preferences: { ...prefs, mode: 'device' } };
		await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(device))))).resolves.toMatchObject({ mode: 'device' });
		await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(data))))).resolves.toEqual({ ...prefs, userId: 'reader-a', writeToken: 'token-a' });
		for (const response of [new Response('', { status: 503 }), new Response(JSON.stringify({ ...envelope(), preferences: { unit: 'F' } }))]) {
			await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(response))).rejects.toThrow();
		}
	});
	it('orders writes and a remount read behind the previous panel write', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise).mockResolvedValue(new Response(JSON.stringify(envelope())));
		const owner = createPreferenceOwner(fetcher);
		owner.save(prefs, 'token-a', vi.fn());
		const loading = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		expect(fetcher.mock.calls[0][1]?.headers).toEqual(expect.objectContaining({ 'x-weather-token': 'token-a' }));
		resolve(new Response(JSON.stringify(envelope())));
		await loading;
		expect(fetcher).toHaveBeenCalledTimes(2);
		expect(fetcher.mock.calls[1][1]?.method).toBeUndefined();
	});
	it('sends the remounted panel choice after the old panel finishes', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => new Response(JSON.stringify(envelope())));
		const owner = createPreferenceOwner(fetcher);
		owner.save(prefs, 'token-a', vi.fn());
		const loading = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		resolve(new Response(JSON.stringify(envelope())));
		const restored = await loading;
		const done = vi.fn();
		owner.save({ location: null, unit: restored.unit, mode: 'manual' }, restored.writeToken, done);
		await vi.waitFor(() => expect(done).toHaveBeenCalledWith('saved'));
		expect(fetcher.mock.calls.map((call) => call[1]?.method ?? 'GET')).toEqual(['PUT', 'GET', 'PUT']);
		expect(JSON.parse(String(fetcher.mock.calls[2][1]?.body)).location).toBeNull();
	});
	it('keeps independent layout owners isolated', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const firstFetch = vi.fn<typeof fetch>().mockReturnValue(promise);
		const secondFetch = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(envelope())));
		const first = createPreferenceOwner(firstFetch);
		const second = createPreferenceOwner(secondFetch);
		first.save(prefs, 'token-a', vi.fn());
		await expect(second.load()).resolves.toMatchObject({ writeToken: 'token-a' });
		expect(firstFetch).toHaveBeenCalledTimes(1);
		expect(secondFetch).toHaveBeenCalledTimes(1);
		resolve(new Response(JSON.stringify(envelope())));
	});
	it('allows one automatic device refresh per session and layout', () => {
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
		resolve(new Response(JSON.stringify(envelope())));
		await expect(stale).rejects.toThrow('Weather session changed');
		unsubscribe();
		owner.invalidate();
		expect(listener).toHaveBeenCalledOnce();
	});
	it('loads the new session even if an invalidated old read ignores abort', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => new Response(JSON.stringify(envelope('token-b'))));
		const owner = createPreferenceOwner(fetcher);
		const stale = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.invalidate();
		expect((fetcher.mock.calls[0][1]?.signal as AbortSignal).aborted).toBe(true);
		await expect(owner.load()).resolves.toMatchObject({ writeToken: 'token-b' });
		resolve(new Response(JSON.stringify(envelope('token-a'))));
		await expect(stale).rejects.toThrow('Weather session changed');
	});
	it('does not report a stale 401 as expiration of the replacement session', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => new Response(JSON.stringify(envelope('token-b'))));
		const owner = createPreferenceOwner(fetcher);
		const stale = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.invalidate();
		await expect(owner.load()).resolves.toMatchObject({ writeToken: 'token-b' });
		resolve(new Response('', { status: 401 }));
		await expect(stale).rejects.toThrow('Weather session changed');
	});
	it('re-reads if a write starts while a read is in flight', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementationOnce(async () => new Response(JSON.stringify(envelope())))
			.mockImplementationOnce(async () => new Response(JSON.stringify({ ...envelope(), preferences: { ...prefs, unit: 'F' } })));
		const owner = createPreferenceOwner(fetcher);
		const loading = owner.load();
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.save({ ...prefs, unit: 'F' }, 'token-a', vi.fn());
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
		resolve(new Response(JSON.stringify(envelope())));
		await expect(loading).resolves.toMatchObject({ unit: 'F' });
		expect(fetcher).toHaveBeenCalledTimes(3);
	});
	it('refreshes only after pending writes settle', async () => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise)
			.mockImplementation(async () => new Response(JSON.stringify(envelope())));
		const owner = createPreferenceOwner(fetcher);
		const report = vi.fn();
		owner.save(prefs, 'token-a', report);
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		owner.invalidate();
		const refresh = owner.load();
		expect(fetcher).toHaveBeenCalledTimes(1);
		resolve(new Response(JSON.stringify(envelope())));
		await expect(refresh).resolves.toMatchObject({ writeToken: 'token-a' });
		expect(report).toHaveBeenCalledWith('saved');
		expect(fetcher).toHaveBeenCalledTimes(2);
	});
	it.each([401, 409])('drops queued writes after session failure %s without retrying', async (status) => {
		const { promise, resolve } = Promise.withResolvers<Response>();
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => promise);
		const owner = createPreferenceOwner(fetcher);
		const second = vi.fn();
		owner.save(prefs, 'token-a', vi.fn());
		owner.save({ ...prefs, location: null }, 'token-a', second);
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		resolve(new Response('', { status }));
		await vi.waitFor(() => expect(second).toHaveBeenCalledWith('session'));
		expect(fetcher).toHaveBeenCalledTimes(1);
	});
	it('rejects a successful response belonging to a different session', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(envelope('token-b'))));
		const owner = createPreferenceOwner(fetcher);
		const report = vi.fn();
		owner.save(prefs, 'token-a', report);
		await vi.waitFor(() => expect(report).toHaveBeenCalledWith('session'));
	});
});

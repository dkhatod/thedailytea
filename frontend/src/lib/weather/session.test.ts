import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createWeatherSession } from './session';
import { fetchWeather } from './provider';
import { loadPreferences } from './preferences';

vi.mock('./provider', () => ({ fetchWeather: vi.fn() }));
vi.mock('./preferences', () => ({ loadPreferences: vi.fn(), createPreferenceOwner: () => ({ load: loadPreferences }) }));
const place = { version: 1 as const, label: 'Paris', latitude: 48.86, longitude: 2.35 };
const other = { ...place, label: 'Tokyo', latitude: 35.68, longitude: 139.69 };
const solar = { observedAt: Date.now(), isDay: false, transitions: [], validUntil: Date.now() + 86400000 };
const weather = { observedAt: Date.now(), temperature: 20, condition: 'Rain', theme: 'rain' as const, solar };
function store() {
	const data = new Map<string, string>();
	return { getItem: (key: string) => data.get(key) ?? null, setItem: (key: string, value: string) => { data.set(key, value); }, removeItem: (key: string) => { data.delete(key); } } as Storage;
}
beforeEach(() => { vi.resetAllMocks(); vi.mocked(fetchWeather).mockResolvedValue(weather); vi.mocked(loadPreferences).mockResolvedValue({ location: place, unit: 'F', mode: 'manual', userId: 'reader-a', writeToken: 'token-a' }); });
describe('shared weather session', () => {
	it('restores through the supplied layout preference owner', async () => {
		const load = vi.fn().mockResolvedValue({ location: null, unit: 'F', mode: 'manual', userId: 'reader-a', writeToken: 'layout-token' });
		const session = createWeatherSession(null, vi.fn(), { load, save: vi.fn(), invalidate: vi.fn(), subscribe: vi.fn(() => () => {}), claimDeviceRefresh: vi.fn() });
		await session.restore();
		expect(load).toHaveBeenCalledOnce();
		expect(loadPreferences).not.toHaveBeenCalled();
	});
	it('restores once, shares the request and reuses tab storage after reload', async () => {
		const storage = store();
		const update = vi.fn();
		const session = createWeatherSession(storage, update);
		await session.restore();
		await session.get(place, new AbortController().signal);
		expect(fetchWeather).toHaveBeenCalledTimes(1);
		const second = createWeatherSession(storage, update);
		await second.restore();
		expect(fetchWeather).toHaveBeenCalledTimes(1);
		expect(update).toHaveBeenLastCalledWith(solar);
	});
	it('hides solar during revalidation and reuses fresh weather for the same session', async () => {
		const update = vi.fn();
		const session = createWeatherSession(store(), update);
		await session.restore();
		expect(fetchWeather).toHaveBeenCalledTimes(1);
		session.suspend();
		expect(update).toHaveBeenLastCalledWith(null);
		session.verifyIdentity('reader-a', 'token-a');
		session.setLocation(place);
		await session.get(place, new AbortController().signal);
		expect(update).toHaveBeenLastCalledWith(solar);
		expect(fetchWeather).toHaveBeenCalledTimes(1);
	});
	it.each([['reader-b', 'token-b'], ['reader-a', 'token-b']])(
		'does not reuse another session cache for %s',
		async (userId, writeToken) => {
			const update = vi.fn();
			const session = createWeatherSession(store(), update);
			await session.restore();
			session.suspend();
			session.verifyIdentity(userId, writeToken);
			session.setLocation(place);
			expect(update).toHaveBeenLastCalledWith(null);
			await session.get(place, new AbortController().signal);
			expect(fetchWeather).toHaveBeenCalledTimes(2);
		}
	);
	it('rejects a prior account tab cache after reload, even at the same place', async () => {
		const storage = store();
		await createWeatherSession(storage, vi.fn()).restore();
		vi.mocked(loadPreferences).mockResolvedValue({ location: place, unit: 'F', mode: 'manual', userId: 'reader-b', writeToken: 'token-b' });
		const { promise, resolve } = Promise.withResolvers<typeof weather>();
		vi.mocked(fetchWeather).mockReturnValueOnce(promise);
		const update = vi.fn();
		const loading = createWeatherSession(storage, update).restore();
		await vi.waitFor(() => expect(fetchWeather).toHaveBeenCalledTimes(2));
		expect(update).toHaveBeenLastCalledWith(null);
		resolve(weather);
		await loading;
	});
	it('reports unavailable solar data when the weather provider omits it', async () => {
		vi.mocked(fetchWeather).mockResolvedValue({ observedAt: Date.now(), temperature: 20, condition: 'Rain', theme: 'rain', solar: null });
		const update = vi.fn();
		const session = createWeatherSession(null, update);
		session.setLocation(place);
		await session.get(place, new AbortController().signal);
		expect(update).toHaveBeenLastCalledWith(null);
	});
	it('does not let a late restore override a newly selected or cleared location', async () => {
		let finish!: (value: Awaited<ReturnType<typeof loadPreferences>>) => void;
		vi.mocked(loadPreferences).mockReturnValue(new Promise(resolve => { finish = resolve; }));
		const update = vi.fn();
		const session = createWeatherSession(null, update);
		const loading = session.restore();
		await Promise.resolve();
		session.setLocation(other);
		finish({ location: place, unit: 'F', mode: 'manual', userId: 'reader-a', writeToken: 'token-a' });
		await loading;
		expect(fetchWeather).not.toHaveBeenCalled();
		await session.get(other, new AbortController().signal);
		session.setLocation(null);
		expect(update).toHaveBeenLastCalledWith(null);
	});
	it('refreshes expired solar even while the weather observation is fresh', async () => {
		const update = vi.fn();
		const session = createWeatherSession(null, update);
		const expired = { ...solar, validUntil: Date.now() - 1 };
		vi.mocked(fetchWeather).mockResolvedValueOnce({ ...weather, solar: expired }).mockResolvedValueOnce(weather);
		session.setLocation(place);
		await session.get(place, new AbortController().signal);
		await session.get(place, new AbortController().signal);
		expect(fetchWeather).toHaveBeenCalledTimes(2);
		expect(update).toHaveBeenLastCalledWith(solar);
	});
	it('does not publish a weather response for a location replaced while loading', async () => {
		const { promise, resolve } = Promise.withResolvers<typeof weather>();
		vi.mocked(fetchWeather).mockReturnValueOnce(promise);
		const update = vi.fn();
		const session = createWeatherSession(null, update);
		session.setLocation(place);
		const loading = session.get(place, new AbortController().signal);
		session.setLocation(other);
		resolve(weather);
		await loading;
		expect(update).toHaveBeenLastCalledWith(null);
	});
});

import { locationRecord, type TemperatureUnit, type WeatherLocation } from './weather';

export type WeatherMode = 'manual' | 'device';
export interface WeatherPreferences { location: WeatherLocation | null; unit: TemperatureUnit; mode: WeatherMode }
export interface LoadedWeatherPreferences extends WeatherPreferences { userId: string; writeToken: string }
export type WeatherSaveResult = 'saved' | 'failed' | 'session';
export interface WeatherPreferenceOwner {
	load(): Promise<LoadedWeatherPreferences>;
	save(preferences: WeatherPreferences, token: string, onResult: (result: WeatherSaveResult) => void): void;
	invalidate(): void;
	subscribe(listener: () => void): () => void;
	claimDeviceRefresh(token: string): boolean;
}

export class WeatherSessionExpired extends Error {}

export async function loadPreferences(fetcher: typeof fetch = fetch, signal?: AbortSignal): Promise<LoadedWeatherPreferences> {
	const response = await fetcher('/api/weather/prefs', { cache: 'no-store', ...(signal ? { signal } : {}) });
	if (!response.ok) {
		if (response.status === 401) throw new WeatherSessionExpired('Weather session expired');
		await response.arrayBuffer().catch(() => {});
		throw new Error('Weather preferences unavailable');
	}
	const data = await response.json();
	const prefs = data?.preferences;
	if (typeof data?.saved !== 'boolean' || typeof data?.user_id !== 'string' || !data.user_id || typeof data?.write_token !== 'string' || !data.write_token || !prefs || (prefs.unit !== 'F' && prefs.unit !== 'C')) throw new Error('Invalid weather preferences');

	if (prefs.mode !== undefined && prefs.mode !== 'manual' && prefs.mode !== 'device') throw new Error('Invalid weather mode');
	let location: WeatherLocation | null = null;
	if (prefs.location !== null) {
		if (!prefs.location || prefs.location.version !== 1 || typeof prefs.location.label !== 'string') throw new Error('Invalid weather location');
		location = locationRecord(prefs.location.label, prefs.location.latitude, prefs.location.longitude);
	}
	return { location, unit: prefs.unit, mode: prefs.mode ?? 'manual', userId: data.user_id, writeToken: data.write_token };
}

/** A layout-scoped owner orders reads and writes across panel mounts. */
export function createPreferenceOwner(fetcher: typeof fetch = fetch): WeatherPreferenceOwner {
	let writes: Promise<void> = Promise.resolve();
	let writeRevision = 0;
	const deviceRefreshes = new Set<string>();
	const invalid = new Set<string>();
	let epoch = 0;
	const listeners = new Set<() => void>();
	const reads = new Set<AbortController>();
	async function load(): Promise<LoadedWeatherPreferences> {
		const ticket = epoch;
		const controller = new AbortController();
		reads.add(controller);
		try {
			for (;;) {
				const revision = writeRevision;
				await writes;
				if (ticket !== epoch) throw new Error('Weather session changed');
				if (revision !== writeRevision) continue;
				const preferences = await loadPreferences(fetcher, controller.signal);
				if (ticket !== epoch) throw new Error('Weather session changed');
				if (revision === writeRevision) return preferences;
			}
		} catch (error) {
			if (ticket !== epoch) throw new Error('Weather session changed');
			throw error;
		} finally {
			reads.delete(controller);
		}
	}
	function save(preferences: WeatherPreferences, token: string, onResult: (result: WeatherSaveResult) => void) {
		++writeRevision;
		const body = JSON.stringify(preferences);
		writes = writes.then(async () => {
			let result: WeatherSaveResult = 'failed';
			if (!token || invalid.has(token)) result = 'session';
			else {
				try {
					const response = await fetcher('/api/weather/prefs', { method: 'PUT', headers: { 'content-type': 'application/json', 'x-weather-token': token }, body });
					if (response.status === 401 || response.status === 409) result = 'session';
					else if (response.ok) {
						const data = await response.json().catch(() => null);
						result = data?.write_token === token ? 'saved' : 'session';
					}
				} catch { /* Report failures without breaking the queue. */ }
			}
			if (result === 'session') invalid.add(token);
			try { onResult(result); } catch { /* A detached consumer must not break the queue. */ }
		});
	}
	function invalidate() {
		epoch++;
		for (const controller of reads) controller.abort();
		for (const listener of listeners) listener();
	}
	function subscribe(listener: () => void) {
		listeners.add(listener);
		return () => { listeners.delete(listener); };
	}
	function claimDeviceRefresh(token: string) {
		if (!token || deviceRefreshes.has(token)) return false;
		deviceRefreshes.add(token);
		return true;
	}
	return { load, save, invalidate, subscribe, claimDeviceRefresh };
}

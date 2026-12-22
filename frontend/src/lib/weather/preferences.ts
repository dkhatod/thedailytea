import { locationRecord, type TemperatureUnit, type WeatherLocation } from './weather';

export type WeatherMode = 'manual' | 'device';
export interface WeatherPreferences { location: WeatherLocation | null; unit: TemperatureUnit; mode: WeatherMode }
export interface WeatherWritePrecondition { userId: string; etag: string; saved: boolean }
export interface LoadedWeatherPreferences extends WeatherPreferences, WeatherWritePrecondition {}
export type WeatherSaveResult = 'saved' | 'failed' | 'session';
export interface WeatherPreferenceOwner {
	load(): Promise<LoadedWeatherPreferences>;
	save(preferences: WeatherPreferences, precondition: WeatherWritePrecondition, onResult: (result: WeatherSaveResult) => void): void;
	invalidate(): void;
	subscribe(listener: () => void): () => void;
	claimDeviceRefresh(identity: string): boolean;
}

export class WeatherSessionExpired extends Error {}

export function validStrongEtag(value: string | null): value is string {
	return typeof value === 'string' && value.length > 2 && value.startsWith('"') && value.endsWith('"') && !value.slice(1, -1).includes('"');
}

export async function loadPreferences(fetcher: typeof fetch = fetch, signal?: AbortSignal): Promise<LoadedWeatherPreferences> {
	const response = await fetcher('/api/weather/prefs', { cache: 'no-store', ...(signal ? { signal } : {}) });
	if (!response.ok) {
		if (response.status === 401) throw new WeatherSessionExpired('Weather session expired');
		await response.arrayBuffer().catch(() => {});
		throw new Error('Weather preferences unavailable');
	}
	const etag = response.headers.get('etag');
	const data = await response.json();
	const prefs = data?.preferences;
	if (!validStrongEtag(etag) || typeof data?.saved !== 'boolean' || typeof data?.user_id !== 'string' || !data.user_id || !prefs || (prefs.unit !== 'F' && prefs.unit !== 'C')) throw new Error('Invalid weather preferences');

	if (prefs.mode !== undefined && prefs.mode !== 'manual' && prefs.mode !== 'device') throw new Error('Invalid weather mode');
	let location: WeatherLocation | null = null;
	if (prefs.location !== null) {
		if (!prefs.location || prefs.location.version !== 1 || typeof prefs.location.label !== 'string') throw new Error('Invalid weather location');
		location = locationRecord(prefs.location.label, prefs.location.latitude, prefs.location.longitude);
	}
	return { location, unit: prefs.unit, mode: prefs.mode ?? 'manual', userId: data.user_id, saved: data.saved, etag };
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
	function save(preferences: WeatherPreferences, precondition: WeatherWritePrecondition, onResult: (result: WeatherSaveResult) => void) {
		++writeRevision;
		const body = JSON.stringify(preferences);
		writes = writes.then(async () => {
			let result: WeatherSaveResult = 'failed';
			if (!precondition.userId || !validStrongEtag(precondition.etag) || invalid.has(precondition.etag)) result = 'session';
			else {
				const headers: Record<string, string> = {
					'content-type': 'application/json',
					...(precondition.saved ? { 'if-match': precondition.etag } : { 'if-none-match': '*' })
				};
				try {
					const response = await fetcher('/api/weather/prefs', { method: 'PUT', headers, body });
					if (response.status === 401 || response.status === 412) result = 'session';
					else if (response.ok) {
						const data = await response.json().catch(() => null);
						const etag = response.headers.get('etag');
						result = data?.user_id === precondition.userId && data?.saved === true && validStrongEtag(etag) ? 'saved' : 'session';
					}
				} catch { /* Report failures without breaking the queue. */ }
			}
			if (result === 'session') invalid.add(precondition.etag);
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
	function claimDeviceRefresh(identity: string) {
		if (!identity || deviceRefreshes.has(identity)) return false;
		deviceRefreshes.add(identity);
		return true;
	}
	return { load, save, invalidate, subscribe, claimDeviceRefresh };
}

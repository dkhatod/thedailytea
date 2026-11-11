import { locationRecord, type TemperatureUnit, type WeatherLocation } from './weather';

export type WeatherMode = 'manual' | 'device';
export interface WeatherPreferences { location: WeatherLocation | null; unit: TemperatureUnit; mode: WeatherMode }

export async function loadPreferences(fetcher: typeof fetch = fetch): Promise<WeatherPreferences> {
	const response = await fetcher('/api/weather/prefs', { cache: 'no-store' });
	if (!response.ok) {
		await response.arrayBuffer().catch(() => {});
		throw new Error('Weather preferences unavailable');
	}
	const data = await response.json();
	const prefs = data?.preferences;
	if (typeof data?.saved !== 'boolean' || !prefs || (prefs.unit !== 'F' && prefs.unit !== 'C')) throw new Error('Invalid weather preferences');

	if (prefs.mode !== undefined && prefs.mode !== 'manual' && prefs.mode !== 'device') throw new Error('Invalid weather mode');
	let location: WeatherLocation | null = null;
	if (prefs.location !== null) {
		if (!prefs.location || prefs.location.version !== 1 || typeof prefs.location.label !== 'string') throw new Error('Invalid weather location');
		location = locationRecord(prefs.location.label, prefs.location.latitude, prefs.location.longitude);
	}
	return { location, unit: prefs.unit, mode: prefs.mode ?? 'manual' };
}

/** Serialize full snapshots so an earlier request cannot finish after a later one. */
export function preferenceWriter(onResult: (ok: boolean) => void, fetcher: typeof fetch = fetch) {
	let pending = Promise.resolve();
	let revision = 0;
	return (preferences: WeatherPreferences) => {
		const current = ++revision;
		const body = JSON.stringify(preferences);
		pending = pending.then(async () => {
			let ok = false;
			try {
				const response = await fetcher('/api/weather/prefs', { method: 'PUT', headers: { 'content-type': 'application/json' }, body });
				ok = response.ok;
			} catch { /* Report failed writes without breaking the queue. */ }
			if (current === revision) onResult(ok);
		});
	};
}

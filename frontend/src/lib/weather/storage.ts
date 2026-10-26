import { locationRecord, type TemperatureUnit, type WeatherLocation } from './weather';
export const STORAGE_KEY = 'dailytea.weather.location.v1';
export const UNIT_STORAGE_KEY = 'dailytea.weather.unit.v1';
export type LocationStorage = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>;
export function loadTemperatureUnit(storage: LocationStorage): TemperatureUnit {
	try { return storage.getItem(UNIT_STORAGE_KEY) === 'C' ? 'C' : 'F'; } catch { return 'F'; }
}
export function saveTemperatureUnit(storage: LocationStorage, unit: TemperatureUnit): boolean {
	try { storage.setItem(UNIT_STORAGE_KEY, unit); return true; } catch { return false; }
}
export function parseLocation(raw: string | null): WeatherLocation | null {
	try {
		if (!raw || raw.length > 1000) return null;
		const value = JSON.parse(raw);
		if (value?.version !== 1 || typeof value.label !== 'string') return null;
		return locationRecord(value.label, value.latitude, value.longitude);
	} catch { return null; }
}
export function loadLocation(storage: LocationStorage): WeatherLocation | null {
	try { return parseLocation(storage.getItem(STORAGE_KEY)); } catch { return null; }
}
export function saveLocation(storage: LocationStorage, location: WeatherLocation | null): boolean {
	try {
		if (location) storage.setItem(STORAGE_KEY, JSON.stringify(locationRecord(location.label, location.latitude, location.longitude)));
		else storage.removeItem(STORAGE_KEY);
		return true;
	} catch { return false; }
}

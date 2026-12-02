import { locationRecord, parseWeather, type City, type WeatherLocation } from './weather';
export const REQUEST_TIMEOUT_MS = 10000;
export type WeatherFetch = typeof fetch;
async function request(url: URL, signal: AbortSignal, fetcher: WeatherFetch, timeout = REQUEST_TIMEOUT_MS): Promise<unknown> {
	const controller = new AbortController();
	const abort = () => controller.abort();
	signal.addEventListener('abort', abort, { once: true });
	if (signal.aborted) controller.abort();
	const timer = setTimeout(abort, timeout);
	try {
		const response = await fetcher(url, { signal: controller.signal, credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error' });
		if (!response.ok) throw new Error('Weather provider unavailable');
		return await response.json();
	} finally { clearTimeout(timer); signal.removeEventListener('abort', abort); }
}
export function parseCities(value: unknown): City[] {
	const results = (value as { results?: unknown } | null)?.results;
	if (results === undefined) return [];
	if (!Array.isArray(results)) throw new Error('Invalid city response');
	const cities: City[] = [];
	for (const result of results.slice(0, 10)) {
		if (!result || typeof result !== 'object') continue;
		const { id, name, admin1, country, latitude, longitude } = result;
		if (!Number.isSafeInteger(id) || typeof name !== 'string' || typeof country !== 'string') continue;
		const label = [...new Set([name, typeof admin1 === 'string' ? admin1 : '', country].filter(Boolean))].join(', ');
		try { if (!cities.some(city => city.id === id)) cities.push({ ...locationRecord(label, latitude, longitude), id }); } catch { /* Ignore malformed provider results. */ }
	}
	return cities;
}
export async function searchCities(query: string, signal: AbortSignal, fetcher: WeatherFetch = fetch): Promise<City[]> {
	const name = query.trim();
	if (name.length < 2 || name.length > 100) throw new Error('Enter a city name between 2 and 100 characters');
	const url = new URL('https://geocoding-api.open-meteo.com/v1/search');
	url.search = new URLSearchParams({ name, count: '8', language: 'en', format: 'json' }).toString();
	return parseCities(await request(url, signal, fetcher));
}
export async function reverseLocation(location: WeatherLocation, signal: AbortSignal, fetcher: WeatherFetch = fetch): Promise<string | null> {
	const place = locationRecord(location.label, location.latitude, location.longitude);
	const url = new URL('https://api.bigdatacloud.net/data/reverse-geocode-client');
	url.search = new URLSearchParams({ latitude: String(place.latitude), longitude: String(place.longitude), localityLanguage: 'en' }).toString();
	const result = await request(url, signal, fetcher, 3000) as { city?: unknown; locality?: unknown; principalSubdivision?: unknown } | null;
	const localName = [result?.locality, result?.city].find((name): name is string => typeof name === 'string' && !!name.trim());
	const parts = [localName, result?.principalSubdivision]
		.filter((part): part is string => typeof part === 'string' && !!part.trim())
		.map((part) => part.trim());
	const label = [...new Set(parts)].join(', ');
	return label && label.length <= 200 ? label : null;
}
export async function fetchWeather(location: WeatherLocation, signal: AbortSignal, fetcher: WeatherFetch = fetch) {
	const place = locationRecord(location.label, location.latitude, location.longitude);
	const url = new URL('https://api.open-meteo.com/v1/forecast');
	url.search = new URLSearchParams({ latitude: String(place.latitude), longitude: String(place.longitude), current: 'temperature_2m,weather_code,wind_speed_10m,is_day', daily: 'sunrise,sunset', temperature_unit: 'celsius', wind_speed_unit: 'kmh', timeformat: 'unixtime', timezone: 'UTC', past_days: '1', forecast_days: '3' }).toString();
	return parseWeather(await request(url, signal, fetcher));
}

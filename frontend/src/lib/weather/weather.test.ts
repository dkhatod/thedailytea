import { describe, expect, it, vi, afterEach } from 'vitest';
import { coordinatesValid, formatTemperature, isFresh, locationRecord, MAX_AGE_MS, parseWeather, weatherTheme } from './weather';
import { loadLocation, loadTemperatureUnit, parseLocation, saveLocation, saveTemperatureUnit, STORAGE_KEY, UNIT_STORAGE_KEY } from './storage';
import { fetchWeather, parseCities, REQUEST_TIMEOUT_MS, reverseLocation, searchCities } from './provider';

const now = Date.now();
const current = { temperature_2m: 20, weather_code: 0, wind_speed_10m: 10, time: Math.floor(now / 1000) };
const place = locationRecord('Blacksburg, Virginia, United States', 37.2296, -80.4139);
afterEach(() => { vi.useRealTimers(); });

describe('temperature display preference', () => {
	it('defaults to Fahrenheit and converts from the unrounded Celsius reading', () => {
		expect(formatTemperature(0)).toBe('32°F');
		expect(formatTemperature(21)).toBe('70°F');
		expect(formatTemperature(21.4)).toBe('71°F');
		expect(formatTemperature(-40)).toBe('-40°F');
		expect(formatTemperature(21.4, 'C')).toBe('21°C');
		expect(formatTemperature(-0.1, 'C')).toBe('0°C');
	});
	it('restores only valid units, saves separately from location, and handles blocked storage', () => {
		const storage = { getItem: vi.fn((): string | null => null), setItem: vi.fn(), removeItem: vi.fn() };
		for (const value of [null, 'F', 'invalid', 'c', '{}']) {
			storage.getItem.mockReturnValue(value);
			expect(loadTemperatureUnit(storage)).toBe('F');
		}
		storage.getItem.mockReturnValue('C');
		expect(loadTemperatureUnit(storage)).toBe('C');
		expect(saveTemperatureUnit(storage, 'C')).toBe(true);
		expect(storage.setItem).toHaveBeenCalledWith(UNIT_STORAGE_KEY, 'C');
		expect(storage.removeItem).not.toHaveBeenCalled();
		storage.getItem.mockImplementation(() => { throw new Error('blocked'); });
		storage.setItem.mockImplementation(() => { throw new Error('blocked'); });
		expect(loadTemperatureUnit(storage)).toBe('F');
		expect(saveTemperatureUnit(storage, 'C')).toBe(false);
	});
});

describe('weather and location validation', () => {
	it('rounds coordinates to city-level precision and validates records', () => {
		expect(place.latitude).toBe(37.23);
		expect(place.longitude).toBe(-80.41);
		expect(parseLocation(JSON.stringify(place))).toEqual(place);
		for (const raw of ['null', '{}', '{', JSON.stringify({ ...place, version: 2 }), JSON.stringify({ ...place, latitude: 91 }), JSON.stringify({ ...place, longitude: '1' }), JSON.stringify({ ...place, label: '' })]) expect(parseLocation(raw)).toBeNull();
		expect(coordinatesValid(NaN, 1)).toBe(false);
		expect(coordinatesValid(0, Infinity)).toBe(false);
	});
	it('handles unavailable storage and clearing without throwing', () => {
		const storage = { getItem: vi.fn(() => JSON.stringify(place)), setItem: vi.fn(), removeItem: vi.fn() };
		expect(loadLocation(storage)).toEqual(place);
		expect(saveLocation(storage, place)).toBe(true);
		expect(storage.setItem).toHaveBeenCalledWith(STORAGE_KEY, JSON.stringify(place));
		expect(saveLocation(storage, null)).toBe(true);
		expect(storage.removeItem).toHaveBeenCalledWith(STORAGE_KEY);
		storage.getItem.mockImplementation(() => { throw new Error('blocked'); });
		storage.setItem.mockImplementation(() => { throw new Error('blocked'); });
		expect(loadLocation(storage)).toBeNull();
		expect(saveLocation(storage, place)).toBe(false);
	});
	it('maps all themes deterministically without inventing unknown conditions', () => {
		for (const [code, temp, wind, theme] of [[0, 20, 0, 'clear'], [0, 33, 0, 'heat'], [3, 20, 0, 'cloudy'], [61, 20, 0, 'rain'], [95, 20, 0, 'thunder'], [71, -1, 0, 'snow'], [75, -1, 60, 'blizzard'], [45, 20, 0, 'fog'], [0, 20, 45, 'wind'], [999, 40, 60, 'neutral']] as const) expect(weatherTheme(code, temp, wind)).toBe(theme);
		expect(parseWeather({ current }, now).theme).toBe('clear');
		expect(parseWeather({ current: { ...current, weather_code: 999 } }, now).condition).toBe('Unknown conditions');
	});
	it('rejects stale, future, and malformed observations', () => {
		expect(isFresh(now - MAX_AGE_MS - 1, now)).toBe(false);
		expect(isFresh(now + 300001, now)).toBe(false);
		for (const value of [null, {}, { current: { ...current, temperature_2m: '20' } }, { current: { ...current, time: (now - MAX_AGE_MS - 1000) / 1000 } }, { current: { ...current, wind_speed_10m: NaN } }]) expect(() => parseWeather(value, now)).toThrow();
	});
	it('extracts ordered UTC solar transitions across days, including events before their UTC date', () => {
		const observedAt = 1794414600000;
		const daily = {
			time: [1794355200, 1794441600, 1794528000],
			sunrise: [1794345162, 1794431622, 1794518082],
			sunset: [1794382647, 1794469001, 1794555357]
		};
		const solar = parseWeather({ current: { ...current, time: observedAt / 1000, is_day: 0 }, daily }, observedAt).solar;
		expect(solar).toEqual({
			observedAt, isDay: false,
			transitions: [
				{ at: 1794431622000, time: 'day' },
				{ at: 1794469001000, time: 'night' },
				{ at: 1794518082000, time: 'day' },
				{ at: 1794555357000, time: 'night' }
			],
			validUntil: 1794555357001
		});
	});
	it('keeps weather available when solar data is missing or malformed', () => {
		const start = Math.floor(now / 86400000) * 86400;
		const daily = { time: [start], sunrise: [null], sunset: [start + 18 * 3600] };
		for (const value of [{ current }, { current: { ...current, is_day: 1 }, daily }, { current: { ...current, is_day: 1 }, daily: { ...daily, sunrise: ['invalid'] } }]) {
			expect(parseWeather(value, now)).toMatchObject({ temperature: 20, solar: null });
		}
	});
});

describe('reverse location labels', () => {
	it('prefers a local place over a broader city and falls back for blank or invalid values', async () => {
		for (const [locality, city, expected] of [
			['Leesburg', 'Washington', 'Leesburg, Virginia'],
			['  ', 'Washington', 'Washington, Virginia'],
			[42, 'Washington', 'Washington, Virginia'],
			['Leesburg', '', 'Leesburg, Virginia'],
		] as const) {
			const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ locality, city, principalSubdivision: 'Virginia' })));
			await expect(reverseLocation(place, new AbortController().signal, fetcher)).resolves.toBe(expected);
		}
	});
});

describe('Open-Meteo browser provider', () => {
	it('labels explicit city choices and filters malformed and duplicate results', () => {
		const city = { id: 1, name: 'Paris', admin1: 'Île-de-France', country: 'France', latitude: 48.8566, longitude: 2.3522 };
		expect(parseCities({ results: [city, city, { ...city, id: 2, latitude: 200 }] })).toEqual([{ ...locationRecord('Paris, Île-de-France, France', 48.8566, 2.3522), id: 1 }]);
		expect(parseCities({})).toEqual([]);
	});
	it('uses only fixed provider origins, rounded coordinates, and no credentials', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ current })));
		await fetchWeather(place, new AbortController().signal, fetcher);
		const [url, options] = fetcher.mock.calls[0];
		expect(String(url)).toContain('https://api.open-meteo.com/v1/forecast?');
		expect(String(url)).toContain('latitude=37.23');
		expect((url as URL).searchParams.get('current')).toContain('is_day');
		expect((url as URL).searchParams.get('daily')).toBe('sunrise,sunset');
		expect((url as URL).searchParams.get('timeformat')).toBe('unixtime');
		expect((url as URL).searchParams.get('timezone')).toBe('UTC');
		expect(options).toMatchObject({ credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error' });
	});
	it('searches only when explicitly called and validates queries', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response('{}'));
		await expect(searchCities('x', new AbortController().signal, fetcher)).rejects.toThrow();
		expect(fetcher).not.toHaveBeenCalled();
		await expect(searchCities('Paris', new AbortController().signal, fetcher)).resolves.toEqual([]);
		expect(String(fetcher.mock.calls[0][0])).toContain('https://geocoding-api.open-meteo.com/v1/search?name=Paris');
	});
	it('reports provider and malformed response failures', async () => {
		await expect(fetchWeather(place, new AbortController().signal, vi.fn<typeof fetch>().mockResolvedValue(new Response('', { status: 503 })))).rejects.toThrow();
		await expect(fetchWeather(place, new AbortController().signal, vi.fn<typeof fetch>().mockResolvedValue(new Response('{}')))).rejects.toThrow();
	});
	it('aborts obsolete requests and bounds provider request time', async () => {
		vi.useFakeTimers();
		const fetcher = vi.fn<typeof fetch>().mockImplementation((_url, options) => new Promise((_resolve, reject) => {
			options?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')), { once: true });
		}));
		const controller = new AbortController();
		const pending = fetchWeather(place, controller.signal, fetcher);
		const rejected = expect(pending).rejects.toThrow('Aborted');
		controller.abort();
		await rejected;
		const timeout = fetchWeather(place, new AbortController().signal, fetcher);
		const timedOut = expect(timeout).rejects.toThrow('Aborted');
		await vi.advanceTimersByTimeAsync(REQUEST_TIMEOUT_MS);
		await timedOut;
		expect(vi.getTimerCount()).toBe(0);
	});
});

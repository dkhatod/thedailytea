import type { SolarState } from './solar';

export type WeatherTheme = 'neutral' | 'clear' | 'heat' | 'cloudy' | 'rain' | 'thunder' | 'snow' | 'blizzard' | 'fog' | 'wind';
export interface WeatherLocation { version: 1; label: string; latitude: number; longitude: number }
export interface City extends WeatherLocation { id: number }
/** Provider temperatures stay in Celsius; units are a display preference only. */
export interface Weather { temperature: number; condition: string; theme: WeatherTheme; observedAt: number; solar: SolarState | null }
export type TemperatureUnit = 'F' | 'C';
export function formatTemperature(celsius: number, unit: TemperatureUnit = 'F'): string {
	const temperature = Math.round(unit === 'F' ? celsius * 9 / 5 + 32 : celsius);
	return `${Object.is(temperature, -0) ? 0 : temperature}°${unit}`;
}
export const MAX_AGE_MS = 90 * 60 * 1000;
export const FUTURE_TOLERANCE_MS = 5 * 60 * 1000;
export function isFresh(observedAt: number, now = Date.now()): boolean {
	return Number.isFinite(observedAt) && now - observedAt <= MAX_AGE_MS && observedAt - now <= FUTURE_TOLERANCE_MS;
}
export function coordinatesValid(latitude: unknown, longitude: unknown): boolean {
	return typeof latitude === 'number' && Number.isFinite(latitude) && Math.abs(latitude) <= 90 && typeof longitude === 'number' && Number.isFinite(longitude) && Math.abs(longitude) <= 180;
}
export function locationRecord(label: string, latitude: number, longitude: number): WeatherLocation {
	if (!coordinatesValid(latitude, longitude) || !label.trim() || label.length > 200) throw new Error('Invalid location');
	return { version: 1, label: label.trim(), latitude: Math.round(latitude * 100) / 100, longitude: Math.round(longitude * 100) / 100 };
}
const conditions: Record<number, string> = {
	0: 'Clear sky', 1: 'Mainly clear', 2: 'Partly cloudy', 3: 'Overcast', 45: 'Fog', 48: 'Depositing rime fog',
	51: 'Light drizzle', 53: 'Drizzle', 55: 'Dense drizzle', 56: 'Freezing drizzle', 57: 'Dense freezing drizzle',
	61: 'Light rain', 63: 'Rain', 65: 'Heavy rain', 66: 'Freezing rain', 67: 'Heavy freezing rain',
	71: 'Light snow', 73: 'Snow', 75: 'Heavy snow', 77: 'Snow grains', 80: 'Light rain showers', 81: 'Rain showers', 82: 'Violent rain showers',
	85: 'Light snow showers', 86: 'Heavy snow showers', 95: 'Thunderstorm', 96: 'Thunderstorm with hail', 99: 'Thunderstorm with heavy hail'
};
export function weatherTheme(code: number, temperature = 0, wind = 0): WeatherTheme {
	if (!(code in conditions)) return 'neutral';
	if ([95, 96, 99].includes(code)) return 'thunder';
	if ([71, 73, 75, 77, 85, 86].includes(code)) return wind >= 50 ? 'blizzard' : 'snow';
	if ([45, 48].includes(code)) return 'fog';
	if (code >= 51) return 'rain';
	if (wind >= 40) return 'wind';
	if (temperature >= 32) return 'heat';
	return code <= 1 ? 'clear' : 'cloudy';
}

/** Parse UTC daily events without letting unavailable solar data invalidate weather. */
function parseSolar(value: unknown, isDay: unknown, observedAt: number): SolarState | null {
	if (isDay !== 0 && isDay !== 1) return null;
	const daily = (value as { daily?: { time?: unknown; sunrise?: unknown; sunset?: unknown } } | null)?.daily;
	if (!Array.isArray(daily?.time) || !Array.isArray(daily.sunrise) || !Array.isArray(daily.sunset) ||
		daily.time.length === 0 || daily.time.length !== daily.sunrise.length || daily.time.length !== daily.sunset.length) return null;
	const day = 86400000;
	const transitions: SolarState['transitions'] = [];
	let previousDay = 0;
	for (let i = 0; i < daily.time.length; i++) {
		const start = daily.time[i] * 1000;
		const sunrise = daily.sunrise[i] * 1000;
		const sunset = daily.sunset[i] * 1000;
		if (!Number.isSafeInteger(daily.time[i]) || start % day !== 0 || (i > 0 && start !== previousDay + day) ||
			!Number.isSafeInteger(daily.sunrise[i]) || !Number.isSafeInteger(daily.sunset[i]) ||
			sunrise < start - day || sunrise >= start + day * 2 || sunset < start - day || sunset >= start + day * 2 || sunrise === sunset) break;
		previousDay = start;
		transitions.push({ at: sunrise, time: 'day' }, { at: sunset, time: 'night' });
	}
	transitions.sort((a, b) => a.at - b.at);
	if (transitions.length === 0 || observedAt < transitions[0].at || observedAt >= transitions[transitions.length - 1].at) return null;
	const upcoming = transitions.filter((transition) => transition.at > observedAt);
	let time = isDay === 1 ? 'day' : 'night';
	for (const transition of upcoming) {
		if (transition.time === time) return null;
		time = transition.time;
	}
	return { observedAt, isDay: isDay === 1, transitions: upcoming, validUntil: transitions[transitions.length - 1].at + 1 };
}
export function parseWeather(value: unknown, now = Date.now()): Weather {
	const current = (value as { current?: Record<string, unknown> } | null)?.current;
	if (!current) throw new Error('Invalid weather response');
	const { temperature_2m: temperature, weather_code: code, wind_speed_10m: wind, time } = current;
	if (typeof temperature !== 'number' || !Number.isFinite(temperature) || temperature < -100 || temperature > 70 || typeof code !== 'number' || !Number.isInteger(code) || typeof wind !== 'number' || !Number.isFinite(wind) || wind < 0 || wind > 500 || typeof time !== 'number') throw new Error('Invalid weather response');
	const observedAt = time * 1000;
	if (!isFresh(observedAt, now)) throw new Error('Weather observation is stale');
	return { temperature, condition: conditions[code] ?? 'Unknown conditions', theme: weatherTheme(code, temperature, wind), observedAt, solar: parseSolar(value, current.is_day, observedAt) };
}

import { fetchWeather } from './provider';
import { createPreferenceOwner, type WeatherPreferenceOwner } from './preferences';
import { isFresh, type Weather, type WeatherLocation } from './weather';
import type { SolarState } from './solar';

const KEY = 'dailytea.weather.session.v1';
const themes = new Set(['neutral', 'clear', 'heat', 'cloudy', 'rain', 'thunder', 'snow', 'blizzard', 'fog', 'wind']);

/** Layout-scoped coordinator; storage is tab-local and never used during SSR. */
export function createWeatherSession(
	storage: Storage | null,
	onSolar: (solar: SolarState | null) => void,
	preferences: WeatherPreferenceOwner = createPreferenceOwner()
) {
	let generation = 0;
	let current: string | null = null;
	let pending: { key: string; promise: Promise<Weather> } | null = null;
	let cached: { key: string; weather: Weather } | null = null;
	try {
		const value = JSON.parse(storage?.getItem(KEY) ?? 'null');
		const w = value?.weather;
		const s = w?.solar;
		const validSolar = s && typeof s.isDay === 'boolean' && Number.isFinite(s.observedAt) && Number.isFinite(s.validUntil) && s.validUntil > s.observedAt && Array.isArray(s.transitions) && s.transitions.every((t: { at: unknown; time: unknown }, i: number) => t && typeof t.at === 'number' && Number.isFinite(t.at) && t.at > s.observedAt && t.at < s.validUntil && (i === 0 || t.at > s.transitions[i - 1].at) && (t.time === 'day' || t.time === 'night'));
		if (typeof value?.key === 'string' && typeof w?.temperature === 'number' && Number.isFinite(w.temperature) && typeof w.condition === 'string' && themes.has(w.theme) && typeof w.observedAt === 'number' && Number.isFinite(w.observedAt)) cached = { key: value.key, weather: { ...w, solar: validSolar ? s : null } };
	} catch { /* Storage is optional. */ }
	function key(place: WeatherLocation) { return `${place.latitude},${place.longitude}`; }
	function setLocation(place: WeatherLocation | null) {
		const next = place ? key(place) : null;
		if (next === current && next !== null) return;
		current = next;
		generation++;
		if (next === null) {
			cached = null;
			try { storage?.removeItem(KEY); } catch { /* Storage is optional. */ }
		}
		onSolar(next && cached?.key === next && cached.weather.solar && cached.weather.solar.validUntil > Date.now() ? cached.weather.solar : null);
	}
	async function get(place: WeatherLocation, signal: AbortSignal): Promise<Weather> {
		const k = key(place);
		if (signal.aborted) throw new DOMException('Aborted', 'AbortError');
		if (cached?.key === k && isFresh(cached.weather.observedAt) && (!cached.weather.solar || cached.weather.solar.validUntil > Date.now())) return cached.weather;
		if (!pending || pending.key !== k) {
			const promise = fetchWeather(place, new AbortController().signal);
			pending = { key: k, promise };
			void promise.finally(() => { if (pending?.promise === promise) pending = null; }).catch(() => {});
		}
		const ticket = generation;
		const result = await pending.promise;
		if (signal.aborted) throw new DOMException('Aborted', 'AbortError');
		if (current === k && generation === ticket) {
			cached = { key: k, weather: result };
			onSolar(result.solar && result.solar.validUntil > Date.now() ? result.solar : null);
			try { storage?.setItem(KEY, JSON.stringify(cached)); } catch { /* Storage is optional. */ }
		}
		return result;
	}
	async function restore() {
		const ticket = generation;
		try {

			const prefs = await preferences.load();
			if (ticket !== generation) return;
			setLocation(prefs.location);
			if (prefs.location && !(cached?.key === key(prefs.location) && cached.weather.solar && cached.weather.solar.validUntil > Date.now())) await get(prefs.location, new AbortController().signal);
		} catch { /* Solar falls back to local time when preferences or weather fail. */ }
	}
	return { setLocation, get, restore };
}

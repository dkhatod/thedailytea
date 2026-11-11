import { fetchWeather } from './provider';
import { loadPreferences } from './preferences';
import { isFresh, type Weather, type WeatherLocation } from './weather';
import type { SolarState } from './solar';

const KEY = 'dailytea.weather.session.v1';
const themes = new Set(['neutral', 'clear', 'heat', 'cloudy', 'rain', 'thunder', 'snow', 'blizzard', 'fog', 'wind']);
type SessionWeather = Weather & { solar?: SolarState | null };

/** Layout-scoped coordinator; storage is tab-local and never used during SSR. */
export function createWeatherSession(storage: Storage | null, onSolar: (solar: SolarState | null) => void) {
	let generation = 0;
	let current: string | null = null;
	let pending: { key: string; promise: Promise<SessionWeather> } | null = null;
	let cached: { key: string; weather: SessionWeather } | null = null;
	try {
		const value = JSON.parse(storage?.getItem(KEY) ?? 'null');
		const w = value?.weather;
		const s = w?.solar;
		if (typeof value?.key === 'string' && typeof w?.temperature === 'number' && Number.isFinite(w.temperature) && typeof w.condition === 'string' && themes.has(w.theme) && typeof w.observedAt === 'number' && Number.isFinite(w.observedAt) && s && typeof s.isDay === 'boolean' && Number.isFinite(s.observedAt) && Number.isFinite(s.validUntil) && Array.isArray(s.transitions) && s.transitions.every((t: { at: unknown; time: unknown }) => t && typeof t.at === 'number' && Number.isFinite(t.at) && (t.time === 'day' || t.time === 'night'))) cached = value;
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
	async function get(place: WeatherLocation, signal: AbortSignal): Promise<SessionWeather> {
		const k = key(place);
		if (cached?.key === k && isFresh(cached.weather.observedAt)) return cached.weather;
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
			onSolar(result.solar ?? null);
			try { storage?.setItem(KEY, JSON.stringify(cached)); } catch { /* Storage is optional. */ }
		}
		return result;
	}
	async function restore() {
		const ticket = generation;
		try {

			const prefs = await loadPreferences();
			if (ticket !== generation) return;
			setLocation(prefs.location);
			if (prefs.location && !(cached?.key === key(prefs.location) && cached.weather.solar && cached.weather.solar.validUntil > Date.now())) await get(prefs.location, new AbortController().signal);
		} catch { /* Solar falls back to local time when preferences or weather fail. */ }
	}
	return { setLocation, get, restore };
}

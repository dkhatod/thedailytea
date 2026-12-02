export interface SolarState {
	observedAt: number;
	isDay: boolean;
	transitions: { at: number; time: TimeOfDay }[];
	validUntil: number;
}

/** Preference owner may set this independently of the weather-condition theme. */
export type TimePreference = 'auto' | 'day' | 'night';
export type TimeOfDay = 'day' | 'night';

/** Return the effective time and the next instant at which it needs recomputing. */
export function resolveTime(preference: TimePreference, solar: SolarState | null, now = Date.now()): { time: TimeOfDay; next: number | null } {
	if (preference !== 'auto') return { time: preference, next: null };
	if (solar && now >= solar.observedAt && now < solar.validUntil) {
		let time: TimeOfDay = solar.isDay ? 'day' : 'night';
		let next = solar.validUntil;
		for (const transition of solar.transitions) {
			if (transition.at > now) { next = Math.min(next, transition.at); break; }
			time = transition.time;
		}
		return { time, next };
	}
	const date = new Date(now);
	const hour = date.getHours();
	const time = hour >= 6 && hour < 18 ? 'day' : 'night';
	const next = new Date(now);
	if (hour >= 18) next.setDate(next.getDate() + 1);
	next.setHours(hour >= 6 && hour < 18 ? 18 : 6, 0, 0, 0);
	return { time, next: next.getTime() };
}

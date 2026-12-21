import type { EditionSummary } from '../../lib/paper/types';

export function greeting(hour: number): string {
	if (hour >= 5 && hour < 12) return 'Good morning';
	if (hour >= 12 && hour < 17) return 'Good afternoon';
	if (hour >= 17 && hour < 22) return 'Good evening';
	return 'Good night';
}

const HISTORY_WINDOW_MS = 48 * 60 * 60 * 1000;

export function needsOlderEditions(editions: EditionSummary[], now: Date): boolean {
	if (editions.length === 0) return true;
	const cutoff = now.getTime() - HISTORY_WINDOW_MS;
	return editions.some((edition) => {
		if (!edition || typeof edition.composed_at !== 'string') return true;
		const at = Date.parse(edition.composed_at);
		return !Number.isFinite(at) || at >= cutoff;
	});
}

/** Calendar dates, rather than 24-hour durations, also handle daylight-saving days. */
export function todayCounts(editions: EditionSummary[] | null, now: Date, timeZone: string) {
	if (editions === null) return null;
	const day = new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' });
	const today = day.format(now);
	let fresh = 0;
	let quiet = 0;
	for (const edition of editions) {
		if (!edition || typeof edition.composed_at !== 'string' || !Number.isFinite(Date.parse(edition.composed_at))) return null;
		if (day.format(new Date(edition.composed_at)) !== today) continue;
		const count = edition.item_count;
		if (count === undefined || !Number.isSafeInteger(count) || count < 0) return null;
		if (count === 0) quiet++;
		else fresh++;
	}
	return { fresh, quiet };
}

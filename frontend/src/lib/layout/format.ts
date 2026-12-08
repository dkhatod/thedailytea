/**
 * Date, time and link formatting for the edition page.
 *
 * The locale is pinned so the server-rendered HTML is identical on every host,
 * and every time is shown in the owner's timezone, not the server's.
 */
const LOCALE = 'en-US';

/** `2026-10-12` becomes "Monday, October 12, 2026". */
export function formatLongDate(localDate: string): string {
	// No date is not a date: a stated date the caller does not have must not print `Invalid Date`
	// or 1970 (2026-11-11 review, `docs/studies/image-and-masthead-evidence.md` §4).
	if (!localDate) return '';
	return new Intl.DateTimeFormat(LOCALE, {
		weekday: 'long',
		year: 'numeric',
		month: 'long',
		day: 'numeric',
		timeZone: 'UTC'
	}).format(new Date(`${localDate}T00:00:00Z`));
}

/** `2026-10-11` becomes "Sunday, Oct 11". */
export function formatShortDate(localDate: string): string {
	if (!localDate) return '';
	return new Intl.DateTimeFormat(LOCALE, {
		weekday: 'long',
		month: 'short',
		day: 'numeric',
		timeZone: 'UTC'
	}).format(new Date(`${localDate}T00:00:00Z`));
}

/** "6:02 AM" in the given timezone. */
export function formatClock(iso: string, timeZone: string): string {
	return new Intl.DateTimeFormat(LOCALE, {
		hour: 'numeric',
		minute: '2-digit',
		timeZone
	}).format(new Date(iso));
}

function localDay(iso: string, timeZone: string): string {
	// `en-CA` yields YYYY-MM-DD.
	return new Intl.DateTimeFormat('en-CA', { timeZone }).format(new Date(iso));
}

/**
 * Items from the edition's own day show a time ("5:40 AM"); older ones show
 * the date ("Oct 11"), because a bare clock time would be ambiguous.
 */
export function formatItemWhen(
	iso: string | null,
	timeZone: string,
	editionLocalDate: string
): string | null {
	if (!iso) return null;
	if (localDay(iso, timeZone) === editionLocalDate) return formatClock(iso, timeZone);
	return new Intl.DateTimeFormat(LOCALE, {
		month: 'short',
		day: 'numeric',
		timeZone
	}).format(new Date(iso));
}

/** Only http(s) links become anchors; anything else is rendered as plain text. */
export function safeHref(url: string | null): string | null {
	if (!url) return null;
	try {
		const parsed = new URL(url);
		return parsed.protocol === 'http:' || parsed.protocol === 'https:' ? parsed.href : null;
	} catch {
		return null;
	}
}

/** `2026-10-12` becomes "Monday". */
export function formatWeekday(localDate: string): string {
	if (!localDate) return '';
	return new Intl.DateTimeFormat(LOCALE, { weekday: 'long', timeZone: 'UTC' }).format(
		new Date(`${localDate}T00:00:00Z`)
	);
}

/** "Sunday, 6:00 AM" for a past moment, in the owner's timezone. */
export function formatWeekdayClock(iso: string, timeZone: string): string {
	const day = new Intl.DateTimeFormat(LOCALE, { weekday: 'long', timeZone }).format(
		new Date(iso)
	);
	return `${day}, ${formatClock(iso, timeZone)}`;
}

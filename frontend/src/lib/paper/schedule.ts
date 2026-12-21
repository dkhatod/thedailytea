/**
 * A paper's schedule: weekdays plus one local time, in the owner's timezone
 * (docs/composition-engine.md §7). The API computes the next compose time; this
 * module only formats it and reads the settings form.
 */
import type { components } from '../api/generated/client';

export type PaperSchedule = components['schemas']['ScheduleOut'];

/** ISO weekdays, Monday=1, in week order. */
export const WEEKDAYS = [
	{ iso: 1, short: 'Mon', long: 'Monday' },
	{ iso: 2, short: 'Tue', long: 'Tuesday' },
	{ iso: 3, short: 'Wed', long: 'Wednesday' },
	{ iso: 4, short: 'Thu', long: 'Thursday' },
	{ iso: 5, short: 'Fri', long: 'Friday' },
	{ iso: 6, short: 'Sat', long: 'Saturday' },
	{ iso: 7, short: 'Sun', long: 'Sunday' }
] as const;

const LOCALE = 'en-US';
const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;

/** "Tuesday, October 13 at 7:00 AM", in the paper's timezone. */
export function formatNextEdition(iso: string, timeZone: string): string {
	const at = new Date(iso);
	const day = new Intl.DateTimeFormat(LOCALE, {
		weekday: 'long',
		month: 'long',
		day: 'numeric',
		timeZone
	}).format(at);
	const clock = new Intl.DateTimeFormat(LOCALE, {
		hour: 'numeric',
		minute: '2-digit',
		timeZone
	}).format(at);
	return `${day} at ${clock}`;
}

/** "Weekdays", "Weekends", "Every day", or "Mon, Wed, Fri". */
export function summarizeDays(days: readonly number[]): string {
	const set = new Set(days);
	const has = (...isos: number[]) => isos.every((d) => set.has(d)) && set.size === isos.length;
	if (has(1, 2, 3, 4, 5, 6, 7)) return 'Every day';
	if (has(1, 2, 3, 4, 5)) return 'Weekdays';
	if (has(6, 7)) return 'Weekends';
	return WEEKDAYS.filter((d) => set.has(d.iso))
		.map((d) => d.short)
		.join(', ');
}

export type ScheduleForm =
	{ ok: true; days: number[]; time: string } | { ok: false; message: string };

/** The settings form: `day` checkboxes (ISO weekdays) and a `time` input. */
export function parseScheduleForm(form: FormData): ScheduleForm {
	const days = [
		...new Set(
			form
				.getAll('day')
				.map((v) => Number(v))
				.filter((d) => Number.isInteger(d) && d >= 1 && d <= 7)
		)
	].sort((a, b) => a - b);
	const time = String(form.get('time') ?? '');
	if (days.length === 0) return { ok: false, message: 'Pick at least one day.' };
	if (!TIME_RE.test(time)) return { ok: false, message: 'Pick a time.' };
	return { ok: true, days, time };
}

import { describe, expect, it } from 'vitest';
import { formatNextEdition, parseScheduleForm, summarizeDays } from './schedule';

function form(entries: [string, string][]): FormData {
	const data = new FormData();
	for (const [k, v] of entries) data.append(k, v);
	return data;
}

describe('formatNextEdition', () => {
	it('shows the slot in the paper timezone, not the server one', () => {
		// 11:00 UTC on Tuesday is 07:00 in New York (EDT).
		expect(formatNextEdition('2026-10-13T11:00:00Z', 'America/New_York')).toBe(
			'Tuesday, October 13 at 7:00 AM'
		);
		expect(formatNextEdition('2026-10-13T11:00:00Z', 'Asia/Tokyo')).toBe(
			'Tuesday, October 13 at 8:00 PM'
		);
	});

	it('shows the instant a DST gap moved the slot to', () => {
		// 02:30 did not exist on 2026-03-08 in New York; the slot is 03:00 EDT.
		expect(formatNextEdition('2026-03-08T07:00:00Z', 'America/New_York')).toBe(
			'Sunday, March 8 at 3:00 AM'
		);
	});
});

describe('summarizeDays', () => {
	it('names the common sets', () => {
		expect(summarizeDays([1, 2, 3, 4, 5])).toBe('Weekdays');
		expect(summarizeDays([6, 7])).toBe('Weekends');
		expect(summarizeDays([1, 2, 3, 4, 5, 6, 7])).toBe('Every day');
	});

	it('lists any other set in week order', () => {
		expect(summarizeDays([5, 1, 3])).toBe('Mon, Wed, Fri');
	});
});

describe('parseScheduleForm', () => {
	it('reads checked days and the time', () => {
		expect(
			parseScheduleForm(
				form([
					['day', '5'],
					['day', '1'],
					['time', '07:30']
				])
			)
		).toEqual({ ok: true, days: [1, 5], time: '07:30' });
	});

	it('needs at least one day', () => {
		expect(parseScheduleForm(form([['time', '07:30']]))).toEqual({
			ok: false,
			message: 'Pick at least one day.'
		});
	});

	it('needs a 24-hour HH:MM time', () => {
		for (const time of ['', '7:30', '24:00', '07:60', 'soon']) {
			expect(
				parseScheduleForm(
					form([
						['day', '1'],
						['time', time]
					])
				)
			).toEqual({
				ok: false,
				message: 'Pick a time.'
			});
		}
	});

	it('drops values that are not ISO weekdays', () => {
		expect(
			parseScheduleForm(
				form([
					['day', '0'],
					['day', '8'],
					['day', 'x'],
					['day', '2'],
					['time', '06:00']
				])
			)
		).toEqual({ ok: true, days: [2], time: '06:00' });
	});
});

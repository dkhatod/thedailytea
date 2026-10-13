import { describe, expect, it } from 'vitest';
import {
	domainOf,
	formatClock,
	formatItemWhen,
	formatLongDate,
	formatShortDate,
	safeHref
} from './format';

describe('dates', () => {
	it('formats the long and short date without shifting the day', () => {
		expect(formatLongDate('2026-10-12')).toBe('Monday, October 12, 2026');
		expect(formatShortDate('2026-10-11')).toBe('Sunday, Oct 11');
	});
});

describe('times in the owner timezone', () => {
	it('shows the clock in the given zone, not UTC', () => {
		expect(formatClock('2026-10-12T10:02:00Z', 'America/New_York')).toBe('6:02 AM');
		expect(formatClock('2026-10-12T10:02:00Z', 'Asia/Tokyo')).toBe('7:02 PM');
	});

	it('shows a time for the edition day and a date for other days', () => {
		const tz = 'America/New_York';
		expect(formatItemWhen('2026-10-12T09:40:00Z', tz, '2026-10-12')).toBe('5:40 AM');
		expect(formatItemWhen('2026-10-11T23:42:00Z', tz, '2026-10-12')).toBe('Oct 11');
		expect(formatItemWhen(null, tz, '2026-10-12')).toBeNull();
	});

	it('uses the local day, so late evening UTC can be the previous day locally', () => {
		// 01:30Z on Oct 12 is 9:30 PM on Oct 11 in New York.
		expect(formatItemWhen('2026-10-12T01:30:00Z', 'America/New_York', '2026-10-12')).toBe(
			'Oct 11'
		);
	});
});

describe('links', () => {
	it('extracts a domain without www', () => {
		expect(domainOf('https://www.example.com/a/b')).toBe('example.com');
		expect(domainOf('not a url')).toBeNull();
		expect(domainOf(null)).toBeNull();
	});

	it('only allows http and https hrefs', () => {
		expect(safeHref('https://example.com/x')).toBe('https://example.com/x');
		expect(safeHref('http://example.com')).toBe('http://example.com/');
		expect(safeHref('javascript:alert(1)')).toBeNull();
		expect(safeHref('data:text/html,hi')).toBeNull();
		expect(safeHref('/relative')).toBeNull();
		expect(safeHref(null)).toBeNull();
	});
});

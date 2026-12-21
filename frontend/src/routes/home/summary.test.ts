import { describe, expect, it } from 'vitest';
import { greeting, needsOlderEditions, todayCounts } from './summary';

const edition = (composed_at: string, item_count?: number) => ({ id: composed_at, number: 1, composed_at, item_count });
describe('homepage greeting', () => {
	it.each([[0, 'night'], [4, 'night'], [5, 'morning'], [11, 'morning'], [12, 'afternoon'], [16, 'afternoon'], [17, 'evening'], [21, 'evening'], [22, 'night'], [23, 'night']])('hour %s', (hour, period) => {
		expect(greeting(Number(hour))).toBe(`Good ${period}`);
	});
});
describe('today’s composed editions', () => {
	const now = new Date('2026-10-27T12:00:00Z');
	it('counts editions, not items, and excludes other local dates', () => {
		expect(todayCounts([
			edition('2026-10-27T03:59:59Z', 8),
			edition('2026-10-27T04:00:00Z', 8),
			edition('2026-10-28T03:59:59Z', 0),
			edition('2026-10-28T04:00:00Z', 9)
		], now, 'America/New_York')).toEqual({ fresh: 1, quiet: 1 });
	});
	it('handles a 25-hour daylight-saving day', () => {
		expect(todayCounts([edition('2026-11-01T04:00:00Z', 2), edition('2026-11-02T04:59:59Z', 0)], new Date('2026-11-01T12:00:00Z'), 'America/New_York')).toEqual({ fresh: 1, quiet: 1 });
	});
	it('distinguishes empty from unavailable', () => {
		expect(todayCounts([], now, 'UTC')).toEqual({ fresh: 0, quiet: 0 });
		expect(todayCounts(null, now, 'UTC')).toBeNull();
	});
	it.each([undefined, -1, 1.5, NaN])('does not guess unknown item counts: %s', (count) => {
		expect(todayCounts([edition(now.toISOString(), count)], now, 'UTC')).toBeNull();
	});
	it('does not guess unknown composition dates', () => {
		expect(todayCounts([edition('invalid', 0)], now, 'UTC')).toBeNull();
	});
});
describe('edition history window', () => {
	const late = new Date('2026-11-02T04:59:59Z');
	it('keeps paging while a reader-local today may still be older', () => {
		expect(needsOlderEditions([edition('2026-11-01T04:30:00Z', 0)], late)).toBe(true);
	});
	it('keeps the clock-skew margin at the window edge', () => {
		const noon = new Date('2026-12-21T12:00:00Z');
		expect(needsOlderEditions([edition('2026-12-19T12:00:00Z', 1)], noon)).toBe(true);
	});
	it('stops once every edition is older than any reader-local today', () => {
		expect(needsOlderEditions([edition('2026-10-29T04:00:00Z', 1), edition('2026-10-30T04:00:00Z', 0)], late)).toBe(false);
	});
	it('keeps paging when a page is empty or a date is unknown', () => {
		expect(needsOlderEditions([], late)).toBe(true);
		expect(needsOlderEditions([{ id: 'x', number: 1 }], late)).toBe(true);
		expect(needsOlderEditions([edition('invalid', 1)], late)).toBe(true);
	});
});

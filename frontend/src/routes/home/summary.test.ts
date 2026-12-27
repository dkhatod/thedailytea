import { describe, expect, it } from 'vitest';
import { greeting, todayCounts } from './summary';

const edition = (composed_at: string, item_count?: number) => ({
	id: composed_at,
	number: 1,
	local_date: composed_at.slice(0, 10),
	composed_at,
	status: 'ready',
	// why: the defensive parser tests feed missing/non-integer counts through a typed fixture · summary.ts
	item_count: item_count as number,
	cut_window_count: 0,
	cut_seen_count: 0,
	cut_count: 0
});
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

import { describe, expect, it } from 'vitest';
import { resolveTime, type SolarState } from './solar';

const hour = 60 * 60 * 1000;
const solar: SolarState = { observedAt: 100 * hour, isDay: false, transitions: [{ at: 101 * hour, time: 'day' }, { at: 113 * hour, time: 'night' }], validUntil: 124 * hour };

describe('solar time', () => {
	it('uses exact solar transitions and bounds their validity', () => {
		expect(resolveTime('auto', solar, 100 * hour)).toEqual({ time: 'night', next: 101 * hour });
		expect(resolveTime('auto', solar, 101 * hour)).toEqual({ time: 'day', next: 113 * hour });
		expect(resolveTime('auto', solar, 113 * hour)).toEqual({ time: 'night', next: 124 * hour });
		const expired = resolveTime('auto', solar, 124 * hour);
		expect(expired).toEqual(resolveTime('auto', null, 124 * hour));
	});
	it('lets explicit preferences override solar and fallback without timers', () => {
		expect(resolveTime('day', solar, 100 * hour)).toEqual({ time: 'day', next: null });
		expect(resolveTime('night', null)).toEqual({ time: 'night', next: null });
	});
	it('falls back to local 6am to 6pm and schedules the next boundary', () => {
		for (const [hourOfDay, expected, nextHour] of [[5, 'night', 6], [6, 'day', 18], [18, 'night', 6]] as const) {
			const now = new Date(2026, 5, 1, hourOfDay).getTime();
			const next = new Date(2026, 5, hourOfDay === 18 ? 2 : 1, nextHour).getTime();
			expect(resolveTime('auto', null, now)).toEqual({ time: expected, next });
		}
	});
});

import { describe, expect, it } from 'vitest';
import { greeting } from './summary';

describe('homepage greeting', () => {
	it.each([[0, 'night'], [4, 'night'], [5, 'morning'], [11, 'morning'], [12, 'afternoon'], [16, 'afternoon'], [17, 'evening'], [21, 'evening'], [22, 'night'], [23, 'night']])('hour %s', (hour, period) => {
		expect(greeting(Number(hour))).toBe(`Good ${period}`);
	});
});

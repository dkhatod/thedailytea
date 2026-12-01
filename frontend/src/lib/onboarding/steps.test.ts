import { describe, expect, it } from 'vitest';
import { stepFrom, stepPath, stepPlace } from './steps';

describe('setup steps', () => {
	it('reads the step from the address, and starts at sources otherwise', () => {
		expect(stepFrom('delivery')).toBe('delivery');
		expect(stepFrom('review')).toBe('review');
		for (const other of [null, undefined, '', 'nope', 'SOURCES']) {
			expect(stepFrom(other)).toBe('sources');
		}
	});

	it('knows where each step sits, honestly numbered', () => {
		expect(stepPlace('sources')).toMatchObject({ number: 1, total: 3, back: null, next: 'delivery' });
		expect(stepPlace('delivery')).toMatchObject({ number: 2, back: 'sources', next: 'review' });
		expect(stepPlace('review')).toMatchObject({ number: 3, back: 'delivery', next: null });
	});

	it('addresses each step on the setup page', () => {
		expect(stepPath('delivery')).toBe('/onboarding?step=delivery');
	});
});

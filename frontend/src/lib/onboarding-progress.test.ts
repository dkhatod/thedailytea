import { describe, expect, it } from 'vitest';
import { onboardingProgress } from './onboarding-progress';

describe('onboardingProgress', () => {
	it('shows queued work as not yet started', () => {
		expect(onboardingProgress('pending')).toEqual({
			percent: 0,
			label: 'Queued',
			detail: 'Waiting for the background worker to start.'
		});
	});

	it('shows running work as underway without claiming an ETA', () => {
		expect(onboardingProgress('running')).toEqual({
			percent: 50,
			label: 'In progress',
			detail: 'The worker is checking sources and composing your edition.'
		});
	});
});

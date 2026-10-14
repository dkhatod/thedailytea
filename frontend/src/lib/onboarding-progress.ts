export interface OnboardingProgress {
	percent: number;
	label: string;
	detail: string;
}

export function onboardingProgress(status: string): OnboardingProgress {
	if (status === 'pending') {
		return {
			percent: 0,
			label: 'Queued',
			detail: 'Waiting for the background worker to start.'
		};
	}

	return {
		percent: 50,
		label: 'In progress',
		detail: 'The worker is checking sources and composing your edition.'
	};
}

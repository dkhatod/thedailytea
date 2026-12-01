/**
 * The setup steps (issue 109): sources, delivery, review, then the existing
 * build. Each step is its own server-rendered page, `/onboarding?step=<key>`,
 * so Back and Continue are plain links and forms and the browser's own back
 * button works.
 */

export const STEPS = [
	{ key: 'sources', label: 'Sources' },
	{ key: 'delivery', label: 'Delivery' },
	{ key: 'review', label: 'Review' }
] as const;

export type StepKey = (typeof STEPS)[number]['key'];

/** The step named in the address, or the first one for anything else. */
export function stepFrom(raw: string | null | undefined): StepKey {
	return STEPS.find((step) => step.key === raw)?.key ?? 'sources';
}

export function stepPath(key: StepKey): string {
	return `/onboarding?step=${key}`;
}

export interface StepPlace {
	key: StepKey;
	label: string;
	/** 1-based, for "Step 2 of 3". */
	number: number;
	total: number;
	back: StepKey | null;
	next: StepKey | null;
}

export function stepPlace(key: StepKey): StepPlace {
	const index = STEPS.findIndex((step) => step.key === key);
	return {
		key,
		label: STEPS[index].label,
		number: index + 1,
		total: STEPS.length,
		back: index > 0 ? STEPS[index - 1].key : null,
		next: index < STEPS.length - 1 ? STEPS[index + 1].key : null
	};
}

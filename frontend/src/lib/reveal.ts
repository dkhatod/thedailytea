export type RevealPhase = 'idle' | 'steeping' | 'ready' | 'lifting';

/**
 * The reveal: the preparing scene that bridges "your first edition is being
 * composed" and "opening your paper".
 *
 * The scene lives in the root layout (it has to survive the navigation it
 * ends with). The layout owns the state as its own `$state` and re-renders
 * from it; the onboarding page talks to it with a synchronous window event —
 * not a store, not a shared reactive object. In Svelte 5.57 both of those
 * crossed component boundaries non-deterministically under full-suite load
 * (the layout missed the update and the pour never left), while a page's own
 * effect and the layout's own local state stayed reliable.
 *
 * `departing` is the race guard: the navigation's `afterNavigate` fires
 * around the same time the reveal starts lifting. The guard makes the
 * layout's cancel rule ignore its own navigation.
 */
export interface Reveal {
	phase: RevealPhase;
	target: string | null;
	status: string;
	departing: boolean;
}

export function initialReveal(): Reveal {
	return { phase: 'idle', target: null, status: '', departing: false };
}

export type RevealEvent =
	| { type: 'steep'; status: string }
	| { type: 'ready'; target: string }
	| { type: 'cancel' };

/** The onboarding page calls this; the root layout listens. */
export function sendRevealEvent(event: RevealEvent) {
	if (typeof window === 'undefined') return;
	window.dispatchEvent(new CustomEvent('tdt:reveal', { detail: event }));
}

export function reducedMotion(): boolean {
	return typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** How long the ready line holds before the navigation starts. */
export const HOLD_MS = 1600;
/** The scene's lift, matching `.preparing-scene.lifting`. */
export const LIFT_MS = 1150;

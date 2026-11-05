/**
 * The reveal: the preparing scene that bridges "your first edition is being
 * composed" and "opening your paper".
 *
 * The scene lives in the root layout (it has to survive the navigation it ends
 * with) and renders from the onboarding route's own data, so it is in the server
 * HTML — the first paint after the build is the pour, with no progress card in
 * front of it. Only the timings are left here.
 */

export type RevealPhase = 'idle' | 'steeping' | 'ready' | 'lifting';

export function reducedMotion(): boolean {
	return typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** How long the ready sheet holds before the navigation starts. */
export const HOLD_MS = 1600;
/** The scene's lift, matching `.preparing-scene.lifting`. */
export const LIFT_MS = 1150;

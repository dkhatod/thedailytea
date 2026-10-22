/**
 * The reader's motion contract (docs/reader-rebuild-design.md (Camera and movement)).
 *
 * One curve, one family of beats. The camera and the desk reflow *must* ride the
 * same beat: when the sheets glide on a different duration than the zoom, the
 * page under the pointer slides against the camera. Both sides read the numbers
 * from here — the CSS through the custom properties `motionCss()` emits, the
 * timers through the constants below — so an edit cannot break that pairing
 * silently the way two hardcoded `420ms` values could.
 *
 * The curve is the system sheet ease: quick to leave, slow to settle. A steeper
 * ease-out finishes most of the travel in the first third, which reads as a
 * snap followed by a wait rather than one continuous move.
 */
export const MOVE_EASE = 'cubic-bezier(0.32, 0.72, 0, 1)';

/**
 * The zoom's own ease. Softer at the start than the turn ease: a turn is a
 * discrete page swap that should feel decisive, while a zoom is the camera
 * travelling, and front-loading it makes a long throw read as a jolt.
 */
export const ZOOM_EASE = 'cubic-bezier(0.22, 0.61, 0.36, 1)';

export const MOTION = {
	/** The camera fit, and the desk reflow that rides with it. Same beat. */
	move: 480,
	/** A directional turn: one spread sliding past another. */
	slide: 360,
	/** The cover-open flight on browsers without native snapshots. */
	flight: 480,
	/** Close fully in place, then center the finished cover. */
	coverClose: 1000,
	/** Put the finished spread aside, then settle its revealed cover. */
	coverFinish: 1080,
	/** A sheet stepping back or arriving at a focus change. */
	fade: 240,
	/**
	 * A pinch settling onto its fit, and the rung change it starts. Kept slower
	 * than a turn: the camera is travelling, not swapping a page. Gecko uses
	 * the same beat on per-sheet snapshots instead of the live camera.
	 */
	zoom: 420,
	/**
	 * Zooming *in* off the contact sheet is a much longer throw than zooming
	 * out of a fitted page — it opens one thumbnail to a whole page — so it gets
	 * a longer beat. One duration for both made the opening feel like a cut.
	 */
	zoomIn: 600
} as const;

/**
 * A state flag that gates a CSS transition has to outlive it: a late frame or a
 * throttled tab would otherwise cut the last frame, which shows as a jump.
 */
export const MOVE_END_MS = MOTION.move + 60;
/** The slide overlay is removed once its keyframes are done painting. */
export const SLIDE_END_MS = MOTION.slide + 20;
/** The hero is removed a hair after it lands, with the world already veiled. */
export const FLIGHT_END_MS = MOTION.flight + 20;
/** The zoom's own flag outlives its shorter transition. */
export const ZOOM_END_MS = MOTION.zoom + 60;

/**
 * The contract as custom properties, set once on the reader surface. Every
 * transition in the reader subtree reads `--motion-*`, so no component repeats
 * a duration.
 */
export function motionCss(): string {
	return [
		`--motion-ease: ${MOVE_EASE}`,
		`--motion-move: ${MOTION.move}ms`,
		`--motion-slide: ${MOTION.slide}ms`,
		`--motion-flight: ${MOTION.flight}ms`,
		`--motion-fade: ${MOTION.fade}ms`,
		`--motion-zoom: ${MOTION.zoom}ms`,
		`--motion-zoom-ease: ${ZOOM_EASE}`
	].join('; ');
}

/** True when the reader asked for stillness, by setting or by system. */
export function prefersStill(
	motion: 'auto' | 'reduce',
	media: { matches: boolean }
): boolean {
	return motion === 'reduce' || (motion === 'auto' && media.matches);
}

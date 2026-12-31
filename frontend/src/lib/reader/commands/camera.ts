/**
 * The camera: where the paper sits on screen, and how it gets there.
 *
 * Every move goes through `moveTo`, which sets the "a transition is happening"
 * flag *before* the transform changes: a flag set in an effect arrives after
 * the new transform is committed, and no turn ever animates. The pinch session
 * eases the live camera toward a target instead of stepping it.
 */
import { anchorZoom, clampCamera, isMagnified, panBy as panCamera, settle, topAligned, type Camera } from '../camera';
import { MOTION, MOVE_END_MS } from '../motion';
import { ZOOM_MAX, type ReaderState } from '../state.svelte';

/** An A4 page's width in layout px: what a scale delta moves on screen. */
const SHEET_PX = 794;

/**
 * The travel, in screen px, below which a pinch step cannot be seen.
 *
 * The easing is exponential, so it has an infinite tail: it approaches the
 * target and never arrives. Left alone it spent its last ~300 ms moving the
 * page by fractions of a pixel while every frame still re-rendered the whole
 * sheet — measured on the gallery pinch as 18 frames falling from 4.5 px per
 * frame to 0.02. So the step stops on total travel, not on an epsilon per axis.
 */
const IMPERCEPTIBLE_PX = 0.5;

/**
 * One frame of the pinch easing, pure so the landing is testable.
 *
 * `dt` is clamped: a backgrounded tab resumes with a huge gap, and one step
 * should never jump the whole way.
 */
export function zoomStep(
	cam: Camera,
	target: Camera,
	dt: number
): { cam: Camera; done: boolean } {
	// A 31 ms time constant follows the fingers without the old ~400 ms
	// release tail. Time-based easing behaves the same at 60 and 120 Hz.
	const k = 1 - Math.exp(-32 * Math.max(0, Math.min(0.05, dt)));
	const travel =
		Math.hypot(target.x - cam.x, target.y - cam.y) + Math.abs(target.s - cam.s) * SHEET_PX;
	// Arriving means arriving: a step that would land under half a pixel is the
	// landing, so the camera is set to the target and the session ends here.
	if (travel <= IMPERCEPTIBLE_PX) return { cam: { ...target }, done: true };
	return {
		cam: {
			x: cam.x + (target.x - cam.x) * k,
			y: cam.y + (target.y - cam.y) * k,
			s: cam.s + (target.s - cam.s) * k
		},
		done: false
	};
}

/**
 * Ride the pinch's shorter beat. A gesture the fingers are still on should
 * answer quickly, and one pinch can trigger a *rung* change rather than a
 * camera move (zooming out of a fitted page opens the gallery), so the flag has
 * to be set by the caller before that move starts.
 */
export function zoomBeat(r: ReaderState, ms: number = MOTION.zoom) {
	if (r.reduced) return;
	r.zoomMs = ms;
	r.zoomMove = true;
	r.after('zoomMove', ms + 60, () => (r.zoomMove = false));
}

export function moveTo(r: ReaderState, next: Camera) {
	r.animating = !r.reduced;
	r.cancel('animation');
	if (r.animating) r.after('animation', MOVE_END_MS, () => (r.animating = false));
	r.cam = next;
}

export function setCamera(r: ReaderState, next: Camera, smooth = false) {
	if (smooth) moveTo(r, next);
	else {
		r.animating = false;
		r.cam = next;
	}
}

/** The fitted landing for the current rung, keeping a reader's zoom if asked. */
export function land(r: ReaderState, keepScale = false, factor = 1, instant = false, ratio: number | null = null) {
	r.endZoomSession();
	// A pinch rung change cuts rather than animating the scaled desk; a
	// discrete move keeps the glide (see goShelf).
	const apply = (cam: Camera) => (instant ? setCamera(r, cam, false) : moveTo(r, cam));
	const ratioZoom = ratio !== null && r.stop === 'group' ? Math.max(1, ratio) : null;
	if (r.mode === 'single' && r.stop === 'group') {
		const sheet = r.desk.sheets[r.gi] ?? r.desk.sheets[0] ?? r.desk.bounds;
		const scale = ratioZoom !== null ? r.singleScale() * ratioZoom * factor : keepScale ? Math.max(r.singleScale(), r.cam.s) : r.singleScale() * factor;
		apply(topAligned(sheet, r.viewport, scale, r.singlePad()));
		return;
	}
	if (r.mode === 'magazine' && r.cover) {
		apply(r.frameCover());
		return;
	}
	const base = r.frameCurrent();
	const keepZoom = keepScale && r.stop !== 'shelf';
	const scale = ratioZoom !== null ? base.s * ratioZoom * factor : keepZoom ? Math.max(base.s, r.cam.s) : base.s * factor;
	apply(r.centreOn(r.currentBox(), scale));
}

/** The first frame and every resize: the reader's saved default zoom, never their live one. */
export function openAtDefault(r: ReaderState) {
	const base = r.frameCurrent();
	const scale = base.s * r.view.defaultZoom;
	if (r.mode === 'single' && r.stop === 'group') {
		const sheet = r.desk.sheets[r.gi] ?? r.desk.sheets[0] ?? r.desk.bounds;
		moveTo(r, topAligned(sheet, r.viewport, scale, r.singlePad()));
		return;
	}
	moveTo(r, r.centreOn(r.currentBox(), scale));
}

export function settleToFit(r: ReaderState) {
	r.clearEdge();
	moveTo(r, r.frameCurrent());
}

export function frameViewport(r: ReaderState, ratio: number | null) {
	if (!r.interacted) {
		openAtDefault(r);
		return;
	}
	if (r.flip) return;
	if (ratio !== null) {
		land(r, false, 1, false, ratio);
		return;
	}
	if (isMagnified(r.cam, r.frameCurrent())) {
		setCamera(r, clampCamera(r.cam, r.currentBox(), r.viewport, { x: 24, y: 24 }), false);
		return;
	}
	land(r, false);
}

/**
 * Zoom about a screen point and leave that point exactly where it was. The
 * camera is deliberately not clamped here: clamping re-centres a page that
 * fits, and that is what walked the page away from the pointer. Anchored
 * zooming is self-limiting, because the page grows out from the point under the
 * finger and shrinks back into it.
 */
export function zoomTo(r: ReaderState, from: Camera, factor: number, x: number, y: number, smooth = true) {
	const base = r.frameCurrent();
	const scale = Math.min(base.s * ZOOM_MAX, Math.max(base.s, from.s * factor));
	const target = anchorZoom(from, from.s > 0 ? scale / from.s : 1, { x, y });
	// "Settle onto the fit" only when the pinch comes *down* from a zoom, where a
	// hair above the fit is a rounding artefact worth cleaning up. When it comes
	// *up* off the fit, a hair above is exactly where the pointer is; snapping it
	// back is what left a trackpad pinch (a run of hair-above-fit steps) stuck at
	// the fit and unable to zoom in at all.
	const next = factor < 1 ? settle(target, base) : target;
	if (smooth) {
		// Set before the transform changes, or the shorter beat misses the frame
		// the transition starts on and the zoom runs the turn's duration anyway.
		zoomBeat(r);
		moveTo(r, next);
	} else setCamera(r, next, false);
}

/** Move the paper by a drag or a wheel delta, inside the box a pan may travel in.
 *
 * The pointer delta moves the *content* with it, so the camera offset goes the
 * opposite way: the sign flip is the command's only rule, the move itself is
 * the pure `panBy` (../camera).
 */
export function panBy(r: ReaderState, dx: number, dy: number) {
	const next = clampCamera(panCamera(r.cam, -dx, -dy), r.panBox(), r.viewport, {
		x: 24,
		y: 24
	});
	setCamera(r, next, false);
}

/**
 * The session behind a pinch. Every ctrl-wheel event grows this *target* around
 * the pointer, and an rAF loop eases the live camera toward it, so a burst of
 * events reads as one continuous, anchored zoom instead of a staccato of steps.
 */
export function beginZoomSession(r: ReaderState) {
	if (!r.zoomRaf) {
		r.zoomLastT = performance.now();
		r.zoomRaf = requestAnimationFrame((now) => zoomFrame(r, now));
	}
}

function zoomFrame(r: ReaderState, now: number) {
	const target = r.zoomTarget;
	if (!target) {
		r.zoomRaf = 0;
		return;
	}
	const dt = (now - r.zoomLastT) / 1000;
	r.zoomLastT = now;
	const step = zoomStep(r.cam, target, dt);
	setCamera(r, step.cam, false);
	if (!step.done) {
		r.zoomRaf = requestAnimationFrame((next) => zoomFrame(r, next));
		return;
	}
	r.zoomRaf = 0;
	r.zoomTarget = null;
	// Coming down from a zoom, a hair above the fit is a rounding artefact:
	// the rest is the fitted group (the rule zoomTo owns).
	const final = settle(target, r.frameCurrent());
	if (final.s !== target.s) moveTo(r, final);
}

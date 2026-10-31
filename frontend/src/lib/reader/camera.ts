/**
 * The reader's camera (docs/reader-rebuild-design.md (Camera and movement)).
 *
 * A camera is `{x, y, s}` applied to the sheets as a translate and a scale. Pure
 * arithmetic: the component owns the animation, this owns the rules. The one
 * rule that must never be reimplemented elsewhere is the floor — zoom out stops
 * at the fit, so a reader cannot fall out of the page they are reading.
 */

export interface Camera {
	x: number;
	y: number;
	s: number;
}

/** A rectangle in world coordinates, from the fitted box of a page or a group. */
export interface Box {
	x: number;
	y: number;
	w: number;
	h: number;
}

export interface Viewport {
	w: number;
	h: number;
}

export interface Pad {
	x: number;
	y: number;
}

/** Default framing: a page stops short of the toolbar and both screen edges. */
export const FIT_PAD: Pad = { x: 60, y: 96 };

/** A page is never magnified past this by an automatic fit. */
export const FIT_CEILING = 2.4;

/** How far past the fit a reader may zoom. Sticky in, floored out. */
export const ZOOM_FACTOR = 4;

/** Under this much drift from the fit, a settle tidies the camera up. */
export const SETTLE_TOLERANCE = 0.06;

export function fit(box: Box, viewport: Viewport, pad: Pad = FIT_PAD, ceiling = FIT_CEILING): Camera {
	const s = Math.min(
		(viewport.w - 2 * pad.x) / Math.max(1, box.w),
		(viewport.h - 2 * pad.y) / Math.max(1, box.h),
		ceiling
	);
	return centre(box, viewport, s > 0 ? s : 1);
}

function centre(box: Box, viewport: Viewport, s: number): Camera {
	return {
		x: (viewport.w - box.w * s) / 2 - box.x * s,
		y: (viewport.h - box.h * s) / 2 - box.y * s,
		s
	};
}

/** Zoom around a screen point, so the point under the finger does not move. */
export function anchorZoom(camera: Camera, factor: number, anchor: { x: number; y: number }): Camera {
	const s = camera.s * factor;
	const worldX = (anchor.x - camera.x) / camera.s;
	const worldY = (anchor.y - camera.y) / camera.s;
	return { x: anchor.x - worldX * s, y: anchor.y - worldY * s, s };
}

/** Hold the scale between the fit of the current group and the zoom ceiling. */
export function clampZoom(camera: Camera, fitScale: number, factor = ZOOM_FACTOR): Camera {
	const max = fitScale * factor;
	if (camera.s >= fitScale && camera.s <= max) return camera;
	return { ...camera, s: Math.min(max, Math.max(fitScale, camera.s)) };
}

/**
 * Shift the camera offset by dx/dy. A positive delta moves the *page* up and
 * left, so content follows a pointer that moves down and right only when the
 * caller negates the pointer delta (see commands/camera.ts).
 */
export function panBy(camera: Camera, dx: number, dy: number): Camera {
	return { x: camera.x + dx, y: camera.y + dy, s: camera.s };
}

/**
 * Where the camera should come to rest after an input ends. A zoomed-in camera
 * is left alone (sticky zoom); anything at or under the fit, including a nudge
 * just past it, becomes the fit of the current group.
 */
export function settle(camera: Camera, fitCamera: Camera, tolerance = SETTLE_TOLERANCE): Camera {
	if (camera.s < fitCamera.s * (1 + tolerance)) return fitCamera;
	return camera;
}

/**
 * The unit move a drag asks for, or null when it was too short to mean one.
 * The dominant axis wins, and the direction is the way the content should go,
 * so dragging left moves to the next page.
 */
export function stepFromDrag(dx: number, dy: number, threshold = 52): { dx: number; dy: number } | null {
	if (Math.max(Math.abs(dx), Math.abs(dy)) < threshold) return null;
	if (Math.abs(dx) >= Math.abs(dy)) return { dx: dx < 0 ? 1 : -1, dy: 0 };
	return { dx: 0, dy: dy < 0 ? 1 : -1 };
}

/**
 * The floor and ceiling of the zoom ladder for one framing. `minus` returns to
 * this scale and stops; the gallery is a separate, outer rung.
 */
export function zoomLadder(fitCamera: Camera, factor = ZOOM_FACTOR): { min: number; max: number } {
	return { min: fitCamera.s, max: fitCamera.s * factor };
}

/** True when the camera is materially above the fitted scale. */
export function isMagnified(camera: Camera, fitCamera: Camera, tolerance = SETTLE_TOLERANCE): boolean {
	return camera.s > fitCamera.s * (1 + tolerance);
}

/**
 * Keep a world box inside the viewport while panning. A box larger than the
 * viewport stops with `pad` clear at each edge; a smaller one may sit anywhere
 * inside that frame. It is never silently re-centred: re-centring a box that
 * fits is what made a pointer zoom walk the page away from the pointer.
 */
export function clampCamera(camera: Camera, box: Box, viewport: Viewport, pad: Pad = FIT_PAD): Camera {
	const axis = (position: number, start: number, size: number, screen: number, edge: number): number => {
		// `near` puts the box's leading edge at the pad, `far` puts its trailing
		// edge there. Which one is the floor depends on whether the box is larger
		// than the frame, so sort them instead of assuming an order.
		const near = edge - start * camera.s;
		const far = screen - edge - (start + size) * camera.s;
		const lo = Math.min(near, far);
		const hi = Math.max(near, far);
		return Math.min(hi, Math.max(lo, position));
	};
	return {
		x: axis(camera.x, box.x, box.w, viewport.w, pad.x),
		y: axis(camera.y, box.y, box.h, viewport.h, pad.y),
		s: camera.s
	};
}

/**
 * The page nearest a screen anchor on the vertical stack. Single page uses this
 * to keep its active tab honest while the reader scrolls freely, and to decide
 * whether a stop is close enough to a page edge to snap.
 */
export function nearestTop(
	sheets: Box[],
	camera: Camera,
	anchor: number
): { index: number; distance: number } {
	let best = { index: 0, distance: Infinity };
	sheets.forEach((sheet, index) => {
		const distance = Math.abs(camera.y + sheet.y * camera.s - anchor);
		if (distance < best.distance) best = { index, distance };
	});
	return best;
}

/** A camera that puts a page's top edge at the reading anchor, centred across. */
export function topAligned(sheet: Box, viewport: Viewport, scale: number, pad: Pad = FIT_PAD): Camera {
	return {
		x: (viewport.w - sheet.w * scale) / 2 - sheet.x * scale,
		y: pad.y - sheet.y * scale,
		s: scale
	};
}

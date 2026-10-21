/**
 * The magazine leaf (docs/reader-rebuild-design.md (Camera and movement)).
 *
 * A turn builds the leaf once and drives it with a requestAnimationFrame
 * loop. This file owns the leaf's shape, its easing, the camera travel and
 * where the turn lands. The component owns the frame: it calls these and
 * writes the results into state, so a turn is testable without a browser.
 */
import type { Box, Camera, Viewport } from './camera';
import type { Direction } from './gestures';
import {
	frameCover,
	frameCurrent,
	frameGroup,
	spreadBox,
	spreadFace,
	type PageRef,
	type ReaderGeom,
	type ReaderPos
} from './readerModel';

/** How long one leaf takes to turn. */
export const FLIP_DURATION_MS = 560;

/** The in-flight magazine leaf. */
export interface Flip {
	dir: Direction;
	from: number;
	to: number;
	p: number;
	front: PageRef;
	back: PageRef;
	underLeft: PageRef;
	underRight: PageRef;
	landed: boolean;
	book: Box;
	/** Set only when the camera travels too: opening out of the cover, or closing onto it. */
	camFrom: Camera | null;
	camTo: Camera | null;
}

/**
 * Build the leaf for a turn. The magazine is a loop: after the last leaf the
 * book closes onto the cover (`to === -1`), and turning back from the cover
 * reopens at the last spread.
 */
export function flipTarget(geom: ReaderGeom, pos: ReaderPos, cam: Camera, dir: Direction): Flip {
	const from = pos.cover ? -1 : pos.gi;
	let to = from + dir;
	if (to >= geom.desk.groups.length) to = -1;
	else if (to < -1) to = geom.desk.groups.length - 1;
	const forward = dir > 0;
	// Forward, the right page turns and its back becomes the new left page.
	// Backward, the left page turns and its front becomes the new right page.
	const front = forward ? spreadFace(geom, from, 'right') : spreadFace(geom, to, 'right');
	let back: PageRef;
	if (forward) {
		back = spreadFace(geom, to, 'left');
	} else if (to === -1) {
		// Closing onto the cover keeps the cover on *both* faces, so the leaf
		// swings shut showing the cover and lands exactly on it. A real book
		// would show its blank inside cover here, which reads as a ghost page
		// in the middle of the screen.
		back = 'cover';
	} else {
		back = spreadFace(geom, from, 'left');
	}
	let camTo: Camera | null = null;
	if (from === -1) camTo = frameGroup(geom, to);
	else if (to === -1) camTo = frameCover(geom);
	return {
		dir,
		from,
		to,
		p: 0,
		front,
		back,
		underLeft: forward ? spreadFace(geom, from, 'left') : spreadFace(geom, to, 'left'),
		underRight: forward ? spreadFace(geom, to, 'right') : spreadFace(geom, from, 'right'),
		landed: false,
		book: spreadBox(geom, from < 0 ? 0 : from),
		// Opening out of the cover and closing onto it move the camera, and that
		// move is driven by the turn itself so the two motions cannot drift apart.
		camFrom: from === -1 || to === -1 ? { ...cam } : null,
		camTo
	};
}

/**
 * Soft start, quick middle, soft landing. A cubic spends its first third
 * barely moving, which reads as a pause before the page snaps across.
 */
export function flipEased(v: number): number {
	return v < 0.5 ? 2 * v * v : 1 - Math.pow(-2 * v + 2, 2) / 2;
}

/**
 * Advance a leaf that is already partway through its turn. The swap happens
 * once the leaf is on its way home: it lies exactly on the page it landed on,
 * and that page takes over underneath so the two planes stop fighting at
 * 180deg.
 */
export function stepFlip(flip: Flip, fromP: number, eased: number): {
	p: number;
	landed: boolean;
	underLeft: PageRef;
	underRight: PageRef;
} {
	const p = fromP + (1 - fromP) * eased;
	const landed = flip.landed || p > 0.88;
	return {
		p,
		landed,
		underLeft: landed && flip.dir > 0 ? flip.back : flip.underLeft,
		underRight: landed && flip.dir < 0 ? flip.front : flip.underRight
	};
}

/** Zoom and pan between two cameras without passing through a lurch. */
export function travelCameras(viewport: Viewport, from: Camera, to: Camera, q: number): Camera {
	const s = from.s * Math.pow(to.s / from.s, q);
	const focus = (camera: Camera) => ({
		x: (viewport.w / 2 - camera.x) / camera.s,
		y: (viewport.h / 2 - camera.y) / camera.s
	});
	const a = focus(from);
	const b = focus(to);
	const fx = a.x + (b.x - a.x) * q;
	const fy = a.y + (b.y - a.y) * q;
	return { x: viewport.w / 2 - fx * s, y: viewport.h / 2 - fy * s, s };
}

/** Where a finished turn leaves the reader: on the cover, or on the spread. */
export function flipLanding(geom: ReaderGeom, to: number): { cover: boolean; gi: number; cam: Camera } {
	if (to === -1) return { cover: true, gi: 0, cam: frameCover(geom) };
	return { cover: false, gi: to, cam: frameCurrent(geom, { gi: to, cover: false, stop: 'group' }) };
}

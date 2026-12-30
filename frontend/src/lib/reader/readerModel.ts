/**
 * The reader's geometry and pagination as pure functions. Everything here is a
 * function of an edition, its desk and the current position: no component state,
 * no camera, no DOM. That keeps the reader component a thin orchestrator and
 * lets the book pagination and the framing be unit-tested on their own.
 */
import type { Box, Camera, Pad, Viewport } from './camera';
import { fit, topAligned } from './camera';
import type { Desk } from './desk';
import type { Axis, Direction } from './gestures';
import type { ReaderMode } from './settings';
import type { DrawnPage } from '../layout/page';

/** One face of a magazine spread: a page index, the cover, the inside cover, or blank. */
export type PageRef = number | 'cover' | 'inside' | null;
/** Where the reader has stopped: reading a page or a spread, or the whole paper. */
export type Stop = 'group' | 'shelf';

/** Static facts: the edition's pages, the laid-out desk, the viewport, the mode. */
export interface ReaderGeom {
	pages: DrawnPage[];
	desk: Desk;
	viewport: Viewport;
	mode: ReaderMode;
	/** A one-page book, when the viewport is too narrow for a spread. */
	narrow: boolean;
	pageSize: { w: number; h: number };
}
/** The reader's position within the edition. */
export interface ReaderPos {
	/** The group (spread or page) the reader is on. */
	gi: number;
	/** The magazine's cover, when it is open. */
	cover: boolean;
	stop: Stop;
}

// ---- pagination ----------------------------------------------------------

export function pageIndexOf(pages: DrawnPage[], key: string): number {
	return pages.findIndex((page) => page.key === key);
}

/** Which group a page number lives in, in reading order. */
export function groupFor(geom: ReaderGeom, pageIndex: number): number {
	if (geom.mode === 'single' || geom.narrow) return pageIndex;
	// The magazine puts page 1 on the right of the opening spread, so page n
	// lives in spread ceil(n / 2).
	if (geom.mode === 'magazine') return Math.max(0, Math.ceil(pageIndex / 2));
	return Math.floor(pageIndex / 2);
}

/**
 * The two faces of a magazine spread, in book order. Slot 0 is
 * [inside cover | page 1], so the cover leaf folds onto the title opening and
 * every later spread carries the next two pages, right page odd.
 */
export function spreadPages(geom: ReaderGeom, index: number): [PageRef, PageRef] {
	const ref = (i: number): PageRef => (i < 0 ? 'inside' : geom.pages[i] ? i : null);
	if (geom.narrow) return [null, ref(index)];
	return [ref(index * 2 - 1), ref(index * 2)];
}

/** One face of a spread. Slot -1 is the closed book: its right face is the cover. */
export function spreadFace(geom: ReaderGeom, index: number, side: 'left' | 'right'): PageRef {
	if (index < 0) return side === 'right' ? 'cover' : null;
	if (geom.narrow) return side === 'right' ? spreadPages(geom, index)[1] : null;
	const [left, right] = spreadPages(geom, index);
	return side === 'left' ? left : right;
}

/** The page keys a group shows, for the range label. Empty when the group is blank. */
export function spreadKeys(geom: ReaderGeom, index: number): string[] {
	if (geom.mode !== 'magazine') return geom.desk.groups[index]?.keys ?? [];
	return spreadPages(geom, index)
		.map((ref) => (typeof ref === 'number' ? geom.pages[ref]?.key : undefined))
		.filter((key): key is string => !!key);
}

/** The first real page of the spread or page the reader is on. */
export function currentPageIndex(geom: ReaderGeom, view: ReaderPos): number {
	if (view.cover) return 0;
	if (geom.mode === 'single') return view.gi;
	if (geom.mode === 'magazine') {
		const [left, right] = spreadPages(geom, view.gi);
		const ref = typeof left === 'number' ? left : right;
		return typeof ref === 'number' ? ref : 0;
	}
	const key = geom.desk.groups[view.gi]?.keys[0];
	const index = key ? pageIndexOf(geom.pages, key) : -1;
	return index < 0 ? 0 : index;
}

// ---- geometry ------------------------------------------------------------

/**
 * The box the cover occupies. A one-page book stands where page 1 stands; a
 * two-page book's cover is its right-hand leaf, the left half being the blank
 * inside cover.
 */
export function coverBox(geom: ReaderGeom): Box {
	if (geom.narrow) return spreadBox(geom, 0);
	return { x: geom.pageSize.w, y: 0, w: geom.pageSize.w, h: geom.pageSize.h };
}

/** The box a magazine spread occupies: one page, or two joined at the fold. */
export function spreadBox(geom: ReaderGeom, index: number): Box {
	const group = geom.desk.groupBoxes[index] ?? geom.desk.bounds;
	if (geom.narrow) return { x: group.x, y: 0, w: geom.pageSize.w, h: geom.pageSize.h };
	return { x: group.x, y: 0, w: geom.pageSize.w * 2, h: geom.pageSize.h };
}

/** The box the reader is currently on: the frame the camera fits and pans within. */
export function currentBox(geom: ReaderGeom, view: ReaderPos): Box {
	if (geom.mode === 'magazine') return view.cover ? coverBox(geom) : spreadBox(geom, view.gi);
	if (view.stop === 'shelf') return geom.desk.bounds;
	if (geom.mode === 'single') {
		const sheet = geom.desk.sheets[view.gi] ?? geom.desk.sheets[0];
		return sheet ?? geom.desk.bounds;
	}
	return geom.desk.groupBoxes[view.gi] ?? geom.desk.bounds;
}

/** The camera that centres a box at a scale. */
export function centreOn(box: Box, viewport: Viewport, scale: number): Camera {
	return {
		x: (viewport.w - box.w * scale) / 2 - box.x * scale,
		y: (viewport.h - box.h * scale) / 2 - box.y * scale,
		s: scale
	};
}

/** The camera that fits a spread on the reading desk. */
export function frameGroup(geom: ReaderGeom, index: number): Camera {
	const pad = geom.narrow ? { x: 12, y: 12 } : { x: 48, y: 52 };
	return fit(geom.desk.groupBoxes[index] ?? geom.desk.bounds, geom.viewport, pad, 1.6);
}

/** The camera that fits the magazine's cover on the desk. */
export function frameCover(geom: ReaderGeom): Camera {
	return fit(coverBox(geom), geom.viewport, geom.narrow ? { x: 12, y: 12 } : { x: 48, y: 48 }, 1);
}

/** The cover-open hero: where the joined spread flies to, and how it starts. */
export interface CoverHero {
	/** The joined spread's rect in stage pixels, at the landing camera. */
	rect: Box;
	/** Which half of the spread the tapped page occupies; 'solo' on a one-page book. */
	tapped: 'left' | 'right' | 'solo';
	/** Initial `translate3d(dx, dy, 0) scale(k)`, transform-origin 0 0. */
	dx: number;
	dy: number;
	k: number;
}

/**
 * The cover-open flight, as pure arithmetic. The spread is rendered at `rect`
 * and animated from `translate3d(dx, dy, 0) scale(k)` to the identity, which
 * maps the tapped page's thumbnail rect (`from`, stage pixels) onto its half
 * of the spread. The partner page rides along in the same transform, so the
 * two pages that go together open as one object.
 */
export function coverHero(geom: ReaderGeom, pageIndex: number, from: Box, landing: Camera): CoverHero {
	const gi = groupFor(geom, pageIndex);
	const world = spreadBox(geom, gi);
	const rect: Box = {
		x: landing.x + world.x * landing.s,
		y: landing.y + world.y * landing.s,
		w: world.w * landing.s,
		h: world.h * landing.s
	};
	const k = from.h / rect.h;
	let tapped: 'left' | 'right' | 'solo' = 'solo';
	let half = 0;
	if (!geom.narrow) {
		const [left] = spreadPages(geom, gi);
		if (left === pageIndex) tapped = 'left';
		else {
			tapped = 'right';
			half = rect.w / 2;
		}
	}
	return {
		rect,
		tapped,
		dx: from.x - rect.x - k * half,
		dy: from.y - rect.y,
		k
	};
}

export function singlePad(narrow: boolean): Pad {
	return narrow ? { x: 12, y: 12 } : { x: 24, y: 44 };
}

/**
 * The single-page reading scale. One whole page, never a column of one: fit
 * both directions and stop at 100%, so no page is ever cropped and nothing has
 * to be scrolled to be seen. Reading closer is a zoom, not the default.
 */
export function singleScale(geom: ReaderGeom): number {
	const pad = singlePad(geom.narrow);
	return Math.min(
		1,
		(geom.viewport.w - 2 * pad.x) / Math.max(1, geom.pageSize.w),
		(geom.viewport.h - 2 * pad.y) / Math.max(1, geom.pageSize.h)
	);
}

/** The camera the reader is settled on, given where they have stopped. */
export function frameCurrent(geom: ReaderGeom, view: ReaderPos): Camera {
	if (geom.mode === 'magazine') return view.cover ? frameCover(geom) : frameGroup(geom, view.gi);
	if (geom.mode === 'single') {
		if (view.stop === 'shelf') return fit(geom.desk.bounds, geom.viewport, { x: 32, y: 64 }, 0.55);
		const sheet = geom.desk.sheets[view.gi] ?? geom.desk.sheets[0] ?? geom.desk.bounds;
		return topAligned(sheet, geom.viewport, singleScale(geom), singlePad(geom.narrow));
	}
	if (view.stop === 'shelf') return fit(geom.desk.bounds, geom.viewport, { x: 32, y: 48 }, 0.8);
	return frameGroup(geom, view.gi);
}

/**
 * The content already lies against the edge a gesture travels to, so the
 * gesture can reach past the page. A page that fits the stage is at both
 * edges at once.
 */
export function edgeAt(
	box: Box,
	cam: Camera,
	viewport: Viewport,
	axis: Axis,
	dir: Direction,
	pad = 24
): boolean {
	const start = axis === 'x' ? box.x : box.y;
	const size = axis === 'x' ? box.w : box.h;
	const screen = axis === 'x' ? viewport.w : viewport.h;
	if (size * cam.s <= screen - pad * 2) return true;
	const camera = axis === 'x' ? cam.x : cam.y;
	return dir > 0 ? camera + (start + size) * cam.s <= screen + pad : camera + start * cam.s >= -pad;
}

/**
 * Whether the paper can still move in the gesture direction: the content
 * overflows the axis, and the edge the gesture reveals is not yet at rest
 * against the frame. The wheel pans while this holds, and only then falls to
 * the guarded edge rule — pan first, arm at the resting edge.
 */
export function panRoom(
	box: Box,
	cam: Camera,
	viewport: Viewport,
	axis: Axis,
	dir: Direction,
	pad = 24
): boolean {
	const start = axis === 'x' ? box.x : box.y;
	const size = axis === 'x' ? box.w : box.h;
	const screen = axis === 'x' ? viewport.w : viewport.h;
	if (size * cam.s <= screen - pad * 2) return false;
	const camera = axis === 'x' ? cam.x : cam.y;
	return dir > 0
		? camera + (start + size) * cam.s > screen - pad + 0.5
		: camera + start * cam.s < pad - 0.5;
}

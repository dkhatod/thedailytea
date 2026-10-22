/**
 * Navigation: everything that changes where the reader is, and the two flights
 * that carry the eye there.
 *
 * Commands take the reader state as their first argument and return nothing.
 * They read the model and write through the camera, so the layers stay a DAG:
 * `input.ts` calls these, these call `commands/camera.ts`, and neither imports
 * the other way round.
 */
import { tick } from 'svelte';
import { anchorZoom, clampCamera, nearestTop, topAligned } from '../camera';
import { zoomBeat } from './camera';
import { changeGalleryScene, changeMagazineScene, cutScaledMotion } from './magazineScene';
import {
	FLIP_DURATION_MS,
	flipEased,
	flipLanding,
	flipTarget,
	stepFlip,
	travelCameras
} from '../flip';
import type { Axis, Direction, GestureRun } from '../gestures';
import { DRAG_TRAVEL, TURN_TRAVEL } from '../gestures';
import { MOTION, MOVE_END_MS } from '../motion';
import * as readerModel from '../readerModel';
import type { ReaderMode } from '../settings';
import { ZOOM_MAX, type ReaderState } from '../state.svelte';
import { land, moveTo, setCamera, zoomTo } from './camera';

const MODE_LABEL: Record<ReaderMode, string> = {
	newspaper: 'Newspaper',
	magazine: 'Magazine',
	single: 'Single page'
};

/** A pending cover-to-page open, running after the thumbnail zoom settles. */
export function cancelCoverOpen(r: ReaderState) {
	r.settleScene();
	r.cancel('coverOpen');
}

// ---- movement -------------------------------------------------------------

export function goGroup(
	r: ReaderState,
	index: number,
	keepScale = r.zoomed,
	axis?: Axis,
	dir?: Direction,
	startPull?: { x: number; y: number }
) {
	if (!r.desk.groups[index]) return;
	r.clearEdge();
	// Two camera positions on the desk can lie on different rows. Sliding
	// the camera between them would travel diagonally through empty desk;
	// a directional input (arrows, wheel, drag) instead carries the old and
	// new spreads along its own axis, so the paper moves the way the gesture does.
	const oldCamera = { ...r.cam };
	const from = r.spreadKeys(r.gi);
	r.gi = index;
	r.stop = 'group';
	r.cover = false;
	if (axis && dir && r.mode === 'newspaper' && !r.reduced) {
		const base = r.frameCurrent();
		const next = r.centreOn(r.currentBox(), keepScale ? Math.max(base.s, oldCamera.s) : base.s);
		r.cancel('slide');
		r.slide = {
			from,
			to: r.spreadKeys(r.gi),
			oldCamera,
			newCamera: next,
			axis,
			dir,
			pull: startPull ?? { x: 0, y: 0 }
		};
		setCamera(r, next);
		r.after('slide', MOTION.slide + 20, () => (r.slide = null));
	} else land(r, keepScale);
}

export function goPage(r: ReaderState, index: number, keepScale = r.zoomed) {
	r.endZoomSession();
	if (index < 0 || index >= r.pages.length) {
		r.flash(index < 0 ? 'Beginning of this edition' : 'End of this edition');
		return;
	}
	r.clearEdge();
	r.gi = index;
	r.stop = 'group';
	r.cover = false;
	const sheet = r.desk.sheets[index];
	const scale = keepScale ? Math.max(r.singleScale(), r.cam.s) : r.singleScale();
	moveTo(r, topAligned(sheet, r.viewport, scale, { x: 24, y: 44 }));
}

export function goShelf(r: ReaderState, instant = false) {
	r.endZoomSession();
	r.lastFocusIndex = r.gi;
	r.clearEdge();
	r.clearPull();
	if (r.mode === 'magazine') {
		changeMagazineScene(r, () => {
			r.cover = true;
			setCamera(r, r.frameCover());
		});
		return;
	}
	// Snapshot callbacks commit both the camera and desk in one frame;
	// the native snapshots supply the motion instead of the live paper.
	if (!instant) r.beginGlide();
	r.stop = 'shelf';
	r.cover = false;
	if (instant) setCamera(r, r.frameCurrent());
	else moveTo(r, r.frameCurrent());
}

export function returnFromGallery(r: ReaderState, instant = false) {
	if (r.mode === 'magazine') {
		changeMagazineScene(r, () => {
			r.gi = Math.min(r.lastFocusIndex, Math.max(0, r.desk.groups.length - 1));
			r.cover = false;
			r.stop = 'group';
			r.clearEdge();
			setCamera(r, r.frameGroup(r.gi));
		}, 1);
		return;
	}
	if (!instant) r.beginGlide();
	r.gi = Math.min(r.lastFocusIndex, Math.max(0, r.desk.groups.length - 1));
	r.cover = false;
	r.stop = 'group';
	r.clearEdge();
	land(r, false, 1, instant);
}

export function onGallery(r: ReaderState) {
	r.interacted = true;
	cancelCoverOpen(r);
	r.settleHero();
	// The toolbar is a rung change too, so Gecko gets the same snapshot scene
	// instead of the choppy live zoom. Chromium and WebKit keep the glide.
	if (r.gallery) galleryRung(r, () => returnFromGallery(r), () => returnFromGallery(r, true), MOTION.zoom);
	else galleryRung(r, () => goShelf(r), () => goShelf(r, true), MOTION.zoom);
}

export async function chooseMode(r: ReaderState, next: ReaderMode) {
	if (next === r.mode || r.flip) return;
	r.settleHero();
	cancelCoverOpen(r);
	r.interacted = true;
	const key = r.pages[r.currentPageIndex()]?.key;
	const before = r.desk.sheets.find((sheet) => sheet.key === key);
	const anchor =
		before && !r.cover
			? {
					x: r.cam.x + before.x * r.cam.s,
					y: r.cam.y + before.y * r.cam.s,
					s: r.cam.s
				}
			: null;
	r.settings = r.settingsForMode(next);
	r.stop = 'group';
	r.cover = false;
	r.gi = key ? r.groupFor(r.pageIndexOf(key)) : 0;
	// The desk re-flows on a mode change too, so it glides with the camera
	// exactly like a rung change does; without this the camera tweened away
	// from sheets that had already cut to their new slots.
	r.beginGlide();
	await tick();
	if (anchor) {
		const after = r.desk.sheets.find((sheet) => sheet.key === key);
		if (after) {
			r.animating = false;
			r.cam = { x: anchor.x - after.x * anchor.s, y: anchor.y - after.y * anchor.s, s: anchor.s };
		}
	}
	requestAnimationFrame(() => land(r, false));
	r.saveDefaultSoon();
	r.flash(`${MODE_LABEL[next]} mode`);
}

export function step(r: ReaderState, dir: Direction, axis?: Axis, startPull?: { x: number; y: number }) {
	if (r.mode === 'magazine') {
		turn(r, dir);
		return;
	}
	if (r.stop === 'shelf') {
		const index = dir > 0 ? 0 : r.pages.length - 1;
		const key = r.pages[index]?.key;
		if (key) jumpTo(r, key);
		return;
	}
	if (r.mode === 'single') {
		goPage(r, r.gi + dir);
		return;
	}
	// Newspaper reading order is linear, so a turn always goes to the next
	// pair. A spatial search left a turn at the end of a row with nowhere to
	// go, which read as a broken swipe.
	if (!r.desk.groups[r.gi + dir]) {
		r.flash(dir > 0 ? 'End of this edition' : 'Beginning of this edition');
		return;
	}
	goGroup(r, r.gi + dir, r.zoomed, axis, dir, startPull);
}

export function jumpTo(r: ReaderState, key: string, instant = false) {
	r.settleHero();
	cancelCoverOpen(r);
	if (r.gallery && r.mode !== 'magazine' && !instant) {
		galleryRung(r, () => landOnPage(r, key), () => landOnPage(r, key, true), MOTION.zoomIn);
		return;
	}
	landOnPage(r, key, instant);
}

/** State mutation inside a scene must not cancel the scene that owns it. */
function landOnPage(r: ReaderState, key: string, instant = false) {
	const pageIndex = r.pageIndexOf(key);
	if (pageIndex < 0) return;
	const group = r.groupFor(pageIndex);
	r.cover = false;
	r.stop = 'group';
	r.gi = group;
	r.clearEdge();
	r.clearPull();
	// The gallery and reading desk use different sheet coordinates. An
	// anchored zoom from the old desk magnifies the wrong world point and
	// can fly past empty desk or land on a corner. Frame the whole spread.
	// The sheets glide between desks on the same tween the camera rides,
	// so the opening reads as one move; a cut here left the reader blinking
	// from contact sheet to page.
	if (!instant) r.beginGlide();
	if (instant) setCamera(r, r.frameCurrent());
	else moveTo(r, r.frameCurrent());
}

export function followPage(r: ReaderState, pageKey: string) {
	r.settleHero();
	cancelCoverOpen(r);
	const pageIndex = r.pageIndexOf(pageKey);
	if (pageIndex < 0) return;
	const sourceKey = r.pages[r.currentPageIndex()]?.key ?? '';
	r.returnTo = {
		settings: { ...r.settings },
		stop: r.stop,
		gi: r.gi,
		cover: r.cover,
		cam: { ...r.cam },
		label: sourceKey
	};
	const group = r.groupFor(pageIndex);
	r.cover = false;
	r.stop = 'group';
	r.gi = group;
	r.clearEdge();
	r.clearPull();
	moveTo(r, r.frameCurrent());
	r.targetKey = pageKey;
	r.after('target', 1700, () => (r.targetKey = null));
	// A continuation is a reading act, so it may zoom in slightly. It never
	// zooms out from a magnification the reader chose.
	const base = r.frameCurrent();
	if (r.cam.s < base.s * 1.18) {
		requestAnimationFrame(() => {
			const next = anchorZoom(r.cam, 1.18, { x: r.viewport.w / 2, y: r.viewport.h * 0.55 });
			moveTo(r, clampToBox(r, next));
		});
	}
}

function clampToBox(r: ReaderState, cam: ReturnType<typeof anchorZoom>) {
	return clampCamera(cam, r.currentBox(), r.viewport, { x: 24, y: 24 });
}

export function returnJump(r: ReaderState) {
	r.settleHero();
	cancelCoverOpen(r);
	const point = r.returnTo;
	if (!point) return;
	r.returnTo = null;
	r.settings = point.settings;
	r.stop = point.stop;
	r.gi = point.gi;
	r.cover = point.cover;
	r.clearEdge();
	r.clearPull();
	r.animating = false;
	r.cam = point.cam;
	r.targetKey = null;
}

// ---- the cover ------------------------------------------------------------

export function openFromCover(r: ReaderState, index: number, el?: HTMLElement | null) {
	const target = r.groupFor(index);
	cancelCoverOpen(r);
	r.settleHero();
	if (r.cover && (cutScaledMotion() || r.reduced)) {
		const key = r.pages[index]?.key;
		if (key) changeGalleryScene(r, () => landOnPage(r, key, true), MOTION.zoomIn);
		return;
	}
	const open = () => {
		r.cancel('coverOpen');
		if (!r.cover) return;
		if (target === 0) {
			// Choosing page 1 is opening the magazine, so the cover folds onto
			// the title opening instead of cutting to it.
			turn(r, 1);
			return;
		}
		if (!el || r.reduced) {
			// Any later page is a jump, and a jump does not pretend to be a turn.
			r.cover = false;
			r.stop = 'group';
			r.gi = target;
			r.clearEdge();
			r.clearPull();
			requestAnimationFrame(() => moveTo(r, r.frameGroup(r.gi)));
			return;
		}
		// The joined spread flies from the zoomed thumbnail to its fitted
		// spread; the real sheets take over where it lands.
		flyOpen(r, index, target, el);
	};
	if (!el || r.reduced) {
		open();
		return;
	}
	// The tap opens in two steps: the camera first zooms into the tapped
	// thumbnail, so the cover opens out of the page the reader chose
	// instead of cutting from the whole cover to one spread. The zoom
	// deliberately ignores the normal ceiling — a thumbnail is far below
	// the fitted cover, so the ceiling would leave it half opened.
	const rect = el.getBoundingClientRect();
	const hostRect = r.host?.getBoundingClientRect();
	const cx = rect.left + rect.width / 2 - (hostRect?.left ?? 0);
	const cy = rect.top + rect.height / 2 - (hostRect?.top ?? 0);
	const worldW = rect.width / r.cam.s;
	if (worldW <= 0) {
		open();
		return;
	}
	moveTo(r, anchorZoom(r.cam, r.viewport.w * 0.72 / (worldW * r.cam.s), { x: cx, y: cy }));
	r.after('coverOpen', MOTION.move, open);
}

/**
 * The second step of a cover tap: the joined spread — the tapped page and
 * its partner — flies from the zoomed thumbnail to the fitted spread. The
 * world is veiled for the flight (the hero covers exactly where the spread
 * lands), so the cover-to-spread swap happens out of sight and the real
 * sheets take over in the same frame the flight ends.
 */
function flyOpen(r: ReaderState, index: number, target: number, el: HTMLElement | null) {
	const frame = el?.querySelector<HTMLElement>('.thumb-frame');
	const rect = frame?.getBoundingClientRect();
	const hostRect = r.host?.getBoundingClientRect();
	if (!rect || !hostRect || rect.width <= 0 || rect.height <= 0) {
		// No measurable thumbnail: land directly, the way a jump always did.
		r.cover = false;
		r.stop = 'group';
		r.gi = target;
		r.clearEdge();
		r.clearPull();
		requestAnimationFrame(() => moveTo(r, r.frameGroup(target)));
		return;
	}
	const from = {
		x: rect.left - hostRect.left,
		y: rect.top - hostRect.top,
		w: rect.width,
		h: rect.height
	};
	const landing = r.frameGroup(target);
	const flight = readerModel.coverHero(r.geom, index, from, landing);
	const [left, right] = r.spreadPages(target);
	// The swap and the hero mount in one flush: the world is veiled in the
	// same frame its content changes, so nothing pops.
	r.cover = false;
	r.stop = 'group';
	r.gi = target;
	r.clearEdge();
	r.clearPull();
	r.animating = false;
	r.cam = landing;
	r.hero = {
		gi: target,
		rect: flight.rect,
		dx: flight.dx,
		dy: flight.dy,
		k: flight.k,
		tapped: flight.tapped,
		spread: [left, right],
		flying: false
	};
	r.heroRaf = requestAnimationFrame(() => {
		if (!r.hero) return;
		r.hero.flying = true;
		r.after('hero', MOTION.flight + 20, () => r.settleHero());
	});
}

// ---- zoom -----------------------------------------------------------------

/** The ladder: in magnifies a page, out steps to the next rung below it. */
export function zoom(r: ReaderState, direction: Direction) {
	r.settleHero();
	cancelCoverOpen(r);
	r.interacted = true;
	r.endZoomSession();
	r.clearEdge();
	r.clearPull();
	if (direction > 0 && r.gallery) {
		galleryRung(r, () => returnFromGallery(r), () => returnFromGallery(r, true), MOTION.zoomIn);
		return;
	}
	if (direction < 0 && !r.zoomed) {
		// Zooming out past a whole page is how the whole paper is reached, so
		// the ladder's last rung is the contact sheet, not a wall.
		if (!r.gallery) galleryRung(r, () => goShelf(r), () => goShelf(r, true), MOTION.zoom);
		return;
	}
	zoomTo(r, r.cam, direction > 0 ? 1.22 : 0.82, r.viewport.w / 2, r.viewport.h / 2);
}

/**
 * A pinch across a rung either animates the live camera (Chromium, WebKit) or
 * runs as frozen snapshots (Gecko), which never re-rasterises a scaled page.
 */
function galleryRung(r: ReaderState, animated: () => void, instant: () => void, beat: number) {
	// Magazine owns a stage-wide scene already; do not nest it inside a
	// per-sheet gallery transition (its DOM has no named gallery sheets).
	if (r.mode === 'magazine') {
		animated();
		return;
	}
	if (!cutScaledMotion() && !r.reduced) {
		zoomBeat(r, beat);
		animated();
		return;
	}
	// Gecko (and a reduced-motion reader, as a fade) uses frozen snapshots; a
	// renderer without the View Transition API falls back to the one-frame cut.
	changeGalleryScene(r, instant, beat);
}

/** Cover miniatures are DOM content, not sheets in the reading desk geometry. */
function openCoverAt(r: ReaderState, x: number, y: number) {
	const rect = r.host?.getBoundingClientRect();
	const thumb = typeof document === 'undefined' ? null :
		document.elementFromPoint(x + (rect?.left ?? 0), y + (rect?.top ?? 0))
			?.closest<HTMLElement>('.cover .thumb');
	const index = thumb ? Array.from(r.host?.querySelectorAll('.cover .thumb') ?? []).indexOf(thumb) : -1;
	if (index >= 0) openFromCover(r, index, thumb);
	else returnFromGallery(r);
}

export function zoomAround(r: ReaderState, factor: number, x: number, y: number) {
	// Whatever this pinch ends up doing — a jump, opening the gallery, closing
	// it — rides the pinch's own beat, not the page-turn one. Opening a page is
	// the long throw, so it gets the longer beat.
	const beat = factor > 1 ? MOTION.zoomIn : MOTION.zoom;
	r.interacted = true;
	r.clearEdge();
	r.clearPull();
	if (factor > 1 && r.mode === 'magazine' && r.cover) {
		r.zoomStop = true;
		r.endZoomSession();
		openCoverAt(r, x, y);
		return;
	}
	if (factor > 1 && r.stop === 'shelf') {
		// Zooming in from the contact sheet opens the page under the pointer,
		// not whichever page was open before the gallery.
		const key = r.pageAt(x, y);
		const change = (instant: boolean) =>
			key ? landOnPage(r, key, instant) : returnFromGallery(r, instant);
		galleryRung(r, () => change(false), () => change(true), beat);
		return;
	}
	// Zooming out from a page that is already whole is how the contact sheet
	// is reached, on the wheel as well as on the button.
	if (factor < 1 && !r.zoomed && !r.gallery) {
		galleryRung(r, () => goShelf(r), () => goShelf(r, true), beat);
		return;
	}
	zoomBeat(r, beat);
	zoomTo(r, r.cam, factor, x, y, false);
}

export function toggleZoomAt(r: ReaderState, x: number, y: number) {
	// A touch double tap arrives twice: once from the second pointerup and
	// once as the browser's dblclick. Only the first one is a gesture.
	const now = performance.now();
	if (now - r.lastToggleAt < 600) return;
	r.lastToggleAt = now;
	r.interacted = true;
	r.endZoomSession();
	r.clearEdge();
	r.clearPull();
	if (r.mode === 'magazine' && r.cover) {
		openCoverAt(r, x, y);
		return;
	}
	if (r.zoomed) {
		r.clearEdge();
		moveTo(r, r.frameCurrent());
	} else zoomTo(r, r.cam, 1.5, x, y);
}

// ---- the magazine leaf ----------------------------------------------------

export function previewLeaf(
	r: ReaderState,
	dir: Direction,
	progress: number,
	input: 'drag' | 'wheel'
) {
	if (r.reduced || (r.flip && !r.flipPreview)) return;
	if (!r.flip || r.flip.dir !== dir) {
		const target = flipTarget(r.geom, r.pos(), r.cam, dir);
		// The gallery has no 3D preview. A committed gesture changes scenes;
		// an uncommitted one leaves the current page exactly where it was.
		if (target.from === -1 || target.to === -1) return;
		r.flip = target;
	}
	r.flipPreview = input;
	r.flip = { ...r.flip, p: Math.min(0.75, progress) };
	if (r.flip.camFrom && r.flip.camTo) {
		r.cam = travelCameras(r.viewport, r.flip.camFrom, r.flip.camTo, r.flip.p);
	}
}

export function finishPreview(r: ReaderState) {
	if (!r.flip || !r.flipPreview) return;
	r.flipFromP = r.flip.p;
	r.flipPreview = null;
	r.flipStartedAt = performance.now();
	requestAnimationFrame((now) => runFlip(r, now));
}

export function cancelPreview(r: ReaderState) {
	if (!r.flip || !r.flipPreview) return;
	const from = r.flip.p;
	const start = performance.now();
	r.flipPreview = null;
	const retract = (now: number) => {
		if (!r.flip) return;
		const q = Math.min(1, (now - start) / 200);
		r.flip = { ...r.flip, p: from * (1 - q) };
		if (r.flip.camFrom && r.flip.camTo) {
			r.cam = travelCameras(r.viewport, r.flip.camFrom, r.flip.camTo, r.flip.p);
		}
		if (q < 1) requestAnimationFrame(retract);
		else r.flip = null;
	};
	requestAnimationFrame(retract);
}

/**
 * Turn one leaf. A spread turn only moves the leaf; an opening or closing
 * turn moves the camera as well, so the book opens out of the cover instead
 * of cutting to the spread.
 */
export function turn(r: ReaderState, dir: Direction) {
	if (r.mode !== 'magazine') return;
	cancelCoverOpen(r);
	if (r.flip) {
		r.queuedTurn = dir;
		return;
	}
	r.clearEdge();
	r.clearPull();
	const target = flipTarget(r.geom, r.pos(), r.cam, dir);
	r.lastFocusIndex = Math.max(0, target.to);
	if (target.from === -1 || target.to === -1) {
		changeMagazineScene(r, () => applyFlipLanding(r, target.to), dir);
		return;
	}
	if (r.reduced) {
		applyFlipLanding(r, target.to);
		return;
	}
	// An ordinary turn only moves the leaf; the camera stays on the book.
	if (!target.camFrom && !target.camTo) r.animating = false;
	r.flip = target;
	r.flipStartedAt = performance.now();
	r.flipFromP = 0;
	requestAnimationFrame((now) => runFlip(r, now));
}

function runFlip(r: ReaderState, now: number) {
	if (!r.flip) return;
	const v = Math.min(1, (now - r.flipStartedAt) / (FLIP_DURATION_MS * (1 - r.flipFromP)));
	const eased = flipEased(v);
	const stepped = stepFlip(r.flip, r.flipFromP, eased);
	if (r.flip.camFrom && r.flip.camTo) {
		r.cam = travelCameras(r.viewport, r.flip.camFrom, r.flip.camTo, stepped.p);
	}
	r.flip = { ...r.flip, ...stepped };
	if (v < 1) requestAnimationFrame((next) => runFlip(r, next));
	else applyFlipLanding(r, r.flip.to);
}

function applyFlipLanding(r: ReaderState, to: number) {
	const landing = flipLanding(r.geom, to);
	r.flip = null;
	r.flipPreview = null;
	r.animating = false;
	r.cover = landing.cover;
	r.gi = landing.gi;
	r.stop = 'group';
	r.cam = landing.cam;
	r.pull = { x: 0, y: 0 };
	const queued = r.queuedTurn;
	r.queuedTurn = null;
	if (queued) requestAnimationFrame(() => turn(r, queued));
}

// ---- single-page scrolling ------------------------------------------------

export function scheduleSnap(r: ReaderState) {
	r.after('snap', 170, () => {
		if (r.mode !== 'single' || r.stop !== 'group' || r.flip) return;
		const found = nearestTop(r.desk.sheets, r.cam, 44);
		if (found.distance < Math.min(r.viewport.h * 0.34, r.pageSize.h * r.cam.s * 0.42)) {
			const sheet = r.desk.sheets[found.index];
			r.gi = found.index;
			moveTo(r, topAligned(sheet, r.viewport, r.cam.s, { x: 24, y: 44 }));
		} else updateActiveFromScroll(r);
	});
}

export function updateActiveFromScroll(r: ReaderState) {
	if (r.mode !== 'single' || r.stop !== 'group') return;
	const found = nearestTop(r.desk.sheets, r.cam, r.viewport.h * 0.42);
	if (found.index !== r.gi) r.gi = found.index;
}

export { ZOOM_MAX, TURN_TRAVEL, DRAG_TRAVEL, MOVE_END_MS };
export type { GestureRun, Axis, Direction };

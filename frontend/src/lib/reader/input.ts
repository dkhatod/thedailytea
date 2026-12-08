/**
 * The three input surfaces: pointer, wheel, keyboard.
 *
 * They read the gesture model in `gestures.ts` (which is pure) and call the
 * navigation commands. They own no reader state of their own except the run
 * bookkeeping a gesture needs, so nothing here is reachable from the model.
 */
import type { EditionItem } from '../layout/types';
import { planKeyOfPage } from '../curated/reader';
import {
	axisOfDelta,
	dragCommits,
	edgeArmed,
	feedRun,
	pullFor,
	spentWheelPulse,
	DRAG_TRAVEL,
	PULL_LIMIT,
	QUIET_MS,
	TURN_TRAVEL,
	type Axis,
	type Direction
} from './gestures';
import { nextLabel, stepTarget } from './groups';
import { anchorZoom, clampCamera } from './camera';
import * as readerModel from './readerModel';
import { ZOOM_MAX, type ReaderState } from './state.svelte';
import { beginZoomSession, panBy, setCamera, settleToFit } from './commands/camera';
import {
	goPage,
	onGallery,
	jumpTo,
	previewLeaf,
	finishPreview,
	cancelPreview,
	returnJump,
	scheduleSnap,
	step,
	toggleZoomAt,
	turn,
	updateActiveFromScroll,
	zoomAround,
	cancelCoverOpen
} from './commands/navigate';

/** The stage's short side: the unit a follow offset is measured against. */
function stageSpan(r: ReaderState): number {
	return Math.min(r.viewport.w, r.viewport.h);
}

// ---- the edge handoff -----------------------------------------------------

function edgeAt(r: ReaderState, axis: Axis, dir: Direction): boolean {
	return readerModel.edgeAt(r.currentBox(), r.cam, r.viewport, axis, dir);
}

/**
 * Arm the edge: the first outward run shows the hint and pulls the paper a
 * little; a second run in the same direction commits the turn. The armed
 * intent survives only while the reader stays at the same page.
 */
function armEdge(r: ReaderState, axis: Axis, dir: Direction) {
	const page = r.currentPageIndex();
	if (edgeArmed(r.edgeIntent, axis, dir, page)) {
		r.clearEdge();
		const start = { ...r.pull };
		r.pull = { x: 0, y: 0 };
		step(r, dir, axis, start);
		return;
	}
	r.edgeIntent = { axis, dir, page };
	const label = nextLabel(dir, r.geom, r.pos(), r.mode);
	r.edgeHint = label
		? `Swipe again for ${label}`
		: dir > 0
			? 'End of this edition'
			: 'Beginning of this edition';
	r.pull = {
		x: axis === 'x' ? -dir * 12 : 0,
		y: axis === 'y' ? -dir * 12 : 0
	};
	r.after('pull', 130, () => {
		r.pull = { x: 0, y: 0 };
		r.pullSettling = true;
		r.after('pullSettle', 300, () => (r.pullSettling = false));
	});
}

// ---- wheel ----------------------------------------------------------------

/** Reset the wheel run after quiet, then run the caller's own cleanup. */
function quietWheel(r: ReaderState, after?: () => void) {
	r.after('wheel', QUIET_MS, () => {
		r.wheelRun = null;
		r.pull = { x: 0, y: 0 };
		r.pullSettling = false;
		if (after) after();
	});
}

/**
 * A wheel run that closed the reader is the paper's own prior-page run, and its
 * momentum tail is still arriving when the reader unmounts. Left alone, that
 * tail turns the page you just came back to. Mute the paper's wheel until the
 * tail is actually quiet, then hand control back — the mute is renewed by every
 * event, so it can never expire mid-tail.
 */
export function muteWheel(r: ReaderState) {
	r.wheelMuted = true;
	// Start from a fresh run: a spent run must not count toward a turn.
	r.wheelRun = null;
	r.pull = { x: 0, y: 0 };
	r.after('mute', QUIET_MS, () => (r.wheelMuted = false));
}

function turnFromWheel(r: ReaderState, event: WheelEvent) {
	const delta = axisOfDelta(event.deltaX, event.deltaY);
	if (!delta) return;
	const result = feedRun(r.wheelRun, delta.axis, delta.dir, delta.amount, false, TURN_TRAVEL);
	r.wheelRun = result.run;
	quietWheel(r, () => {
		if (r.flipPreview === 'wheel') cancelPreview(r);
	});
	if (r.mode === 'magazine') {
		// A wheel run lifts the leaf, not the entire book. Its momentum tail
		// remains spent until quiet, so it cannot turn a second spread.
		if (result.phase === 'pull' && delta.axis === 'x') {
			previewLeaf(r, delta.dir, (result.run.travel / TURN_TRAVEL) * 0.5, 'wheel');
		} else if (result.phase === 'turn') {
			if (r.flipPreview === 'wheel') finishPreview(r);
			else turn(r, delta.dir);
		}
		return;
	}
	if (result.phase === 'turn') {
		// The run keeps its axis, so the spread slides the way the wheel moved
		// it, and it leaves from where the pull left it, so the turn reads as
		// one continuous move instead of a snap back and then a slide.
		const start = { ...r.pull };
		r.pull = { x: 0, y: 0 };
		step(r, delta.dir, delta.axis, start);
	} else if (result.phase === 'pull') {
		const offset = pullFor(result.run, stageSpan(r), PULL_LIMIT);
		r.pull = { x: delta.axis === 'x' ? offset : 0, y: delta.axis === 'y' ? offset : 0 };
	} else {
		r.pull = { x: 0, y: 0 };
	}
}

function wheelEdge(r: ReaderState, event: WheelEvent) {
	const delta = axisOfDelta(event.deltaX, event.deltaY);
	if (!delta) return;
	const result = feedRun(r.wheelRun, delta.axis, delta.dir, delta.amount, true, TURN_TRAVEL);
	r.wheelRun = result.run;
	quietWheel(r);
	if (result.phase === 'turn') armEdge(r, delta.axis, delta.dir);
}

export function onWheel(r: ReaderState, event: WheelEvent) {
	if (r.openItem) return;
	if (r.wheelMuted) {
		event.preventDefault();
		r.interacted = true;
		r.cancel('mute');
		r.after('mute', QUIET_MS, () => (r.wheelMuted = false));
		return;
	}
	event.preventDefault();
	r.interacted = true;
	const pinching = event.ctrlKey || event.metaKey;
	if (pinching) {
		r.after('zoom', QUIET_MS, () => (r.zoomStop = false));
		// The remainder of a consumed pinch is not new input. In particular,
		// it must not skip the snapshot started by the first event.
		if (r.zoomStop) return;
	} else if (r.wheelRun?.spent) {
		const delta = axisOfDelta(event.deltaX, event.deltaY);
		const pulse = spentWheelPulse(r.wheelRun, delta?.amount ?? 0);
		if (!pulse.fresh) {
			r.wheelRun = pulse.run;
			quietWheel(r);
			return;
		}
		// A distinct push can turn another page before the old tail goes quiet.
		r.wheelRun = null;
	}
	// Fresh input may interrupt a scene; the tail of a spent run must not.
	r.settleHero();
	cancelCoverOpen(r);
	if (pinching) {
		// Measure against the stage itself: the bar may be one row or two, and
		// the pointer must zoom the paper under it, not the paper plus the bar.
		const rect = r.host?.getBoundingClientRect();
		// The step follows the wheel's own size, so a trackpad nudge is a
		// small change and one mouse notch is a readable one. A fixed step per
		// event made a fast trackpad jump straight to the ceiling. The gain is
		// tuned so a normal pinch lands near 2x in one gesture, Apple-style;
		// the 0.2 clamp still caps fast flicks and mouse notches at 1.22x.
		const stepSize = Math.max(-0.2, Math.min(0.2, -event.deltaY * 0.004));
		const x = event.clientX - (rect?.left ?? 0);
		const y = event.clientY - (rect?.top ?? 0);
		const crossing = (stepSize > 0 && r.gallery) ||
			(stepSize < 0 && !r.zoomed && !r.gallery);
		if (crossing) {
			// Consume at initiation: a snapshot commits its new rung later.
			// One pinch cannot also magnify the destination before it arrives.
			r.zoomStop = true;
			r.endZoomSession();
			zoomAround(r, Math.exp(stepSize), x, y);
			return;
		}
		if (r.reduced) {
			zoomAround(r, Math.exp(stepSize), x, y);
			return;
		}
		// The smooth pinch: grow the target around the pointer and ease the
		// camera toward it. Every event re-anchors the target at the pointer,
		// so the zoom follows the area the reader is aiming at.
		r.clearEdge();
		r.clearPull();
		const base = r.frameCurrent();
		if (!r.zoomTarget) r.zoomTarget = { ...r.cam };
		const grown = anchorZoom(r.zoomTarget, Math.exp(stepSize), { x, y });
		const scale = Math.min(base.s * ZOOM_MAX, Math.max(base.s, grown.s));
		// The floor and the ceiling hold the point under the pointer still.
		const wx = (x - grown.x) / grown.s;
		const wy = (y - grown.y) / grown.s;
		r.zoomTarget = { x: x - wx * scale, y: y - wy * scale, s: scale };
		beginZoomSession(r);
		return;
	}
	if (r.mode === 'magazine' && r.cover) {
		// A scrollable cover scrolls its page list under the pointer; the
		// leaf only turns from the cover's own margin.
		const grid = r.coverGrid(event.target);
		if (grid) {
			grid.scrollTop += event.deltaY;
			return;
		}
	}
	if (r.mode === 'single' && r.stop === 'group') {
		panBy(r, event.deltaX, event.deltaY);
		scheduleSnap(r);
		return;
	}
	if (r.stop === 'shelf') {
		panBy(r, event.deltaX, event.deltaY);
		return;
	}
	if (r.zoomed) {
		const delta = axisOfDelta(event.deltaX, event.deltaY);
		if (!delta) return;
		// Pan first: while the paper can still move this way, the wheel moves
		// it. Only at a resting edge does an outward run arm the next spread,
		// and a fresh run turns it — the guarded edge rule.
		if (readerModel.panRoom(r.currentBox(), r.cam, r.viewport, delta.axis, delta.dir)) {
			r.clearEdge();
			r.wheelRun = null;
			panBy(r, event.deltaX, event.deltaY);
		} else {
			wheelEdge(r, event);
		}
		return;
	}
	turnFromWheel(r, event);
}

// ---- pointer --------------------------------------------------------------

export function onPointerDown(r: ReaderState, event: PointerEvent) {
	// A press is the reader driving the desk again: end the cover flight.
	r.settleHero();
	cancelCoverOpen(r);
	if (event.button !== 0 || r.flip || r.interactive(event.target)) return;
	r.interacted = true;
	r.endZoomSession();
	r.drag = {
		x: event.clientX,
		y: event.clientY,
		id: event.pointerId,
		moved: false,
		cam: { ...r.cam },
		grid: r.coverGrid(event.target)
	};
	r.clearEdge();
}

export function onPointerMove(r: ReaderState, event: PointerEvent) {
	const drag = r.drag;
	if (!drag) return;
	const dx = event.clientX - drag.x;
	const dy = event.clientY - drag.y;
	if (!drag.moved && Math.hypot(dx, dy) > 5) {
		drag.moved = true;
		(event.currentTarget as HTMLElement).setPointerCapture?.(drag.id);
	}
	if (!drag.moved) return;
	r.cancel('snap');
	const panning = r.stop === 'shelf' || r.zoomed || (r.mode === 'single' && r.stop === 'group');
	if (panning) {
		const next = clampCamera(
			{ ...drag.cam, x: drag.cam.x + dx, y: drag.cam.y + dy },
			r.panBox(),
			r.viewport,
			{ x: 24, y: 24 }
		);
		setCamera(r, next, false);
		if (r.mode === 'single') updateActiveFromScroll(r);
		return;
	}
	if (r.mode === 'magazine') {
		if (drag.grid && Math.abs(dy) >= Math.abs(dx)) {
			// A vertical drag on a scrollable cover scrolls the page list
			// instead of turning the leaf.
			drag.grid.scrollTop += dy;
			drag.y = event.clientY;
			return;
		}
		if (Math.abs(dx) > Math.abs(dy)) {
			previewLeaf(r, dx < 0 ? 1 : -1, Math.abs(dx) / (r.viewport.w * 0.55), 'drag');
		} else if (r.flipPreview === 'drag') cancelPreview(r);
		return;
	}
	const delta = axisOfDelta(dx, dy, 'x');
	const cap = stageSpan(r) * PULL_LIMIT;
	const offset = delta ? Math.max(-cap, Math.min(cap, delta.amount)) : 0;
	r.pull = { x: delta?.axis === 'x' ? offset : 0, y: delta?.axis === 'y' ? offset : 0 };
}

export function onPointerUp(r: ReaderState, event: PointerEvent) {
	const drag = r.drag;
	if (!drag) return;
	const moved = drag.moved;
	const start = drag;
	r.drag = null;
	const dx = event.clientX - start.x;
	const dy = event.clientY - start.y;
	if (!moved) {
		const hit = document.elementFromPoint(event.clientX, event.clientY);
		// A double tap on the paper toggles fit and 150%; a tap on a story
		// opens the story, so it is left alone.
		if (event.pointerType !== 'mouse' && !hit?.closest('[data-item]')) {
			const now = performance.now();
			const repeated =
				r.lastTap &&
				now - r.lastTap.at < 320 &&
				Math.hypot(event.clientX - r.lastTap.x, event.clientY - r.lastTap.y) < 28;
			if (repeated) {
				r.lastTap = null;
				const rect = r.host?.getBoundingClientRect();
				toggleZoomAt(r, event.clientX - (rect?.left ?? 0), event.clientY - (rect?.top ?? 0));
				return;
			}
			r.lastTap = { at: now, x: event.clientX, y: event.clientY };
		}
		onStageClick(r, event);
		return;
	}
	if (r.mode === 'single' && r.stop === 'group') {
		scheduleSnap(r);
		return;
	}
	if (r.stop === 'shelf' || r.zoomed) {
		const delta = axisOfDelta(dx, dy, 'x');
		const committed = dragCommits(dx, dy, DRAG_TRAVEL);
		if (delta && committed && edgeAt(r, delta.axis, committed)) armEdge(r, delta.axis, committed);
		else {
			r.clearEdge();
			r.clearPull();
		}
		return;
	}
	const dir = dragCommits(dx, dy, DRAG_TRAVEL);
	if (r.mode === 'magazine') {
		if (dir && Math.abs(dx) >= Math.abs(dy)) {
			if (r.flipPreview === 'drag' && r.flip?.dir === dir) finishPreview(r);
			else turn(r, dir);
		} else cancelPreview(r);
		return;
	}
	if (dir) {
		// The committed axis travels with the turn, so the spread slides
		// along the way the drag travelled, starting where the finger left it.
		const startPull = { ...r.pull };
		r.clearPull();
		step(r, dir, Math.abs(dx) >= Math.abs(dy) ? 'x' : 'y', startPull);
	} else {
		r.pull = { x: 0, y: 0 };
		r.pullSettling = true;
		r.after('pullSettle', 300, () => (r.pullSettling = false));
	}
}

/**
 * A press that did not turn into a drag: a tap on a sheet opens it, a tap on a
 * headline opens the story.
 */
function onStageClick(r: ReaderState, event: PointerEvent) {
	const hit = document.elementFromPoint(event.clientX, event.clientY);
	if (!hit || r.interactive(hit)) return;
	// A placed sheet names itself by `data-page`; a curated sheet states the camera key
	// beside a page whose own `data-page` is its number in the plan (Sheet.svelte).
	const sheet = hit.closest('[data-sheet], [data-page]');
	const key = sheetKeyOf(sheet);
	if (r.gallery) {
		// A tap on a sheet in the contact sheet opens it. The cover is the
		// magazine's gallery, and a tap on a contents thumbnail opens its
		// page; a tap anywhere else stays on the cover. Both go through the
		// same path as a jump from the bar, so the desk glides with the
		// camera instead of cutting under it.
		if (key) jumpTo(r, key);
		return;
	}
	if (r.mode === 'magazine' && r.cover) return;
	// A headline opens its story. This is read before the sheet's own jump, as the
	// docstring above says: a page that is not yet in the active set must not swallow the
	// tap a reader makes on a title it can see (a curated sheet is one page per key, so
	// every plan page a reader taps is one that is not active yet).
	const cell = hit.closest('[data-item]');
	const headline = titleHandle(hit);
	if (cell && headline) {
		const found = articleOf(r, cell.getAttribute('data-item') ?? '');
		if (found) {
			void r.openArticle(found, cell);
			return;
		}
	}
	if (key && !r.activeKeys.includes(key)) jumpTo(r, key);
}

/**
 * The camera key a sheet states. A placed sheet names itself by `data-page`; a curated
 * sheet states the key beside a page whose own `data-page` is its number in the plan.
 */
function sheetKeyOf(sheet: Element | null): string {
	return sheet?.getAttribute('data-sheet') ?? sheet?.getAttribute('data-page') ?? '';
}

/**
 * The element a title is drawn on, when the tap or keypress landed on one.
 *
 * Two contracts, one owner: a headline in a heading tag (HeadRows, the renderers),
 * and the element an entry look marks `data-title` — a listings line, a tile
 * caption, an agenda entry, a contents pointer, where the title is not a heading
 * but is still the item's handle. Both paths that open an item — a click and a
 * keypress — read this one function, so they cannot disagree.
 */
function titleHandle(el: Element | null): Element | null {
	if (!el) return null;
	return el.closest('h1, h2, h3') ?? el.closest('[data-title]');
}

/**
 * The article a page names, from the `data-item` a title carries.
 *
 * Two engines, two keys: a placed sheet names a row by its section and place, and a
 * curated page names the item itself (ADR-0089 §7). Both paths that open an article — a
 * click and a keypress — read this one function, so they cannot disagree.
 */
function articleOf(r: ReaderState, itemKey: string): EditionItem | undefined {
	const byPlace = r.edition.items.find(
		(candidate) => `${candidate.sectionKey}:${candidate.position}` === itemKey
	);
	return byPlace ?? r.edition.items.find((candidate) => candidate.itemId === itemKey);
}

/** Activate the native article button, including assistive-technology clicks. */
export function onArticleClick(r: ReaderState, event: MouseEvent) {
	const target = event.target as Element | null;
	const control = target?.closest('[data-article-control]');
	if (!control || r.openItem || r.gallery) {
		pressPage(r, target);
		return;
	}
	const found = articleOf(r, control.getAttribute('data-article-control') ?? '');
	if (found) {
		(control as HTMLElement).focus({ preventScroll: true });
		void r.openArticle(found, control);
	}
}

/**
 * Turn to the page a primitive points at (a contents row, `page_ref`).
 *
 * The plan states the page's own number and the camera frames pages by key, so the key comes
 * from `planKeyOfPage`, the one place the two meet. A row the edition gave no page states no
 * number, and a press on it does nothing.
 */
function pressPage(r: ReaderState, target: Element | null) {
	const ref = target?.closest('[data-page-ref]');
	if (!ref || r.openItem || r.gallery) return;
	const n = Number(ref.getAttribute('data-page-ref'));
	if (!Number.isInteger(n) || n < 1) return;
	(ref as HTMLElement).focus({ preventScroll: true });
	jumpTo(r, planKeyOfPage(n));
}

// ---- keyboard -------------------------------------------------------------

export function onKey(r: ReaderState, event: KeyboardEvent) {
	r.settleHero();
	cancelCoverOpen(r);
	if (r.openItem) return;
	r.interacted = true;
	if (event.defaultPrevented) return;
	if (event.metaKey || event.ctrlKey || event.altKey) return;
	const target = event.target as HTMLElement | null;
	if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;

	if (
		(event.key === 'Enter' || event.key === ' ') &&
		(target?.closest('[data-article-control]') || target?.closest('[data-page-ref]'))
	)
		return;

	const headline = titleHandle(target);
	if (headline && (event.key === 'Enter' || event.key === ' ')) {
		event.preventDefault();
		const sheet = headline.closest('[data-sheet], [data-page]');
		if (r.stop === 'shelf') {
			if (sheet) jumpTo(r, sheetKeyOf(sheet));
			return;
		}
		const cell = headline.closest('[data-item]');
		const found = articleOf(r, cell?.getAttribute('data-item') ?? '');
		if (found) void r.openArticle(found);
		return;
	}

	if (event.key === 'Escape') {
		event.preventDefault();
		if (r.settingsOpen) {
			r.settingsOpen = false;
			return;
		}
		if (r.returnTo) {
			returnJump(r);
			return;
		}
		if (r.mode !== 'magazine' && r.stop === 'group' && r.zoomed) {
			settleToFit(r);
			return;
		}
		if (r.mode !== 'magazine' && r.stop === 'group') {
			onGallery(r);
			return;
		}
		if (r.mode === 'magazine' && r.cover) turn(r, 1);
		return;
	}

	if (r.mode === 'single' && r.stop === 'group') {
		if (event.key === 'ArrowLeft') {
			event.preventDefault();
			goPage(r, r.gi - 1);
		} else if (event.key === 'ArrowRight') {
			event.preventDefault();
			goPage(r, r.gi + 1);
		} else if (event.key === 'ArrowDown' || event.key === 'PageDown') {
			event.preventDefault();
			// At fit, down means the next page. Zoomed in, it means scroll.
			if (r.zoomed) {
				panBy(r, 0, event.key === 'PageDown' ? r.viewport.h * 0.8 : r.viewport.h * 0.34);
				scheduleSnap(r);
			} else goPage(r, r.gi + 1);
		} else if (event.key === 'ArrowUp' || event.key === 'PageUp') {
			event.preventDefault();
			if (r.zoomed) {
				panBy(r, 0, event.key === 'PageUp' ? -r.viewport.h * 0.8 : -r.viewport.h * 0.34);
				scheduleSnap(r);
			} else goPage(r, r.gi - 1);
		}
		return;
	}

	if (r.mode === 'magazine') {
		if (event.key === 'ArrowLeft') {
			event.preventDefault();
			turn(r, -1);
		} else if (event.key === 'ArrowRight') {
			event.preventDefault();
			turn(r, 1);
		} else if (r.zoomed && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) {
			event.preventDefault();
			panBy(r, 0, event.key === 'ArrowDown' ? 140 : -140);
		}
		return;
	}

	if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
		// Arrows read the paper in reading order, the way the finger does.
		event.preventDefault();
		step(r, event.key === 'ArrowDown' ? 1 : -1, 'y');
		return;
	}

	const dirs: Record<string, [number, number]> = {
		ArrowLeft: [-1, 0],
		ArrowRight: [1, 0]
	};
	const dir = dirs[event.key];
	if (!dir) return;
	event.preventDefault();
	// In the newspaper, left and right always turn; a zoomed page is
	// explored with the wheel and the drag, not the keys.
	if (r.stop === 'shelf') {
		const next = stepTarget(r.desk.groups.length, r.desk.groupBoxes, r.gi, dir[0], dir[1]);
		if (next === null) {
			r.flash(dir[0] > 0 ? 'End of this edition' : 'Beginning of this edition');
			return;
		}
		jumpTo(r, r.spreadKeys(next)[0]);
		return;
	}
	step(r, dir[0] > 0 ? 1 : -1, 'x');
}


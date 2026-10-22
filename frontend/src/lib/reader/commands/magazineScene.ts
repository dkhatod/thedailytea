/** Gallery navigation is a scene change, not a leaf full of live miniatures. */
import { tick } from 'svelte';
import { MOTION, MOVE_EASE, ZOOM_EASE } from '../motion';
import { FLIP_DURATION_MS } from '../flip';
import type { Direction } from '../gestures';
import type { ReaderState } from '../state.svelte';

/**
 * Gecko re-rasterises scaled page content on every animated frame, so the
 * paper cannot zoom smoothly there. Chromium and WebKit can.
 */
export function cutScaledMotion(): boolean {
	return (
		typeof CSS !== 'undefined' &&
		// Only Gecko recognises this property, so a Firefox-based browser answers
		// for itself and no user-agent string is parsed.
		CSS.supports('-moz-appearance', 'none')
	);
}

function canScene(): boolean {
	return typeof document !== 'undefined' && typeof document.startViewTransition === 'function';
}

/**
 * A gallery rung change as frozen snapshots. Every sheet is named, so Gecko
 * captures each page where it is and morphs it into its gallery slot — the
 * Chrome move, on images, with no scaled page ever re-rasterised. The beat
 * comes from the caller; reduced motion keeps the dissolve only.
 */
export function changeGalleryScene(r: ReaderState, update: () => void, duration: number) {
	r.settleScene();
	r.endZoomSession();
	r.cancel('animation');
	r.cancel('glide');
	r.animating = false;
	r.glide = false;
	r.clearPull();
	if (!canScene()) {
		update();
		return;
	}

	const root = document.documentElement;
	// Name miniature pages only for this scene, never inside a hinged cover.
	if (r.mode === 'magazine' && r.cover) root.dataset.vtCoverZoom = '';
	root.style.setProperty('--vt-duration', `${duration}ms`);
	root.style.setProperty('--vt-ease', ZOOM_EASE);
	root.style.setProperty('--vt-fade', `${MOTION.fade}ms`);
	if (r.reduced) root.dataset.vtReduce = '';

	let committed = false;
	const commit = () => {
		if (committed) return;
		committed = true;
		update();
	};
	const transition = document.startViewTransition(async () => {
		commit();
		await tick();
	});
	const cleanup = () => {
		// Both cancellation and natural completion release the owned contract.
		// A stale completion must never clear a newer scene's settings.
		if (r.scene?.transition !== transition) return;
		r.scene = null;
		root.style.removeProperty('--vt-duration');
		root.style.removeProperty('--vt-ease');
		root.style.removeProperty('--vt-fade');
		delete root.dataset.vtReduce;
		delete root.dataset.vtCoverZoom;
	};
	r.scene = { transition, commit, cleanup };
	void transition.finished.finally(cleanup).catch(() => {});
}

type PaperRect = Pick<DOMRect, 'left' | 'top' | 'width' | 'height'>;

type PaperAnimation = {
	animate: HTMLElement['animate'];
	position: (rect: PaperRect, offset: number, easing?: string) => Keyframe;
};

// Two halves of the ordinary leaf's quadratic turn (flipEased), split at
// its fastest point. Restarting a full ease on each face stalls at the spine.
const TURN_IN = 'cubic-bezier(.333333,0,.666667,.333333)';
const TURN_OUT = 'cubic-bezier(.333333,.666667,.666667,1)';

/** Two explicit beats on captured images, not a live book or a camera tween. */
function closeCover(
	{ animate, position }: PaperAnimation, source: PaperRect, destination: PaperRect, duration: number,
	finished: boolean, narrow: boolean, viewportWidth: number
) {
	const timing = { duration, easing: 'linear', fill: 'both' as const };
	const settle = 'cubic-bezier(.22,.8,.24,1)';

	// DOMRect stores its dimensions in prototype getters, so spreading it
	// drops top/width/height and makes the middle geometry frames invalid.
	const closed = { top: source.top, width: source.width, height: source.height,
		left: source.left + (finished || narrow ? 0 : source.width) };
	const geometry = finished
		// The finished book exits over its first 55% (594 ms of 1080) while
		// the cover starts centering at 45% (565 ms of 1080), instead of the
		// book exiting over 61% and the cover holding to 60%.
		? [position(closed, 0), position(closed, 0.45), position(destination, 1)]
		: [position(source, 0), position(source, 0.32), position(closed, 0.321),
			position(closed, 0.64), position(closed, 0.72, settle), position(destination, 1)];
	animate(geometry, { ...timing, pseudoElement: '::view-transition-group(magazine-leaf)' });
	if (finished) {
		// One frozen spread slides aside above the cover it uncovers. Moving
		// the stage instead would drag a rectangle of desk along with the book.
		const away = Math.max(viewportWidth, source.width * 3);
		animate([
			{ offset: 0, opacity: 1, transform: 'translate(0, 0) rotate(0deg)', easing: 'cubic-bezier(.38,0,.55,1)' },
			{ offset: 0.55, opacity: 1, transform: `translate(${away}px, 32px) rotate(7deg)` },
			{ offset: 1, opacity: 0, transform: `translate(${away}px, 32px) rotate(7deg)` }
		], { ...timing, pseudoElement: '::view-transition-old(magazine-finished)' });
		animate([{ opacity: 1 }, { opacity: 1 }], { ...timing, pseudoElement: '::view-transition-new(magazine-leaf)' });
	} else {
		animate([position(closed, 0), position(closed, 1)],
			{ ...timing, pseudoElement: '::view-transition-group(magazine-under)' });
		// Both opaque faces meet at one spine. Only the invisible edge-on
		// handoff changes the group's side; the under-page never drifts.
		animate([
			{ offset: 0, opacity: 1, transform: 'perspective(9000px) rotateY(0deg)', easing: TURN_IN },
			{ offset: 0.319, opacity: 1, transform: 'perspective(9000px) rotateY(90deg)' },
			{ offset: 0.32, opacity: 0, transform: 'perspective(9000px) rotateY(90deg)' },
			{ offset: 1, opacity: 0, transform: 'perspective(9000px) rotateY(90deg)' }
		].map(frame => ({ ...frame, transformOrigin: narrow ? 'left center' : 'right center' })),
		{ ...timing, pseudoElement: '::view-transition-old(magazine-leaf)' });
		animate([
			{ offset: 0, opacity: 0, transform: 'perspective(9000px) rotateY(-90deg)' },
			{ offset: 0.32, opacity: 0, transform: 'perspective(9000px) rotateY(-90deg)' },
			{ offset: 0.321, opacity: 1, transform: 'perspective(9000px) rotateY(-90deg)', easing: TURN_OUT },
			{ offset: 0.64, opacity: 1, transform: 'perspective(9000px) rotateY(0deg)' },
			{ offset: 1, opacity: 1, transform: 'perspective(9000px) rotateY(0deg)' }
		].map(frame => ({ ...frame, transformOrigin: 'left center' })),
		{ ...timing, pseudoElement: '::view-transition-new(magazine-leaf)' });
	}
	for (const name of ['magazine', 'magazine-under']) {
		animate(finished
			? [{ opacity: 1 }, { offset: 0.55, opacity: 1 }, { opacity: 0 }]
			: [{ opacity: 1 }, { offset: 0.64, opacity: 1 }, { offset: 0.641, opacity: 0 }, { opacity: 0 }],
			{ ...timing, pseudoElement: `::view-transition-old(${name})` });
		animate([{ opacity: 1 }, { opacity: 1 }],
			{ ...timing, pseudoElement: `::view-transition-new(${name})` });
	}
}

/** Align the closed book first, then open around a stationary spine. */
function openCover(
	{ animate, position }: PaperAnimation, source: PaperRect, destination: PaperRect,
	duration: number, dir: Direction, narrow: boolean
) {
	const timing = { duration, easing: 'linear', fill: 'both' as const };
	const closed = { top: destination.top, width: destination.width, height: destination.height,
		left: destination.left + (narrow ? 0 : dir * destination.width) };
	animate([
		position(source, 0, ZOOM_EASE), position(closed, 0.24),
		position(closed, 0.62), position(destination, 0.621), position(destination, 1)
	], { ...timing, pseudoElement: '::view-transition-group(magazine-leaf)' });
	// The under-page rides beneath the cover until the fold starts. From
	// then on, its edge and both turning faces share exactly the same hinge.
	animate([position(source, 0, ZOOM_EASE), position(closed, 0.24), position(closed, 1)],
		{ ...timing, pseudoElement: '::view-transition-group(magazine-under)' });
	const angle = dir > 0 ? -90 : 90;
	const rotate = (degrees: number) => `perspective(9000px) rotateY(${degrees}deg)`;
	animate([
		{ offset: 0, opacity: 1, transform: rotate(0) },
		{ offset: 0.24, opacity: 1, transform: rotate(0), easing: TURN_IN },
		{ offset: 0.619, opacity: 1, transform: rotate(angle) },
		{ offset: 0.62, opacity: 0, transform: rotate(angle) },
		{ offset: 1, opacity: 0, transform: rotate(angle) }
	].map(frame => ({ ...frame, transformOrigin: narrow || dir > 0 ? 'left center' : 'right center' })),
	{ ...timing, pseudoElement: '::view-transition-old(magazine-leaf)' });
	animate([
		{ offset: 0, opacity: 0, transform: rotate(-angle) },
		{ offset: 0.62, opacity: 0, transform: rotate(-angle) },
		{ offset: 0.621, opacity: 1, transform: rotate(-angle), easing: TURN_OUT },
		{ offset: 1, opacity: 1, transform: rotate(0) }
	].map(frame => ({ ...frame, transformOrigin: narrow || dir < 0 ? 'left center' : 'right center' })),
	{ ...timing, pseudoElement: '::view-transition-new(magazine-leaf)' });
	for (const name of ['magazine', 'magazine-under']) {
		animate([{ opacity: 0 }, { opacity: 0 }],
			{ ...timing, pseudoElement: `::view-transition-old(${name})` });
		animate([{ opacity: 1 }, { opacity: 1 }],
			{ ...timing, pseudoElement: `::view-transition-new(${name})` });
	}
}

export function changeMagazineScene(r: ReaderState, update: () => void, dir: Direction = -1) {
	r.settleScene();
	r.endZoomSession();
	r.cancel('animation');
	r.cancel('glide');
	r.animating = false;
	r.glide = false;
	r.clearPull();
	if (r.reduced || !canScene()) {
		update();
		return;
	}
	const root = document.documentElement;
	const animations: Animation[] = [];
	const animate: HTMLElement['animate'] = (frames, options) => {
		const animation = root.animate(frames, options);
		animations.push(animation);
		return animation;
	};
	const paper: PaperAnimation = {
		animate,
		position: (rect, offset, easing = 'linear') => ({
			offset, easing,
			transform: `translate(${rect.left}px, ${rect.top}px) scale(${rect.width / r.pageSize.w}, ${rect.height / r.pageSize.h})`
		})
	};
	// Fixed-size images move only through compositor transforms. Animating
	// the group dimensions puts every centering frame back through layout.
	root.style.setProperty('--vt-paper-width', `${r.pageSize.w}px`);
	root.style.setProperty('--vt-paper-height', `${r.pageSize.h}px`);
	const closing = !r.cover;
	const finished = closing && dir > 0;
	const duration = closing ? (finished ? MOTION.coverFinish : MOTION.coverClose) : FLIP_DURATION_MS;
	const source = r.host?.querySelector<HTMLElement>(
		`.magazine-book > .book-page.${closing && !r.narrow && dir < 0 ? 'left' : 'right'}`
	)?.getBoundingClientRect();
	// Only paper gets a snapshot name; neither the desk nor the toolbar moves.
	root.dataset.vtMagazine = `${closing ? 'close' : 'open'}-${dir > 0 ? 'forward' : 'back'}`;
	root.style.setProperty('--vt-duration', `${duration}ms`);
	root.style.setProperty('--vt-ease', MOVE_EASE);

	// skipTransition still runs its update callback. Commit once, including
	// when new input arrives before the browser has captured the old scene.
	let committed = false;
	const commit = () => {
		if (committed) return;
		committed = true;
		update();
	};
	const transition = document.startViewTransition(async () => {
		commit();
		await tick();
	});
	const cleanup = () => {
		// Filled WAAPI effects outlive their pseudo-elements. Release only
		// this scene's effects, or they reattach and corrupt the next turn.
		for (const animation of animations) animation.cancel();
		animations.length = 0;
		if (r.scene?.transition !== transition) return;
		r.scene = null;
		delete root.dataset.vtMagazine;
		root.style.removeProperty('--vt-paper-width');
		root.style.removeProperty('--vt-paper-height');
		root.style.removeProperty('--vt-duration');
		root.style.removeProperty('--vt-ease');
	};
	r.scene = { transition, commit, cleanup };
	void transition.ready.then(() => {
		if (r.scene?.transition !== transition || r.reduced) {
			transition.skipTransition();
			return;
		}
		const destination = r.host?.querySelector<HTMLElement>(
			`.magazine-book > .book-page.${!closing && !r.narrow && dir > 0 ? 'left' : 'right'}`
		)?.getBoundingClientRect();
		if (closing && source && destination) {
			closeCover(paper, source, destination, duration, finished, r.narrow, r.viewport.w);
			return;
		}
		if (source && destination) openCover(paper, source, destination, duration, dir, r.narrow);
	}).catch(() => {
		// A background tab or an interrupted capture can skip the animation;
		// its update still runs, so navigation does not depend on a snapshot.
	});
	void transition.finished.finally(cleanup).catch(() => {});
}

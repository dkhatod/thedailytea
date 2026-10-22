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

/** Two explicit beats on captured images, not a live book or a camera tween. */
function closeCover(
	root: HTMLElement, source: PaperRect, destination: PaperRect, duration: number,
	finished: boolean, narrow: boolean, viewportWidth: number
) {
	const timing = { duration, easing: 'linear', fill: 'both' as const };
	const settle = 'cubic-bezier(.22,.8,.24,1)';
	const fold = 'cubic-bezier(.32,0,.22,1)';
	const position = (rect: PaperRect, offset: number, easing = 'linear') => ({
		offset, easing, width: `${rect.width}px`, height: `${rect.height}px`,
		transform: `translate(${rect.left}px, ${rect.top}px)`
	});
	const closed = { ...source, left: source.left + (finished || narrow ? 0 : source.width) };
	const geometry = finished
		? [position(closed, 0), position(closed, 0.60, settle), position(destination, 1)]
		: [position(source, 0), position(source, 0.32), position(closed, 0.321),
			position(closed, 0.64), position(closed, 0.72, settle), position(destination, 1)];
	root.animate(geometry, { ...timing, pseudoElement: '::view-transition-group(magazine-leaf)' });
	if (finished) {
		// One frozen spread slides aside above the cover it uncovers. Moving
		// the stage instead would drag a rectangle of desk along with the book.
		const away = Math.max(viewportWidth, source.width * 3);
		root.animate([
			{ offset: 0, opacity: 1, transform: 'translate(0, 0) rotate(0deg)', easing: 'cubic-bezier(.38,0,.55,1)' },
			{ offset: 0.61, opacity: 1, transform: `translate(${away}px, 32px) rotate(7deg)` },
			{ offset: 1, opacity: 0, transform: `translate(${away}px, 32px) rotate(7deg)` }
		], { ...timing, pseudoElement: '::view-transition-old(magazine-finished)' });
		root.animate([{ opacity: 1 }, { opacity: 1 }], { ...timing, pseudoElement: '::view-transition-new(magazine-leaf)' });
	} else {
		// At the invisible edge-on instant, the group changes sides of the
		// spine. It stays there until the cover is fully flat before centering.
		root.animate([
			{ offset: 0, opacity: 1, transform: 'perspective(1800px) rotateY(0deg)', easing: fold },
			{ offset: 0.32, opacity: 0, transform: 'perspective(1800px) rotateY(90deg)' },
			{ offset: 1, opacity: 0, transform: 'perspective(1800px) rotateY(90deg)' }
		].map(frame => ({ ...frame, transformOrigin: 'right center' })),
		{ ...timing, pseudoElement: '::view-transition-old(magazine-leaf)' });
		root.animate([
			{ offset: 0, opacity: 0, transform: 'perspective(1800px) rotateY(-90deg)' },
			{ offset: 0.32, opacity: 0, transform: 'perspective(1800px) rotateY(-90deg)' },
			{ offset: 0.321, opacity: 1, transform: 'perspective(1800px) rotateY(-90deg)', easing: fold },
			{ offset: 0.64, opacity: 1, transform: 'perspective(1800px) rotateY(0deg)' },
			{ offset: 1, opacity: 1, transform: 'perspective(1800px) rotateY(0deg)' }
		].map(frame => ({ ...frame, transformOrigin: 'left center' })),
		{ ...timing, pseudoElement: '::view-transition-new(magazine-leaf)' });
	}
	for (const name of ['magazine', 'magazine-under']) {
		root.animate([{ opacity: 1 }, { offset: 0.64, opacity: 0 }, { opacity: 0 }],
			{ ...timing, pseudoElement: `::view-transition-old(${name})` });
		root.animate([{ opacity: 1 }, { opacity: 1 }],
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
	const closing = !r.cover;
	const finished = closing && dir > 0;
	const duration = closing ? (finished ? MOTION.coverFinish : MOTION.coverClose) : FLIP_DURATION_MS;
	const source = r.host?.querySelector<HTMLElement>(
		`.magazine-book > .book-page.${!r.narrow && dir < 0 ? 'left' : 'right'}`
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
		if (r.scene?.transition !== transition) return;
		r.scene = null;
		delete root.dataset.vtMagazine;
		root.style.removeProperty('--vt-duration');
		root.style.removeProperty('--vt-ease');
	};
	r.scene = { transition, commit, cleanup };
	void transition.ready.then(() => {
		if (r.scene?.transition !== transition || r.reduced) {
			transition.skipTransition();
			return;
		}
		const destination = r.host?.querySelector<HTMLElement>('.magazine-book > .book-page.right')?.getBoundingClientRect();
		if (closing && source && destination) {
			closeCover(root, source, destination, duration, finished, r.narrow, r.viewport.w);
			return;
		}
		const timing = { duration, easing: MOVE_EASE, fill: 'both' as const };
		const angle = dir > 0 ? -90 : 90;
		// Two sides of one hinge. At the edge-on midpoint the frozen old
		// face hands over to the new one; neither back face can flash through.
		root.animate([
			{ offset: 0, opacity: 1, transform: 'perspective(1800px) rotateY(0deg)', filter: 'brightness(1)' },
			{ offset: 0.5, opacity: 0, transform: `perspective(1800px) rotateY(${angle}deg)`, filter: 'brightness(0.72)' },
			{ offset: 1, opacity: 0, transform: `perspective(1800px) rotateY(${angle}deg)`, filter: 'brightness(0.72)' }
		].map(frame => ({ ...frame, transformOrigin: dir > 0 ? 'left center' : 'right center' })),
		{ ...timing, pseudoElement: '::view-transition-old(magazine-leaf)' });
		root.animate([
			{ offset: 0, opacity: 0, transform: `perspective(1800px) rotateY(${-angle}deg)`, filter: 'brightness(0.72)' },
			{ offset: 0.5, opacity: 0, transform: `perspective(1800px) rotateY(${-angle}deg)`, filter: 'brightness(0.72)' },
			{ offset: 0.501, opacity: 1, transform: `perspective(1800px) rotateY(${-angle}deg)`, filter: 'brightness(0.72)' },
			{ offset: 1, opacity: 1, transform: 'perspective(1800px) rotateY(0deg)', filter: 'brightness(1)' }
		].map(frame => ({ ...frame, transformOrigin: dir > 0 ? 'right center' : 'left center' })),
		{ ...timing, pseudoElement: '::view-transition-new(magazine-leaf)' });
		for (const name of ['magazine', 'magazine-under']) {
			root.animate([{ opacity: 1 }, { opacity: 0 }], {
				...timing, pseudoElement: `::view-transition-old(${name})`
			});
			root.animate([{ opacity: 0 }, { opacity: 1 }], {
				...timing, pseudoElement: `::view-transition-new(${name})`
			});
		}
	}).catch(() => {
		// A background tab or an interrupted capture can skip the animation;
		// its update still runs, so navigation does not depend on a snapshot.
	});
	void transition.finished.finally(cleanup).catch(() => {});
}

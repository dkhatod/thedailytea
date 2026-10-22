/** Gallery navigation is a scene change, not a leaf full of live miniatures. */
import { tick } from 'svelte';
import { MOTION, MOVE_EASE, ZOOM_EASE } from '../motion';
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
	};
	r.scene = { transition, commit, cleanup };
	void transition.finished.finally(cleanup).catch(() => {});
}

export function changeMagazineScene(r: ReaderState, update: () => void) {
	r.settleScene();
	r.endZoomSession();
	r.cancel('animation');
	r.animating = false;
	r.clearPull();
	if (r.reduced || !canScene()) {
		update();
		return;
	}
	// The magazine scene reveals its destination at once (the stage snapshot
	// covers it); the CSS keys that on this attribute so the gallery does not.
	document.documentElement.dataset.vtMagazine = '';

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
		delete document.documentElement.dataset.vtMagazine;
	};
	r.scene = { transition, commit, cleanup };
	void transition.ready.then(() => {
		if (r.scene?.transition !== transition || r.reduced) {
			transition.skipTransition();
			return;
		}
		const root = document.documentElement;
		const timing = { duration: MOTION.slide, easing: MOVE_EASE };
		// Only frozen, flat snapshots move. The toolbar is outside this named
		// snapshot and the actual gallery is rendered once, at its final size.
		root.animate([
			{ opacity: 1, transform: 'scale(1)' },
			{ opacity: 0, transform: 'scale(0.97)' }
		], { ...timing, pseudoElement: '::view-transition-old(magazine)' });
		root.animate([
			{ opacity: 0, transform: 'scale(1.025)' },
			{ opacity: 1, transform: 'scale(1)' }
		], { ...timing, pseudoElement: '::view-transition-new(magazine)' });
	}).catch(() => {
		// A background tab or an interrupted capture can skip the animation;
		// its update still runs, so navigation does not depend on a snapshot.
	});
	void transition.finished.finally(cleanup).catch(() => {});
}

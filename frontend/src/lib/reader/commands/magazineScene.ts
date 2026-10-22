/** Gallery navigation is a scene change, not a leaf full of live miniatures. */
import { tick } from 'svelte';
import { MOTION, MOVE_EASE } from '../motion';
import type { ReaderState } from '../state.svelte';

export function changeMagazineScene(r: ReaderState, update: () => void) {
	r.settleScene();
	r.endZoomSession();
	r.cancel('animation');
	r.animating = false;
	r.clearPull();
	if (r.reduced || typeof document.startViewTransition !== 'function') {
		update();
		return;
	}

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
	r.scene = { transition, commit };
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
	void transition.finished.finally(() => {
		if (r.scene?.transition === transition) r.scene = null;
	}).catch(() => {});
}

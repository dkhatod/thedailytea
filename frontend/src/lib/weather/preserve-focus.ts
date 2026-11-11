import { tick } from 'svelte';

export function createFocusPreserver(
	isMounted: () => boolean,
	getPanel: () => HTMLElement | undefined,
	target: () => HTMLElement | undefined
) {
	return () => {
		if (!isMounted()) return;
		const active = document.activeElement;
		if (!active || !getPanel()?.contains(active)) return;
		// Only repair focus lost by this update, never move focus from a surviving
		// control or from another part of the page during background work.
		void tick().then(() => {
			if (!isMounted() || active.isConnected || document.activeElement !== document.body) return;
			target()?.focus({ preventScroll: true });
		});
	};
}

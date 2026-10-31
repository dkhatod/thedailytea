/**
 * Warming the next route, so a switch between the paper and the notebook does not
 * pay for the route's code and its `load` at click time.
 *
 * Hover already preloads (`data-sveltekit-preload-data` in `app.html`), but hover
 * never happens on touch, and a reader who moves straight from an article to the
 * notebook never pointed at the link at all. So the page that is almost certainly
 * the next stop asks for it in idle time instead: the click finds code and data
 * already in place, and the navigation paints from memory.
 *
 * One place owns this. Callers pass a href, never a loader: `preloadData` runs the
 * target route's own `load` through SvelteKit's cache, so there is no second copy
 * of the data to keep in step, and a failed preload costs nothing — the click
 * simply loads as it always did.
 */
import { preloadData } from '$app/navigation';

/** Server render has no window; nothing to warm there. */
const inBrowser = typeof window !== 'undefined';

/** Ask for `href` shortly after mount. Safe to call on every mount.
 *
 * No memo of its own: a preload is spent by the navigation that uses it, and the
 * same route is warm-worthy again on the next visit. SvelteKit already dedupes a
 * call that is in flight and reuses data whose route version has not changed, so
 * repeating the call costs nothing. */
export function warmRoute(href: string | null | undefined): void {
	if (!inBrowser || !href) return;
	const run = () => {
		// A redirect or an unreachable API is not this call's problem: navigating
		// will report it in the place the reader can act on.
		void preloadData(href).catch(() => undefined);
	};
	// A short delay, not an idle callback: a writer can land on the notebook and go
	// straight back, and an idle window may not open before that click. 250 ms is
	// after the page's own first paint and well before a person reacts.
	setTimeout(run, 250);
}

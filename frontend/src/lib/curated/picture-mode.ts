/**
 * How a picture is drawn: through the same-origin proxy, or from the url the plan states.
 *
 * The reader is a signed-in surface, so its pictures go through `/api/pictures/…` (ADR-0090 §4).
 * The review station is a dev-only surface with **no reader session**, so a proxied url is a 401
 * and an empty box: it states `raw` once, above the pages, and every picture inside draws the
 * url the plan holds. Context rather than a prop, because the mode belongs to the surface that
 * mounts the pages, not to each page.
 */
import { getContext, setContext } from 'svelte';

export type PictureMode = 'proxy' | 'raw';

const KEY = Symbol('curated-pictures');

/** Draw every picture below from the url the plan states. For a surface with no session. */
export function useRawPictures(): void {
	setContext<PictureMode>(KEY, 'raw');
}

/** The mode the nearest surface asked for; the reader's proxy unless a station said otherwise. */
export function pictureMode(): PictureMode {
	return getContext<PictureMode>(KEY) ?? 'proxy';
}

/**
 * Where a picture primitive draws from (ADR-0090 §4-5).
 *
 * One of the reader's own items is drawn through the same-origin picture route, at twice the box
 * the composer measured (a retina lead is 710 px for a 352 px box; the server snaps that to one of
 * three widths). Furniture art names no item, so it keeps its raw url: only a reader's own
 * pictures are proxied.
 */
import type { PictureMode } from './picture-mode';
import type { Primitive } from './page-plan';

const RETINA = 2;

export function pictureSrc(primitive: Primitive, mode: PictureMode = 'proxy'): string | null {
	const raw = primitive.src ?? null;
	if (!raw) return null;
	// A surface with no reader session (the review station) draws the url as it stands: a proxy
	// url there is a 401 and an empty box.
	if (mode === 'raw') return raw;
	// A furniture picture (cover list, notice still, pairing still) names the item whose picture
	// it prints; a story's own picture names itself (ADR-0090 §5).
	const owner = primitive.picture_item_id ?? primitive.item_id;
	if (!owner) return raw;
	const width = Math.max(1, Math.round((primitive.w_px ?? 0) * RETINA));
	const item = encodeURIComponent(owner);
	return `/api/pictures/${item}/${width}?url=${encodeURIComponent(raw)}`;
}

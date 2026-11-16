/**
 * Where a picture primitive draws from (ADR-0090 §4-5).
 *
 * One of the reader's own items is drawn through the same-origin picture route, at twice the box
 * the composer measured (a retina lead is 710 px for a 352 px box; the server snaps that to one of
 * three widths). Furniture art names no item, so it keeps its raw url: only a reader's own
 * pictures are proxied.
 */
import type { Primitive } from './page-plan';

const RETINA = 2;

export function pictureSrc(primitive: Primitive): string | null {
	const raw = primitive.src ?? null;
	if (!raw) return null;
	if (!primitive.item_id) return raw;
	const width = Math.max(1, Math.round((primitive.w_px ?? 0) * RETINA));
	const item = encodeURIComponent(primitive.item_id);
	return `/api/pictures/${item}/${width}?url=${encodeURIComponent(raw)}`;
}

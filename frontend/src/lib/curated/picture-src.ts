/**
 * Where a picture primitive draws from (ADR-0090 §4-5).
 *
 * One of the reader's own items is drawn through the same-origin picture route, at twice the box
 * the composer measured (a retina lead is 710 px for a 352 px box; the server snaps that to one of
 * three widths). Furniture art names no item, so it keeps its raw url: only a reader's own
 * pictures are proxied.
 */
import type { PictureMode } from './picture-mode';
import type { ReaderPrimitive } from './page-plan';

const RETINA = 2;

export function pictureSrc(primitive: ReaderPrimitive, mode: PictureMode = 'proxy'): string | null {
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
	const scale = primitive.picture_scale;
	const derived =
		scale?.px_source === 'enlarged' &&
		scale.enlarged_transform &&
		scale.artifact_digest
			? `&transform=${encodeURIComponent(scale.enlarged_transform)}&artifact=${encodeURIComponent(scale.artifact_digest)}`
			: '';
	const bound = primitive.picture_digest
		? `&digest=${encodeURIComponent(primitive.picture_digest)}`
		: '';
	return `/api/pictures/${item}/${width}?url=${encodeURIComponent(raw)}${derived}${bound}`;
}

export function storedPictureSrc(
	primitive: ReaderPrimitive,
	editionId: string | null | undefined,
	mode: PictureMode = 'proxy'
): string | null {
	const stated = primitive.picture_rendition;
	if (!stated || (stated.state !== 'stored' && stated.state !== 'missing')) return null;
	if (mode !== 'proxy' || !editionId || !/^[0-9a-f-]{36}$/i.test(editionId)) return null;
	if (stated.state !== 'stored' || !stated.digest || !/^[0-9a-f]{64}$/.test(stated.digest)) return null;
	return `/api/editions/${encodeURIComponent(editionId)}/pictures/${stated.digest}`;
}

export function maskSrc(primitive: ReaderPrimitive, mode: PictureMode = 'proxy'): string | null {
	const clip = primitive.clip;
	if (!clip) return null;
	if (clip.mask) return `data:image/png;base64,${clip.mask}`;
	return cutoutSrc(primitive, mode);
}

/**
 * Where a picture's matte cut-out is drawn from (ADR-0125).
 *
 * The plan states the derived store's own reference (`/cutouts/<digest>.webp`). In the reader that
 * reference goes through the same-origin cut-out route, scoped to the item whose picture it is: a
 * digest is a hash of public bytes, so the server — not the plan — decides whether this reader may
 * have the plate. An absolute `https://` cut-out is NOT proxied (a third host would learn the
 * reader's address and nothing proves the file is theirs), and a reference with no owning item is
 * not drawn: the picture prints uncut, which the critic and the colophon can state. The review
 * station keeps `raw` mode, where the reference is drawn as it stands — a diagnostic, not a reader
 * path.
 */
export function cutoutSrc(primitive: ReaderPrimitive, mode: PictureMode = 'proxy'): string | null {
	const raw = primitive.clip?.cutout_src ?? null;
	if (!raw) return null;
	if (mode === 'raw') return raw;
	if (!raw.startsWith('/cutouts/')) return null;
	const owner = primitive.picture_item_id ?? primitive.item_id;
	if (!owner) return null;
	return `/api/cutouts/${encodeURIComponent(owner)}?url=${encodeURIComponent(raw)}`;
}

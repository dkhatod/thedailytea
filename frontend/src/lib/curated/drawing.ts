/**
 * The drawing vocabulary, as the reader applies it (ADR-0122).
 *
 * Every primitive may state a drawing order, a transform, an alpha, a blend, a clip and a tone
 * filter. The values are the plan's own; this module turns them into CSS declarations and
 * nothing else — no measurement, no choice. A primitive that states none yields `{}`, which is
 * what keeps a plan composed before the vocabulary drawing byte-identically.
 */
import type { Clip, Filter, ReaderPrimitive, Transform } from './page-plan';
import type { PictureMode } from './picture-mode';
import { cutoutSrc } from './picture-src';

/** The id a page's `<defs>` uses for one treatment: content-addressed, so two share one. */
export function filterId(filter: Filter): string {
	const key = [filter.kind, filter.dark_hex, filter.light_hex, filter.ink_hex, filter.pitch_px, filter.angle_deg, filter.alpha]
		.map((one) => String(one ?? ''))
		.join('|');
	let hash = 0;
	for (let index = 0; index < key.length; index += 1) {
		hash = (hash * 31 + key.charCodeAt(index)) | 0;
	}
	return `curated-filter-${(hash >>> 0).toString(36)}`;
}

function transformStyle(transform: Transform): Record<string, string> {
	const turns: string[] = [];
	if (transform.skew_x_deg) turns.push(`skewX(${transform.skew_x_deg}deg)`);
	if (transform.skew_y_deg) turns.push(`skewY(${transform.skew_y_deg}deg)`);
	if (transform.rotate_deg) turns.push(`rotate(${transform.rotate_deg}deg)`);
	if (!turns.length) return {};
	return {
		transform: turns.join(' '),
		'transform-origin': `${transform.origin[0] * 100}% ${transform.origin[1] * 100}%`
	};
}

function clipStyle(
	clip: Clip,
	focal?: [number, number] | null,
	source?: string | null
): Record<string, string> {
	if (clip.shape) {
		const shape = clip.shape;
		if (shape.kind === 'circle') {
			return { 'clip-path': `circle(${shape.r}px at ${shape.cx}px ${shape.cy}px)` };
		}
		if (shape.kind === 'polygon') {
			const points = (shape.points ?? []).map((one) => `${one[0]}px ${one[1]}px`).join(', ');
			return { 'clip-path': `polygon(${points})` };
		}
		if (shape.kind === 'path' && shape.d) return { 'clip-path': `path("${shape.d}")` };
		return {};
	}
	// A mask or a cut-out is an alpha image drawn over the primitive's own box: the mask is
	// luminance-masked at its stated columns, the cut-out is a finished alpha (no fringe). A
	// cut-out's bytes come from the resolved reference (`cutoutSrc`: the reader's scoped route,
	// the station's raw one); a subject mask is inline data and needs no route.
	const drawn = source ?? (clip.mask ? `data:image/png;base64,${clip.mask}` : null);
	if (!drawn) return {};
	return {
		'-webkit-mask-image': `url(${JSON.stringify(drawn)})`,
		'mask-image': `url(${JSON.stringify(drawn)})`,
		'-webkit-mask-size': 'cover',
		'mask-size': 'cover',
		// A mask covers its box the way the image does, so a stated focal places both: a
		// centred mask over an `object-position: bottom` image cut the wrong figure (FD1b).
		'-webkit-mask-position': focal ? `${focal[0] * 100}% ${focal[1] * 100}%` : 'center',
		'mask-position': focal ? `${focal[0] * 100}% ${focal[1] * 100}%` : 'center',
		'-webkit-mask-repeat': 'no-repeat',
		'mask-repeat': 'no-repeat',
		'mask-mode': clip.cutout_src ? 'alpha' : 'luminance',
		'-webkit-mask-mode': clip.cutout_src ? 'alpha' : 'luminance',
	};
}

/** One CSS declaration list from the pairs a component states, skipping what it did not state. */
export function css(declarations: Record<string, string | number | null | undefined>): string {
	return Object.entries(declarations)
		.filter(([, value]) => value !== null && value !== undefined && value !== '')
		.map(([name, value]) => `${name}: ${value}`)
		.join('; ');
}

/** The CSS a primitive's stated drawing adds to its own root element. */
export function drawingStyle(primitive: ReaderPrimitive, mode?: PictureMode): string {
	const style: Record<string, string> = {};
	if (primitive.z !== null && primitive.z !== undefined) style['z-index'] = String(primitive.z);
	if (primitive.opacity !== null && primitive.opacity !== undefined) {
		style.opacity = String(primitive.opacity);
	}
	if (primitive.blend) style['mix-blend-mode'] = primitive.blend;
	if (primitive.transform) Object.assign(style, transformStyle(primitive.transform));
	if (primitive.clip) {
		// The mask's bytes come from the resolved reference: the reader's scoped route, or the
		// station's raw one (`cutoutSrc`). A cut-out whose reference resolves to nothing draws
		// NO mask, so the picture prints uncut rather than masked by a url nobody serves.
		Object.assign(style, clipStyle(primitive.clip, primitive.picture_focal, cutoutSrc(primitive, mode)));
	}
	if (primitive.filter) style.filter = `url(#${filterId(primitive.filter)})`;
	return css(style);
}

/** An outlined run draws its stroke in the stated tone and no fill at all. */
export function outlineStyle(
	primitive: ReaderPrimitive,
	colour: string
): Record<string, string> {
	if (!primitive.stroke_only) return {};
	return {
		'-webkit-text-fill-color': 'transparent',
		'-webkit-text-stroke': `${primitive.stroke_px ?? 0}px ${colour}`
	};
}

import { describe, expect, it } from 'vitest';
import { cutoutSrc, maskSrc, pictureSrc } from './picture-src';
import { drawingStyle } from './drawing';
import type { ReaderPrimitive } from './page-plan';

const DIGEST = 'c'.repeat(64);

function plate(overrides: Partial<ReaderPrimitive> = {}): ReaderPrimitive {
	return {
		type: 'picture',
		x_px: 74,
		y_px: 107,
		w_px: 460,
		h_px: 579,
		role: 'picture',
		picture_item_id: '02b3fa69-2865-4d97-9974-8191544045ba',
		src: 'https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195516.jpg',
		clip: { cutout_src: `/cutouts/${DIGEST}.webp`, cutout_model: 'isnet-anime', holds_px: 460 },
		...overrides
	} as ReaderPrimitive;
}

describe("a cut-out is drawn through the reader’s own scoped route (ADR-0125)", () => {
	it('a store reference goes through /api/cutouts for the item that owns the picture', () => {
		expect(cutoutSrc(plate())).toBe(
			`/api/cutouts/02b3fa69-2865-4d97-9974-8191544045ba?url=${encodeURIComponent(
				`/cutouts/${DIGEST}.webp`
			)}`
		);
	});

	it('a station in raw mode draws the reference as the plan states it', () => {
		expect(cutoutSrc(plate(), 'raw')).toBe(`/cutouts/${DIGEST}.webp`);
	});

	it('an absolute cut-out is not proxied: a third host learns nothing about the reader', () => {
		const absolute = plate({
			clip: { cutout_src: 'https://example.test/cut.png', cutout_model: 'x', holds_px: 900 }
		} as Partial<ReaderPrimitive>);
		expect(cutoutSrc(absolute)).toBeNull();
		expect(cutoutSrc(absolute, 'raw')).toBe('https://example.test/cut.png');
	});

	it("a cut-out no item owns is not drawn: the picture prints uncut", () => {
		const ownerless = plate({ picture_item_id: null, item_id: null } as Partial<ReaderPrimitive>);
		expect(cutoutSrc(ownerless)).toBeNull();
	});

	it('the mask a picture draws is the resolved cut-out reference', () => {
		const raw = drawingStyle(plate(), 'raw');
		expect(raw).toContain(`mask-image: url("/cutouts/${DIGEST}.webp")`);
		const proxied = drawingStyle(plate());
		expect(proxied).toContain('/api/cutouts/02b3fa69-2865-4d97-9974-8191544045ba?url=');
	});

	it('a picture with no clip has no cut-out, and a picture keeps its own src route', () => {
		expect(cutoutSrc(plate({ clip: null } as Partial<ReaderPrimitive>))).toBeNull();
		expect(pictureSrc(plate())).toMatch(/^\/api\/pictures\//);
	});

	it('the mask source is the inline mask or the resolved cut-out route', () => {
		const masked = plate({
			clip: {
				mask: 'bWFzaw==',
				mask_columns: 32,
				mask_model: 'subject.mask.u2netp',
				holds_px: 256
			}
		} as Partial<ReaderPrimitive>);
		expect(maskSrc(masked)).toBe('data:image/png;base64,bWFzaw==');
		expect(maskSrc(plate())).toContain('/api/cutouts/');
		expect(maskSrc(plate({ clip: null } as Partial<ReaderPrimitive>))).toBeNull();
	});

	it('a failed mask load draws no mask and leaves the picture uncut', () => {
		expect(drawingStyle(plate(), 'proxy')).toContain('mask-image');
		const failed = drawingStyle(plate(), 'proxy', { maskUnavailable: true });
		expect(failed).not.toContain('mask-image');
		const shape = { kind: 'circle', cx: 5, cy: 5, r: 2 } as const;
		const shaped = plate({ clip: { shape } } as Partial<ReaderPrimitive>);
		expect(drawingStyle(shaped, 'proxy', { maskUnavailable: true })).toContain('clip-path');
	});

	it('a plan-stated enlargement carries its transform and artifact digest to the proxy', () => {
		const enlarged = plate({
			picture_scale: {
				basis: 'css_px',
				fit: 'cover',
				native_px: [1840, 2608],
				factor: 0.5,
				px_source: 'enlarged',
				enlarged_from: [460, 652],
				enlarged_model: 'realesr-general-x4v3',
				enlarged_sharpness: 0.41,
				enlarged_transform: 'enlarge-v3',
				source_digest: DIGEST,
				artifact_digest: DIGEST
			}
		} as Partial<ReaderPrimitive>);
		const src = pictureSrc(enlarged);
		expect(src).toContain('transform=enlarge-v3');
		expect(src).toContain(`artifact=${DIGEST}`);
		expect(pictureSrc(plate())).not.toContain('transform=');
		expect(pictureSrc(plate())).not.toContain('artifact=');
		const incomplete = plate({
			picture_scale: {
				basis: 'css_px',
				fit: 'cover',
				native_px: [1840, 2608],
				factor: 0.5,
				px_source: 'enlarged',
				enlarged_transform: 'enlarge-v3',
				artifact_digest: null
			}
		} as Partial<ReaderPrimitive>);
		expect(pictureSrc(incomplete)).not.toContain('transform=');
		expect(pictureSrc(incomplete)).not.toContain('artifact=');
	});

	it('a frozen picture digest travels with the proxied source request and is absent when unstated', () => {
		const frozen = pictureSrc(plate({ picture_digest: DIGEST } as Partial<ReaderPrimitive>));
		expect(frozen).toContain(`&digest=${DIGEST}`);
		expect(pictureSrc(plate({ picture_digest: null } as Partial<ReaderPrimitive>))).not.toContain('digest=');
		expect(pictureSrc(plate({ picture_digest: DIGEST } as Partial<ReaderPrimitive>), 'raw')).toBe(
			'https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195516.jpg'
		);
	});

	it('a source picture takes a stated duotone or one-colour filter and draws it', () => {
		for (const one of [
			{ kind: 'duotone' as const, dark_hex: '#111111', light_hex: '#eeeeee' },
			{ kind: 'one_colour' as const, ink_hex: '#663311' }
		]) {
			const style = drawingStyle(plate({ filter: one } as Partial<ReaderPrimitive>), 'proxy');
			expect(style).toContain('filter: url(#curated-filter-');
		}
	});

	it('a derived enlargement and a frozen digest both travel on one picture request', () => {
		const both = plate({
			picture_digest: DIGEST,
			picture_scale: {
				basis: 'css_px',
				fit: 'cover',
				native_px: [1840, 2608],
				factor: 0.5,
				px_source: 'enlarged',
				enlarged_transform: 'enlarge-v3',
				artifact_digest: DIGEST
			}
		} as Partial<ReaderPrimitive>);
		const src = pictureSrc(both);
		expect(src).toContain('transform=enlarge-v3');
		expect(src).toContain(`artifact=${DIGEST}`);
		expect(src).toContain(`digest=${DIGEST}`);
	});
});

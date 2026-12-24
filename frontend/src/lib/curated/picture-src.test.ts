import { describe, expect, it } from 'vitest';
import { cutoutSrc, pictureSrc } from './picture-src';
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

	it('a cut-out that failed to load draws no mask and leaves the picture uncut', () => {
		expect(drawingStyle(plate(), 'proxy')).toContain('mask-image');
		const failed = drawingStyle(plate(), 'proxy', { maskUnavailable: true });
		expect(failed).not.toContain('mask-image');
		expect(drawingStyle({ ...plate(), clip: { shape: { kind: 'circle', cx: 5, cy: 5, r: 2 } } } as ReaderPrimitive, 'proxy', { maskUnavailable: true })).toContain('clip-path');
	});
});

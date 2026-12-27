import { describe, expect, it } from 'vitest';
import { storedPictureSrc } from './picture-src';
import type { ReaderPrimitive } from './page-plan';

const EDITION = '00000000-0000-4000-8000-000000000123';
const DIGEST = 'c'.repeat(64);

function plate(picture_rendition: ReaderPrimitive['picture_rendition']): ReaderPrimitive {
	return {
		type: 'picture',
		x_px: 0,
		y_px: 0,
		w_px: 300,
		h_px: 200,
		role: 'picture',
		src: 'https://example.test/photo.jpg',
		picture_item_id: 'item-1',
		picture_rendition
	} as ReaderPrimitive;
}

const stored = {
	w_px: 640,
	h_px: 480,
	box_px: [300, 200] as [number, number],
	state: 'stored' as const,
	digest: DIGEST,
	source_digest: DIGEST,
	transform: 'rendition-v1' as const,
	media_type: 'image/webp' as const,
	stored_px: [960, 720] as [number, number]
};

describe('an edition-bound picture draws only its stored rendition route', () => {
	it('builds the edition-scoped route from the stated digest and edition', () => {
		expect(storedPictureSrc(plate(stored), EDITION)).toBe(
			`/api/editions/${EDITION}/pictures/${DIGEST}`
		);
		expect(storedPictureSrc(plate(stored), EDITION)).not.toContain('/api/pictures/');
	});

	it('draws no stored image when the plan states it missing or the edition is absent', () => {
		const missing = { ...stored, state: 'missing' as const, digest: null, stored_px: null };
		expect(storedPictureSrc(plate(missing), EDITION)).toBeNull();
		expect(storedPictureSrc(plate(stored), null)).toBeNull();
		expect(storedPictureSrc(plate(stored), EDITION, 'raw')).toBeNull();
		expect(storedPictureSrc(plate(null), EDITION)).toBeNull();
	});

	it('refuses a malformed digest or edition instead of building a route', () => {
		for (const bad of [
			{ ...stored, digest: 'not-a-digest' },
			{ ...stored, digest: '../secret' }
		]) {
			expect(storedPictureSrc(plate(bad), EDITION)).toBeNull();
		}
		expect(storedPictureSrc(plate(stored), '../other')).toBeNull();
	});
});

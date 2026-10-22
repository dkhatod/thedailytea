import { describe, expect, it } from 'vitest';
import { PLACED } from '../../server/fixtures';
import { ReaderState } from '../state.svelte';
import { onGallery, zoomAround } from './navigate';
import { openAtDefault } from './camera';
import type { EditionPageData } from '../../layout/types';

const DATA: EditionPageData = {
	slug: 'placed',
	edition: PLACED,
	previous: null,
	next: null,
	editions: [],
	hasMore: false
} as EditionPageData;

function reader() {
	const state = new ReaderState(DATA, null);
	state.load({ matches: false }, 1440);
	return state;
}

/**
 * The Firefox finding: a pinch that changes rung must not animate the camera
 * or the desk. The scaled pages re-rasterise every frame there, which reads as
 * jitter. A discrete move (the toolbar button) keeps its glide.
 */
describe('a pinch across the gallery rung', () => {
	it('opens the gallery without a camera or desk animation', () => {
		const r = reader();
		openAtDefault(r);
		expect(r.zoomed).toBe(false);
		expect(r.gallery).toBe(false);
		zoomAround(r, 0.8, r.viewport.w / 2, r.viewport.h / 2);
		expect(r.gallery).toBe(true);
		expect(r.animating).toBe(false);
		expect(r.glide).toBe(false);
	});

	it('returns from the gallery without one too', () => {
		const r = reader();
		onGallery(r);
		expect(r.gallery).toBe(true);
		// The button's own glide has had its moment; a pinch starts clean.
		r.stopMotion();
		r.animating = false;
		r.glide = false;
		// A pointer away from any sheet's contact-sheet slot. The node test has
		// no document, so the hit test is the one piece supplied by hand.
		r.pageAt = () => null;
		zoomAround(r, 1.2, 0, 0);
		expect(r.gallery).toBe(false);
		expect(r.animating).toBe(false);
		expect(r.glide).toBe(false);
	});

	it('leaves the toolbar button its glide', () => {
		const r = reader();
		onGallery(r);
		expect(r.gallery).toBe(true);
		expect(r.animating).toBe(true);
		expect(r.glide).toBe(true);
	});
});

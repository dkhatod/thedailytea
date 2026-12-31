import { describe, expect, it, vi } from 'vitest';
import { PLACED, PLACED_PLAN } from '../../server/fixtures';
import { ReaderState } from '../state.svelte';
import { cancelPreview, goShelf, onGallery, previewLeaf, returnFromGallery, zoom, zoomAround } from './navigate';
import { cutScaledMotion } from './magazineScene';
import { land, openAtDefault, panBy } from './camera';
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
 * A pinch across the gallery rung rides the zoom beat on every engine; the
 * reader chose the animated move, including on Gecko. `instant` remains the
 * one-frame fallback for an engine that cannot afford it (RULE-009).
 */
describe('leaf preview state', () => {
	it('requires animation timing only for a turning or retracting leaf', () => {
		type LeafMotion = NonNullable<ReaderState['leafMotion']>;
		if (false) {
			const leaf = null as unknown as NonNullable<ReaderState['flip']>;
			// @ts-expect-error A turning leaf must own its timing.
			const missingTiming: LeafMotion = { phase: 'turn', leaf };
			// @ts-expect-error A preview must not carry turn timing.
			const previewWithTiming: LeafMotion = { phase: 'drag', leaf, startedAt: 0, fromP: 0 };
			void [missingTiming, previewWithTiming];
		}
		// The block above is the type-level proof; the runtime assertion records
		// the same contract: a preview motion holds no timing of its own.
		const preview: LeafMotion = { phase: 'drag', leaf: null as never };
		expect('startedAt' in preview).toBe(false);
	});

	it('cancels its pending animation frame when the reader is torn down', () => {
		const requestFrame = vi.fn(() => 42);
		const cancelFrame = vi.fn();
		vi.stubGlobal('requestAnimationFrame', requestFrame);
		vi.stubGlobal('cancelAnimationFrame', cancelFrame);
		try {
			const r = reader();
			r.settings = r.settingsForMode('magazine');
			r.stop = 'group';
			r.cover = false;
			previewLeaf(r, 1, 0.25, 'drag');
			cancelPreview(r);
			expect(requestFrame).toHaveBeenCalledOnce();
			r.stopMotion();
			expect(cancelFrame).toHaveBeenCalledWith(42);
		} finally {
			vi.unstubAllGlobals();
		}
	});

	it('keeps pointer input and the preview leaf active together', () => {
		const r = reader();
		r.settings = r.settingsForMode('magazine');
		r.stop = 'group';
		r.cover = false;
		r.drag = { x: 0, y: 0, id: 1, moved: true, cam: { ...r.cam }, grid: null };
		previewLeaf(r, 1, 0.25, 'drag');
		expect(r.drag).not.toBeNull();
		expect(r.leafMotion?.phase).toBe('drag');
		expect(r.flip?.p).toBe(0.25);
		expect(r.flipPreview).toBe('drag');
	});
});

describe('a pinch across the gallery rung', () => {
	it('opens the gallery with the camera and desk animation', () => {
		const r = reader();
		openAtDefault(r);
		expect(r.zoomed).toBe(false);
		expect(r.gallery).toBe(false);
		zoomAround(r, 0.8, r.viewport.w / 2, r.viewport.h / 2);
		expect(r.gallery).toBe(true);
		expect(r.animating).toBe(true);
		expect(r.glide).toBe(true);
	});

	it('returns from the gallery with the same animation', () => {
		const r = reader();
		onGallery(r);
		expect(r.gallery).toBe(true);
		r.stopMotion();
		r.animating = false;
		r.glide = false;
		// A pointer away from any sheet's contact-sheet slot. The node test has
		// no document, so the hit test is the one piece supplied by hand.
		r.pageAt = () => null;
		zoomAround(r, 1.2, 0, 0);
		expect(r.gallery).toBe(false);
		expect(r.animating).toBe(true);
		expect(r.glide).toBe(true);
	});

	it('can still change rung in one frame when asked', () => {
		const r = reader();
		goShelf(r, true);
		expect(r.gallery).toBe(true);
		expect(r.animating).toBe(false);
		expect(r.glide).toBe(false);

		r.stopMotion();
		returnFromGallery(r, true);
		expect(r.gallery).toBe(false);
		expect(r.animating).toBe(false);
		expect(r.glide).toBe(false);
	});
});

describe('the shelf fit when the plan grows under it', () => {
	it('refits the open gallery as pages arrive', () => {
		const r = new ReaderState(
			{ ...DATA, edition: { ...PLACED, pagePlan: PLACED_PLAN } } as EditionPageData,
			null
		);
		r.load({ matches: false }, 1440);
		goShelf(r, true);
		r.interacted = true;
		r.stopMotion();
		const before = r.cam.s;
		const pages = Array.from({ length: 29 }, (_, i) => ({
			...PLACED_PLAN.pages[i % PLACED_PLAN.pages.length],
			n: i + 1
		}));
		r.source.edition.pagePlan = { ...PLACED_PLAN, page_count: 29, pages };
		land(r, true, 1, true);
		expect(r.frameCurrent().s).toBeLessThan(before);
		expect(r.cam).toEqual(r.frameCurrent());
	});
});

describe('the gallery pinch key boundary', () => {
	const pageHit = (sheetKey: string | null, pageNumber: string) => {
		const wrapper = sheetKey
			? { getAttribute: (name: string) => (name === 'data-sheet' ? sheetKey : null) }
			: null;
		const page: Element = {
			getAttribute: (name: string) => (name === 'data-page' ? pageNumber : null),
			closest: (selector: string) =>
				selector === '[data-sheet], [data-page]'
					? page
					: selector === '[data-sheet]'
						? wrapper
						: selector === '[data-page]'
							? page
							: null
		} as unknown as Element;
		return { target: page };
	};

	it('opens the curated sheet key under the pointer from the gallery', () => {
		const { target } = pageHit('P1', '1');
		vi.stubGlobal('document', { elementFromPoint: () => target });
		try {
			const r = new ReaderState(
				{ ...DATA, edition: { ...PLACED, pagePlan: PLACED_PLAN } } as EditionPageData,
				null
			);
			r.load({ matches: false }, 1440);
			r.viewport = { w: 1440, h: 900 };
			r.host = { getBoundingClientRect: () => ({ left: 0, top: 0 }) } as unknown as HTMLDivElement;
			goShelf(r, true);
			expect(r.gallery).toBe(true);
			expect(r.pageAt(10, 10)).toBe('P1');
			zoomAround(r, 1.2, 10, 10);
			expect(r.gallery).toBe(false);
			expect(r.activeKeys).toContain('P1');
		} finally {
			vi.unstubAllGlobals();
		}
	});

	it('keeps the bare data-page key when no sheet wrapper names the camera key', () => {
		const { target } = pageHit(null, 'A1');
		vi.stubGlobal('document', { elementFromPoint: () => target });
		try {
			const r = reader();
			r.viewport = { w: 1440, h: 900 };
			r.host = { getBoundingClientRect: () => ({ left: 0, top: 0 }) } as unknown as HTMLDivElement;
			expect(r.pageAt(10, 10)).toBe('A1');
		} finally {
			vi.unstubAllGlobals();
		}
	});
});

describe('the Gecko path', () => {
	it('detects Gecko by capability, not user-agent', () => {
		const original = Object.getOwnPropertyDescriptor(globalThis, 'CSS');
		const stub = (supports: (p: string) => boolean) =>
			Object.defineProperty(globalThis, 'CSS', { value: { supports }, configurable: true });
		try {
			// Chromium and WebKit reject the property.
			stub(() => false);
			expect(cutScaledMotion()).toBe(false);
			stub((property) => property === '-moz-appearance');
			expect(cutScaledMotion()).toBe(true);
		} finally {
			if (original) Object.defineProperty(globalThis, 'CSS', original);
			else Reflect.deleteProperty(globalThis, 'CSS');
		}
	});

	it('cuts in one frame where the View Transition API is missing', () => {
		const original = Object.getOwnPropertyDescriptor(globalThis, 'CSS');
		try {
			Object.defineProperty(globalThis, 'CSS', { value: { supports: () => true }, configurable: true });
			const r = reader();
			openAtDefault(r);
			zoomAround(r, 0.8, r.viewport.w / 2, r.viewport.h / 2);
			expect(r.gallery).toBe(true);
			expect(r.animating).toBe(false);
			expect(r.glide).toBe(false);
		} finally {
			if (original) Object.defineProperty(globalThis, 'CSS', original);
			else Reflect.deleteProperty(globalThis, 'CSS');
		}
	});
});

describe('the zoom ladder keeps the current page in frame', () => {
	const tallPlan = {
		...PLACED_PLAN,
		edition_id: 'placed',
		frame_id: 'a4',
		page_count: 12,
		pages: Array.from({ length: 12 }, (_, index) => ({ ...PLACED_PLAN.pages[0], n: index + 1 }))
	};

	function tallReader() {
		const state = new ReaderState(
			{ ...DATA, edition: { ...PLACED, pagePlan: tallPlan } } as EditionPageData,
			null
		);
		state.load({ matches: false }, 794);
		state.settings = { ...state.settingsForMode('newspaper'), motion: 'reduce' };
		state.viewport = { w: 794, h: 1038 };
		state.stop = 'group';
		state.cover = false;
		state.gi = 10;
		openAtDefault(state);
		return state;
	}

	function pageRect(state: ReaderState) {
		const sheet = state.desk.sheets[state.gi];
		const top = state.cam.y + sheet.y * state.cam.s;
		const left = state.cam.x + sheet.x * state.cam.s;
		return {
			top,
			bottom: top + sheet.h * state.cam.s,
			left,
			right: left + sheet.w * state.cam.s
		};
	}

	function expectInFrame(state: ReaderState) {
		const rect = pageRect(state);
		expect(rect.bottom).toBeGreaterThan(0);
		expect(rect.top).toBeLessThan(state.viewport.h);
		expect(rect.right).toBeGreaterThan(0);
		expect(rect.left).toBeLessThan(state.viewport.w);
		expect(rect.top).toBeLessThanOrEqual(state.viewport.h / 2);
		expect(rect.bottom).toBeGreaterThanOrEqual(state.viewport.h / 2);
	}

	it('keeps the active page visible at max zoom and through zoom-out to fit and overview', () => {
		const state = tallReader();
		expectInFrame(state);
		for (let step = 0; step < 4; step += 1) {
			zoom(state, 1);
			expectInFrame(state);
		}
		panBy(state, 0, 1200);
		expectInFrame(state);
		zoom(state, 1);
		expect(Math.round((state.cam.s / state.fitCam.s) * 100)).toBe(240);
		expectInFrame(state);
		for (let step = 0; step < 4; step += 1) {
			zoom(state, -1);
			expect(state.zoomed).toBe(true);
			expectInFrame(state);
		}
		zoom(state, -1);
		expect(state.zoomed).toBe(false);
		expectInFrame(state);
		zoom(state, -1);
		expect(state.gallery).toBe(true);
	});

	it('preserves relative zoom when landing a frame at a ratio', () => {
		const state = tallReader();
		land(state, false, 1, true, 2);
		expect(state.cam.s).toBeCloseTo(state.frameCurrent().s * 2, 6);
		land(state, false, 1, true, 1);
		expect(state.cam.s).toBeCloseTo(state.frameCurrent().s, 6);
	});
});

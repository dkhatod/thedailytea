import { describe, expect, it } from 'vitest';
import { anchorZoom, clampZoom, fit, panBy, settle, stepFromDrag } from './camera';

const PAGE = { x: 0, y: 0, w: 700, h: 990 };
const VIEW = { w: 1440, h: 900 };
const PAD = { x: 60, y: 96 };

describe('fit', () => {
	it('shows the whole box inside the viewport with padding', () => {
		const cam = fit(PAGE, VIEW, PAD);
		expect(cam.s).toBeCloseTo((900 - 192) / 990, 5);
		expect(cam.s).toBeLessThan(1);
	});

	it('centres the box', () => {
		const cam = fit(PAGE, VIEW, PAD);
		expect(cam.x + (PAGE.w * cam.s) / 2).toBeCloseTo(VIEW.w / 2, 4);
		expect(cam.y + (PAGE.h * cam.s) / 2).toBeCloseTo(VIEW.h / 2, 4);
	});

	it('never magnifies past the ceiling', () => {
		const tiny = { x: 0, y: 0, w: 10, h: 10 };
		expect(fit(tiny, VIEW, PAD, 2.4).s).toBe(2.4);
	});
});

describe('zoom', () => {
	const fitCam = fit(PAGE, VIEW, PAD);

	it('zooms in and out around the anchor point', () => {
		const anchor = { x: 700, y: 500 };
		const zoomed = anchorZoom(fitCam, 2, anchor);
		const back = anchorZoom(zoomed, 0.5, anchor);
		expect(zoomed.s).toBeCloseTo(fitCam.s * 2, 6);
		expect(back.s).toBeCloseTo(fitCam.s, 6);
		expect(back.x).toBeCloseTo(fitCam.x, 4);
		expect(back.y).toBeCloseTo(fitCam.y, 4);
	});

	it('keeps the point under the finger still', () => {
		const anchor = { x: 500, y: 300 };
		const zoomed = anchorZoom(fitCam, 1.5, anchor);
		const worldX = (anchor.x - fitCam.x) / fitCam.s;
		const zoomedWorldX = (anchor.x - zoomed.x) / zoomed.s;
		expect(zoomedWorldX).toBeCloseTo(worldX, 6);
	});

	it('floors the zoom at the fit, so zooming out stops at the page', () => {
		const fitScale = fitCam.s;
		const out = anchorZoom(fitCam, 0.5, { x: 700, y: 450 });
		const clamped = clampZoom(out, fitScale);
		expect(clamped.s).toBeCloseTo(fitScale, 6);
	});

	it('caps the zoom so type cannot become unusable', () => {
		const far = clampZoom({ x: 0, y: 0, s: 99 }, 0.8, 4);
		expect(far.s).toBeCloseTo(3.2, 6);
	});

	it('does not touch a camera already between the limits', () => {
		const mid = { x: 10, y: 20, s: 1.2 };
		expect(clampZoom(mid, 0.8, 4)).toEqual(mid);
	});
});

describe('pan and settle', () => {
	it('pans one to one with the hand', () => {
		const cam = { x: 100, y: 50, s: 1 };
		expect(panBy(cam, 30, -20)).toEqual({ x: 130, y: 30, s: 1 });
	});

	it('settles back onto the fit when the zoom is under it', () => {
		const fitCam = fit(PAGE, VIEW, PAD);
		const under = { x: 0, y: 0, s: fitCam.s * 0.5 };
		expect(settle(under, fitCam)).toEqual(fitCam);
	});

	it('leaves a zoomed-in camera alone, because zoom is sticky', () => {
		const fitCam = fit(PAGE, VIEW, PAD);
		const zoomed = { x: 40, y: 60, s: fitCam.s * 2 };
		expect(settle(zoomed, fitCam)).toEqual(zoomed);
	});

	it('snaps a nudged zoom back to the fit within the tolerance', () => {
		const fitCam = fit(PAGE, VIEW, PAD);
		const nudged = { x: 5, y: 9, s: fitCam.s * 1.01 };
		expect(settle(nudged, fitCam)).toEqual(fitCam);
	});
});

describe('a drag', () => {
	it('moves one unit when the drag passes the threshold', () => {
		// The paper follows the hand: dragging left or up reveals what lies
		// beyond, so both move forward.
		expect(stepFromDrag(-80, 12, 52)).toEqual({ dx: 1, dy: 0 });
		expect(stepFromDrag(70, 10, 52)).toEqual({ dx: -1, dy: 0 });
		expect(stepFromDrag(10, 90, 52)).toEqual({ dx: 0, dy: -1 });
		expect(stepFromDrag(4, -90, 52)).toEqual({ dx: 0, dy: 1 });
	});

	it('moves nothing on a short drag', () => {
		expect(stepFromDrag(20, 20, 52)).toBeNull();
	});

	it('picks the dominant axis', () => {
		expect(stepFromDrag(-60, 58, 52)).toEqual({ dx: 1, dy: 0 });
	});
});

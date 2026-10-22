/**
 * Unit tests for the magazine leaf-turn engine — the pure frame-by-frame
 * part of a flip: what the leaf shows, where it lands, and the camera it
 * travels. The rAF loop that drives it stays in the component.
 */
import { describe, expect, it } from 'vitest';
import { deskLayout } from './desk';
import { flipEased, flipLanding, flipTarget, stepFlip, travelCameras, type Flip } from './flip';
import { frameCover, frameGroup, type ReaderGeom } from './readerModel';

const viewport = { w: 1440, h: 900 };
const PAGE = { w: 700, h: 990 };
const FIVE = ['A1', 'A2', 'B1', 'C1', 'D1'];

const geom: ReaderGeom = {
	pages: FIVE.map((key) => ({
		key,
		sectionKey: 'A',
		items: [],
		mastheadRows: 0,
		sectionStart: key === FIVE[0]
	})),
	desk: deskLayout(FIVE, PAGE, 2, { joinPairs: true }),
	viewport,
	mode: 'magazine',
	narrow: false,
	pageSize: PAGE
};
const cam = { x: 720, y: 450, s: 1 };

function pos(gi: number, cover: boolean) {
	return { gi, cover, stop: 'group' as const };
}

function leaf(over: Partial<Flip>): Flip {
	return {
		dir: 1,
		from: 0,
		to: 1,
		p: 0,
		front: 0,
		back: 1,
		underLeft: 0,
		underRight: 1,
		landed: false,
		book: { x: 0, y: 0, w: 200, h: 150 },
		camFrom: null,
		camTo: null,
		...over
	};
}

describe('flipTarget', () => {
	it('turns the right page forward from the first spread', () => {
		const turn = flipTarget(geom, pos(0, false), cam, 1);
		expect(turn.from).toBe(0);
		expect(turn.to).toBe(1);
		expect(turn.front).toBe(0); // the right page of spread 0
		expect(turn.back).toBe(1); // its back becomes the new left page
		expect(turn.underLeft).toBe('inside');
		expect(turn.underRight).toBe(2);
		expect(turn.camFrom ?? null).toBe(null);
		expect(turn.camTo ?? null).toBe(null);
	});

	it('turns the left page backward to the previous spread', () => {
		const turn = flipTarget(geom, pos(1, false), cam, -1);
		expect(turn.to).toBe(0);
		expect(turn.front).toBe(0); // the page that becomes the right page again
		expect(turn.back).toBe(1); // the turned page's front is revealed
		expect(turn.underRight).toBe(2);
	});

	it('closing forward past the last spread lands on the cover', () => {
		const turn = flipTarget(geom, pos(2, false), cam, 1);
		expect(turn.to).toBe(-1);
		expect(turn.back).toBe(null);
		expect(turn.underRight).toBe('cover');
	});

	it('closing backward from the first spread shows the cover on both faces', () => {
		const turn = flipTarget(geom, pos(0, false), cam, -1);
		expect(turn.to).toBe(-1);
		expect(turn.front).toBe('cover');
		expect(turn.back).toBe('cover');
	});

	it('turning back from the cover reopens at the last spread, camera traveling', () => {
		const turn = flipTarget(geom, pos(2, true), cam, -1);
		expect(turn.from).toBe(-1);
		expect(turn.to).toBe(2);
		expect(turn.underRight).toBe('cover');
		expect(turn.camFrom ?? null).toEqual(cam);
		expect(turn.camTo ?? null).toEqual(frameGroup(geom, 2));
	});

	it('closing onto the cover travels the camera to the cover frame', () => {
		const turn = flipTarget(geom, pos(2, false), cam, 1);
		expect(turn.camTo ?? null).toEqual(frameCover(geom));
	});
});

describe('stepFlip', () => {
	it('advances from the given starting point', () => {
		const step = stepFlip(leaf({ p: 0.5 }), 0.5, 0.5);
		expect(step.p).toBeCloseTo(0.5 + 0.5 * 0.5, 5);
	});

	it('forward: at the end the back becomes the new left page', () => {
		const step = stepFlip(leaf({ dir: 1, back: 1, underLeft: 0, underRight: 9 }), 0, 1);
		expect(step.underLeft).toBe(1);
		expect(step.underRight).toBe(9);
	});

	it('backward: at the end the front becomes the new right page', () => {
		const step = stepFlip(leaf({ dir: -1, front: 0, underLeft: 9, underRight: 1 }), 0, 1);
		expect(step.underRight).toBe(0);
		expect(step.underLeft).toBe(9);
	});

	it('keeps the resting pages unchanged until the leaf is fully flat', () => {
		for (const dir of [1, -1] as const) {
			const step = stepFlip(leaf({ dir, front: 2, back: 3, underLeft: 0, underRight: 1 }), 0, 0.9);
			expect(step.underLeft).toBe(0);
			expect(step.underRight).toBe(1);
			expect(step.landed).toBe(false);
		}
	});

	it('swaps the under pages only once', () => {
		const first = stepFlip(leaf({ dir: 1, back: 1, underLeft: 0, landed: true }), 0, 1);
		expect(first.underLeft).toBe(1);
		// The leaf now lies exactly on the page it landed on; another step keeps it there.
		const again = stepFlip(leaf({ dir: 1, back: 1, underLeft: 1, landed: true }), 0, 1);
		expect(again.underLeft).toBe(1);
	});
});

describe('flipEased', () => {
	it('is pinned at both ends', () => {
		expect(flipEased(0)).toBe(0);
		expect(flipEased(1)).toBe(1);
	});

	it('soft-starts below linear in the first third', () => {
		expect(flipEased(1 / 3)).toBeLessThan(1 / 3);
	});

	it('is symmetric about the midpoint', () => {
		expect(flipEased(0.25)).toBeCloseTo(1 - flipEased(0.75), 5);
	});
});

describe('flipLanding', () => {
	it('lands on the cover with the cover frame', () => {
		const landing = flipLanding(geom, -1);
		expect(landing.cover).toBe(true);
		expect(landing.gi).toBe(0);
		expect(landing.cam).toEqual(frameCover(geom));
	});

	it('lands on a spread with the group frame', () => {
		const landing = flipLanding(geom, 1);
		expect(landing.cover).toBe(false);
		expect(landing.gi).toBe(1);
		expect(landing.cam).toEqual(frameGroup(geom, 1));
	});
});

describe('travelCameras', () => {
	const from = { x: 720, y: 450, s: 1 };
	const to = { x: 700, y: 430, s: 1.2 };

	it('holds at the start and ends at the destination', () => {
		expect(travelCameras(viewport, from, to, 0)).toEqual(from);
		expect(travelCameras(viewport, from, to, 1)).toEqual(to);
	});

	it('zooms geometrically, not linearly', () => {
		const mid = travelCameras(viewport, { ...from }, { ...from, s: 2 }, 0.5);
		expect(mid.s).toBeCloseTo(Math.SQRT2, 5);
	});
});

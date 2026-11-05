import { describe, expect, it } from 'vitest';
import {
	BOT,
	CX,
	HW_BOT,
	HW_TOP,
	RIM,
	TEA,
	TOP_FILL,
	cupBody,
	cupHandle,
	cupRim,
	cupSides,
	halfW,
	pourStep,
	ribbon,
	roomAt,
	surfY,
	themeFor
} from './pour';

describe('themeFor', () => {
	it('maps minutes to the hour, with the boundary on the later hour', () => {
		expect(themeFor(0)).toBe('night');
		expect(themeFor(299)).toBe('night');
		expect(themeFor(300)).toBe('morning');
		expect(themeFor(599)).toBe('morning');
		expect(themeFor(600)).toBe('day');
		expect(themeFor(1019)).toBe('day');
		expect(themeFor(1020)).toBe('evening');
		expect(themeFor(1199)).toBe('evening');
		expect(themeFor(1200)).toBe('night');
	});
});

describe('roomAt', () => {
	it('returns the hour palette away from a cutover', () => {
		const room = roomAt(12 * 60);
		expect(room.desk).toBe('#E4DED0');
		expect(room.paper).toBe('#FFFFFF');
	});

	it('blends across a cutover: a 05:05 room is between night and morning', () => {
		const night = roomAt(2 * 60);
		const morning = roomAt(8 * 60);
		const blend = roomAt(5 * 60 + 5);
		// The desk colour is between the two hexes on the red channel.
		const red = (hex: string) => parseInt(hex.slice(1, 3), 16);
		const lo = Math.min(red(night.desk), red(morning.desk));
		const hi = Math.max(red(night.desk), red(morning.desk));
		expect(red(blend.desk)).toBeGreaterThan(lo);
		expect(red(blend.desk)).toBeLessThan(hi);
	});

	it('is exact at each end of a cutover', () => {
		expect(roomAt(4 * 60 + 50).desk).toBe(roomAt(2 * 60).desk);
		expect(roomAt(5 * 60 + 10).desk).toBe(roomAt(8 * 60).desk);
	});

	it('the paper never leaves the paper family', () => {
		for (const min of [0, 295, 305, 595, 605, 1015, 1025, 1195, 1205]) {
			const paper = roomAt(min).paper;
			// Every paper is a light cream: all channels above 220.
			[1, 3, 5].forEach((i) => expect(parseInt(paper.slice(i, i + 2), 16)).toBeGreaterThanOrEqual(220));
		}
	});
});

describe('pour geometry', () => {
	it('the surface rises from the floor to the first filled row', () => {
		// An empty cup sits its surface at the floor; a full one near the rim.
		expect(surfY(0)).toBe(BOT);
		expect(surfY(1)).toBe(TOP_FILL);
		// A full cup stops short of its rim, so the pour never looks spilled.
		expect(TOP_FILL).toBeGreaterThan(RIM);
		expect(TOP_FILL).toBeLessThan(BOT);
		expect(surfY(0.5)).toBeGreaterThan(surfY(1));
		expect(surfY(0.5)).toBeLessThan(surfY(0));
	});

	it('the cup tapers from rim to floor', () => {
		expect(halfW(RIM)).toBe(HW_TOP);
		expect(halfW(BOT)).toBe(HW_BOT);
		expect(halfW((RIM + BOT) / 2)).toBeCloseTo((HW_TOP + HW_BOT) / 2, 6);
	});

	it('a story pulse widens the stream at its head', () => {
		// The path opens with the stream's top-left point: a wider stream
		// starts further left.
		const topX = (d: string) => Number(d.slice(1, d.indexOf(',')));
		const calm = topX(ribbon(surfY(0.5), 1, 1, 0, 0).d);
		const pulsed = topX(ribbon(surfY(0.5), 1, 1, 1, 0).d);
		expect(pulsed).toBeLessThan(calm);
	});

	it('draws the cup from the same numbers the pour uses', () => {
		const body = cupBody();
		// The silhouette opens at the rim and closes on it, and stays inside the
		// cup's own bounds: no art drifting away from the maths.
		expect(body.startsWith(`M${CX - HW_TOP} ${RIM}`)).toBe(true);
		expect(body.endsWith('Z')).toBe(true);
		for (const n of body.match(/-?\d+(?:\.\d+)?/g) ?? []) {
			const v = Number(n);
			expect(v).toBeGreaterThanOrEqual(0);
			expect(v).toBeLessThanOrEqual(640);
		}
		expect(cupRim(false)).toContain('0 0 1');
		expect(cupRim(true)).toContain('0 0 0');
		expect(cupHandle()).toContain(`${CX + HW_TOP}`);
		// The stroked outline is the same silhouette, open at the mouth.
		expect(cupSides()).toBe(body.slice(0, -1));
	});

	it('the ribbon is deterministic: same inputs, same path', () => {
		expect(ribbon(surfY(0.5), 1.0, 1, 0).d).toBe(ribbon(surfY(0.5), 1.0, 1, 0).d);
	});
});

describe('pourStep', () => {
	it('eases toward the truth and never overfills', () => {
		let { level } = pourStep(0, 0.4, 1 / 60, 0);
		for (let i = 0; i < 600; i++) ({ level } = pourStep(level, 0.4, 1 / 60, 0));
		expect(level).toBeCloseTo(0.4, 5);
		expect(level).toBeLessThanOrEqual(0.4 + 1e-9);
	});

	it('a huge dt (a backgrounded tab) cannot jump the level', () => {
		const { level } = pourStep(0, 1, 120, 0);
		expect(level).toBeLessThan(0.9);
	});

	it('the pulse decays to zero', () => {
		let { pulse } = pourStep(0.5, 1, 1 / 60, 1);
		for (let i = 0; i < 300; i++) ({ pulse } = pourStep(0.5, 1, 1 / 60, pulse));
		expect(pulse).toBe(0);
	});
});

describe('TEA', () => {
	it('every hour has a light stop and a dark stop', () => {
		for (const [light, dark] of Object.values(TEA)) {
			expect(parseInt(light.slice(1, 3), 16)).toBeGreaterThan(parseInt(dark.slice(1, 3), 16));
		}
	});
});

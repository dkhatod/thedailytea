/**
 * Unit tests for the reader geometry model — pagination, framing, and the
 * cover-open hero: the pure math of flying the joined spread from a tapped
 * thumbnail to the fitted spread.
 */
import { describe, expect, it } from 'vitest';
import { deskLayout } from './desk';
import { coverHero, frameGroup, panRoom, spreadPages, type ReaderGeom } from './readerModel';

const viewport = { w: 1440, h: 900 };
const PAGE = { w: 700, h: 990 };
const FIVE = ['A1', 'A2', 'B1', 'C1', 'D1'];

function geom(over: Partial<ReaderGeom> = {}): ReaderGeom {
	return {
		pages: FIVE.map((key) => ({
			key,
			sectionKey: 'A',
			items: [],
			mastheadRows: 0,
			sectionStart: key === FIVE[0]
		})),
		// One row of spreads, like the reader's magazine desk: the book
		// assumes every spread sits at y 0.
		desk: deskLayout(FIVE, PAGE, 2, { columns: 5, gap: 0, joinPairs: true }),
		viewport,
		mode: 'magazine',
		narrow: false,
		pageSize: PAGE,
		...over
	};
}

describe('coverHero', () => {
	const landing = frameGroup(geom(), 1); // the fitted spread A2–B1

	it('maps the fitted spread box into stage coordinates', () => {
		const from = { x: 560, y: 200, w: 200, h: 280 };
		const hero = coverHero(geom(), 2, from, landing); // B1, right half
		const box = geom().desk.groupBoxes[1];
		expect(hero.rect).toEqual({
			x: landing.x + box.x * landing.s,
			y: landing.y + box.y * landing.s,
			w: box.w * landing.s,
			h: box.h * landing.s
		});
	});

	it('puts the tapped page on its half of the spread', () => {
		const from = { x: 560, y: 200, w: 200, h: 280 };
		// B1 is the right page of spread 1; A2 is the left.
		expect(coverHero(geom(), 2, from, landing).tapped).toBe('right');
		expect(coverHero(geom(), 1, from, landing).tapped).toBe('left');
	});

	it('maps the tapped half onto the thumbnail rect, transform-origin 0 0', () => {
		const from = { x: 560, y: 200, w: 200, h: 280 };
		const right = coverHero(geom(), 2, from, landing);
		const left = coverHero(geom(), 1, from, landing);
		// Scale: the thumbnail height onto the spread height.
		expect(right.k).toBeCloseTo(from.h / right.rect.h);
		// stage = rect + translate + k * local; the right half starts at rect.w/2.
		expect(right.dx).toBeCloseTo(from.x - right.rect.x - right.k * (right.rect.w / 2));
		expect(right.dy).toBeCloseTo(from.y - right.rect.y);
		expect(left.dx).toBeCloseTo(from.x - left.rect.x);
		expect(left.dy).toBeCloseTo(from.y - left.rect.y);
	});

	it('is a solo page on a one-page book', () => {
		const g = geom({ narrow: true });
		const solo = frameGroup(g, 1);
		const hero = coverHero(g, 2, { x: 100, y: 100, w: 120, h: 160 }, solo);
		expect(hero.tapped).toBe('solo');
		expect(hero.rect.w).toBeCloseTo(PAGE.w * solo.s);
		expect(hero.dx).toBeCloseTo(100 - hero.rect.x);
	});

	it('joins the two pages the tapped page belongs to', () => {
		const g = geom();
		// Tapping A2 or B1 both land on the same joined pair.
		const a2 = spreadPages(g, 1);
		const b1 = spreadPages(g, 1);
		expect(a2).toEqual(b1);
		const hero = coverHero(g, 1, { x: 0, y: 0, w: 1, h: 1 }, landing);
		expect(hero.rect.w).toBeCloseTo(PAGE.w * 2 * landing.s);
	});
});

describe('panRoom', () => {
	// 1600x1200 of content on a 1200x800 stage at scale 2: the camera rests
	// between x -424 (right edge at 1176) and x 24 (left edge at 24).
	const box = { x: 0, y: 0, w: 800, h: 600 };
	const stage = { w: 1200, h: 800 };

	it('a magnified spread pans while the revealing edge is off-frame', () => {
		const middle = { x: -200, y: 0, s: 2 };
		expect(panRoom(box, middle, stage, 'x', 1)).toBe(true);
		expect(panRoom(box, middle, stage, 'x', -1)).toBe(true);
	});

	it('runs out exactly where the clamp rests an edge', () => {
		const atRight = { x: 1200 - 24 - 1600, y: 0, s: 2 };
		expect(panRoom(box, atRight, stage, 'x', 1)).toBe(false);
		expect(panRoom(box, atRight, stage, 'x', -1)).toBe(true);
		const atLeft = { x: 24, y: 0, s: 2 };
		expect(panRoom(box, atLeft, stage, 'x', -1)).toBe(false);
		expect(panRoom(box, atLeft, stage, 'x', 1)).toBe(true);
	});

	it('content that fits the axis has no room to pan', () => {
		const small = { x: 0, y: 0, w: 400, h: 600 };
		const cam = { x: 0, y: 0, s: 2 };
		expect(panRoom(small, cam, stage, 'x', 1)).toBe(false);
		expect(panRoom(small, cam, stage, 'x', -1)).toBe(false);
	});
});

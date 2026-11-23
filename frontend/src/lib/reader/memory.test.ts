/**
 * The browser's measure of one visit (ADR-0096 amendment 1 §2, §12 phase 2).
 *
 * Four facts are pure functions of numbers and the reader's own model, so they are pinned
 * here and the components only call them: how far the piece was read, when a rising decile
 * earns a write, which items the page on screen carries, and when leaving counts as a pass.
 *
 * The two bounds that keep the writer cheap are the point of the file: a visit sends at most
 * `10 + 1` depth writes and one `seen` write per item, and a page shown for less than
 * `PAGE_DWELL_MS` names nothing.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { deskLayout } from './desk';
import {
	DEPTH_STEP_BP,
	PAGE_DWELL_MS,
	QUICK_LEAVE_MS,
	PageDwell,
	depthBp,
	nextDepthStep,
	quickLeave,
	seenItemIds
} from './memory';
import type { ReaderGeom } from './readerModel';
import type { PagePlan, Palette } from '../curated/page-plan';
import type { DrawnPage } from '../layout/page';

const PALETTE: Palette = {
	stock: '#ffffff',
	accent: '#111111',
	paper: '#ffffff',
	ink: '#111111',
	chalk: '#f4f4f4',
	soft: '#777777'
};

/** Four pages: P2 carries two items on itself and one on P3; P3 carries two of its own. */
const PLAN = {
	schema_version: '1',
	edition_id: 'e1',
	frame_id: 'a4',
	palette: PALETTE,
	pages: [
		{ n: 1, role: 'cover', slack_px: 0, primitives: [] },
		{ n: 2, role: 'body', slack_px: 0, primitives: [], refs: { i2a: 2, i2b: 2, i3a: 3 } },
		{ n: 3, role: 'body', slack_px: 0, primitives: [], refs: { i3a: 3, i3b: 3 } },
		{ n: 4, role: 'body', slack_px: 0, primitives: [] }
	]
} as PagePlan;

const PAGES: DrawnPage[] = PLAN.pages.map((page) => ({
	key: `P${page.n}`,
	sectionKey: '',
	items: [],
	mastheadRows: 0,
	sectionStart: false
}));

function geom(narrow: boolean): ReaderGeom {
	const pageSize = { w: 794, h: 1123 };
	return {
		pages: PAGES,
		desk: deskLayout(
			PAGES.map((page) => page.key),
			pageSize,
			narrow ? 1 : 2
		),
		viewport: { w: narrow ? 420 : 1440, h: 900 },
		mode: 'magazine',
		narrow,
		pageSize
	};
}

describe('how far the reader read', () => {
	it('is the share of the scrollable length in basis points, including the screen', () => {
		// 100 of 1000 px scrolled, with 500 px on screen: the reader has reached 60%.
		expect(depthBp(100, 500, 1000)).toBe(6000);
		expect(depthBp(0, 1000, 1000)).toBe(10000);
		expect(depthBp(500, 500, 1000)).toBe(10000);
	});

	it('never leaves 0…10000, and never divides by a zero height', () => {
		expect(depthBp(0, 0, 0)).toBe(0);
		expect(depthBp(-400, 500, 1000)).toBe(1000);
		expect(depthBp(5000, 500, 1000)).toBe(10000);
	});
});

describe('the depth write is sampled by the decile', () => {
	it('sends once per rising decile of the piece, never twice at the same one', () => {
		// The reader scrolls in small steps, as a wheel does: one send per decile crossed.
		let sent = 0;
		const sends: number[] = [];
		for (const depth of [300, 700, 1100, 1200, 1900, 2400, 3100, 4200, 5600, 6100, 7800, 9400, 9990]) {
			const step = nextDepthStep(depth, sent);
			if (step !== null) {
				sends.push(step);
				sent = step;
			}
		}
		expect(sends).toEqual([1100, 2400, 3100, 4200, 5600, 6100, 7800, 9400]);
	});

	it('refuses a fall, a repeat and a sub-decile rise', () => {
		expect(nextDepthStep(4000, 5000)).toBeNull();
		expect(nextDepthStep(5000, 5000)).toBeNull();
		expect(nextDepthStep(5900, 5000)).toBeNull();
		expect(nextDepthStep(6000, 5000)).toBe(6000);
		expect(DEPTH_STEP_BP).toBe(1000);
	});
});

describe('a page seen', () => {
	it('names the items of the page the phone shows', () => {
		// One page at a time on a phone: group 2 is P3.
		expect(seenItemIds(geom(true), 2, PLAN).sort()).toEqual(['i3a', 'i3b']);
	});

	it('names the items of both pages of the A4 spread', () => {
		// The spread after the cover carries P2 and P3.
		expect(seenItemIds(geom(false), 1, PLAN).sort()).toEqual(['i2a', 'i2b', 'i3a', 'i3b']);
	});

	it('names nothing for a page the plan holds no items on', () => {
		expect(seenItemIds(geom(true), 3, PLAN)).toEqual([]);
	});

	it('names nothing when the edition has no plan', () => {
		expect(seenItemIds(geom(true), 2, null)).toEqual([]);
	});
});

describe('the dwell timer', () => {
	afterEach(() => vi.useRealTimers());

	it('names the items of a page shown for three seconds', () => {
		vi.useFakeTimers();
		const seen: string[][] = [];
		const dwell = new PageDwell((items) => seen.push(items));

		dwell.watch(['i3a', 'i3b']);
		vi.advanceTimersByTime(PAGE_DWELL_MS);

		expect(seen).toEqual([['i3a', 'i3b']]);
	});

	it('names nothing when the reader turns the page before three seconds', () => {
		vi.useFakeTimers();
		const seen: string[][] = [];
		const dwell = new PageDwell((items) => seen.push(items));

		dwell.watch(['i3a', 'i3b']);
		vi.advanceTimersByTime(PAGE_DWELL_MS - 1);
		expect(seen).toEqual([]);

		// The turn restarts the dwell: the new page gets its own three seconds.
		dwell.watch(['i4a']);
		vi.advanceTimersByTime(PAGE_DWELL_MS - 1);
		expect(seen).toEqual([]);
		vi.advanceTimersByTime(1);
		expect(seen).toEqual([['i4a']]);
	});

	it('names nothing for a page with no items, and clears on leave', () => {
		vi.useFakeTimers();
		const seen: string[][] = [];
		const dwell = new PageDwell((items) => seen.push(items));

		dwell.watch([]);
		vi.advanceTimersByTime(PAGE_DWELL_MS * 2);
		expect(seen).toEqual([]);

		dwell.watch(['i3a']);
		dwell.clear();
		vi.advanceTimersByTime(PAGE_DWELL_MS * 2);
		expect(seen).toEqual([]);
	});
});

describe('a quick leave', () => {
	it('is a pass inside ten seconds, and a reading at ten seconds or more', () => {
		const openedAt = 1_000_000;
		expect(QUICK_LEAVE_MS).toBe(10_000);
		expect(quickLeave(openedAt, openedAt)).toBe(true);
		expect(quickLeave(openedAt, openedAt + QUICK_LEAVE_MS - 1)).toBe(true);
		expect(quickLeave(openedAt, openedAt + QUICK_LEAVE_MS)).toBe(false);
		expect(quickLeave(openedAt, openedAt + 60_000)).toBe(false);
	});
});

import { describe, expect, it } from 'vitest';
import { coverLayout } from './coverLayout';

// A4-ish frozen geometry, the fallback in Reader.svelte.
const W = 794;
const H = 1123;

describe('coverLayout', () => {
	it('gives a short paper one big column', () => {
		const layout = coverLayout(W, H, 1);
		expect(layout.scroll).toBe(false);
		expect(layout.columns).toBe(1);
		expect(layout.thumbW).toBeGreaterThan(500);
	});

	it('keeps comfortable margins while the paper fits', () => {
		const layout = coverLayout(W, H, 8);
		expect(layout.scroll).toBe(false);
		expect(layout.pad).toBe(38);
		expect(layout.gap).toBe(16);
		expect(layout.thumbW).toBeGreaterThanOrEqual(128);
	});

	it('adds columns before it drops below the readable minimum', () => {
		const short = coverLayout(W, H, 8);
		const long = coverLayout(W, H, 20);
		expect(long.columns).toBeGreaterThan(short.columns);
		expect(long.scroll).toBe(false);
	});

	it('fits a long paper with tight margins instead of scrolling', () => {
		const layout = coverLayout(W, H, 15);
		expect(layout.scroll).toBe(false);
		expect(layout.thumbW).toBeGreaterThanOrEqual(128);
	});

	it('scrolls when even tight margins cannot hold the paper', () => {
		const layout = coverLayout(W, H, 30);
		expect(layout.scroll).toBe(true);
		expect(layout.thumbW).toBeGreaterThan(128);
		expect(layout.rowH).toBeGreaterThan(layout.thumbW);
		expect(layout.rows).toBe(Math.ceil(30 / layout.columns));
	});

	it('fits every page in the grid: rows × columns >= pages', () => {
		for (const count of [1, 2, 5, 8, 12, 15, 20, 24, 30, 40]) {
			const layout = coverLayout(W, H, count);
			expect(layout.rows * layout.columns).toBeGreaterThanOrEqual(count);
		}
	});

	it('never shrinks thumbnails while the paper still fits', () => {
		let previous = Infinity;
		for (const count of [1, 8, 15, 20]) {
			const layout = coverLayout(W, H, count);
			expect(layout.scroll).toBe(false);
			expect(layout.thumbW).toBeLessThanOrEqual(previous + 1e-9);
			previous = layout.thumbW;
		}
	});

	it('gives the scroll fallback larger rows than the fitted grid had', () => {
		// Scrolling exists so rows can stay comfortable; a scrolling cover
		// never prints a smaller thumbnail than the fitted one it replaces.
		const fitted = coverLayout(W, H, 20);
		const scrolled = coverLayout(W, H, 30);
		expect(scrolled.scroll).toBe(true);
		expect(scrolled.thumbW).toBeGreaterThanOrEqual(fitted.thumbW);
	});

	it('holds the readable floor in fit mode', () => {
		for (const count of [8, 12, 15, 20, 24]) {
			const layout = coverLayout(W, H, count);
			if (!layout.scroll) expect(layout.thumbW).toBeGreaterThanOrEqual(128);
		}
	});

	it('a wider page fits the same paper more easily', () => {
		const narrow = coverLayout(794, 1123, 30);
		const wide = coverLayout(1400, 1123, 30);
		expect(narrow.scroll).toBe(true);
		expect(wide.scroll).toBe(false);
	});

	it('is stable for a zero-page edition', () => {
		const layout = coverLayout(W, H, 0);
		expect(layout.rows).toBe(1);
		expect(layout.scroll).toBe(false);
	});
});

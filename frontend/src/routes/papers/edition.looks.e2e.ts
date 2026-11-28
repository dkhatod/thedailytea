import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';

/**
 * The looks calibration (docs/looks-and-arrangement-design.md §14, T3).
 *
 * The composer reserves rows for a look; the page draws the text. Only a real
 * browser, with the real fonts, can say whether the drawn text fits the box
 * that was charged. A server-render test cannot: it never lays out type.
 *
 * The fixture is the solver's own output (`backend/tests/looks_fixture.py`), one
 * block per look, so these numbers are the ones a composed paper would get.
 */

// The page redirects to /login without a session cookie.
test.beforeEach(async ({ context }) => {
	await context.addCookies([
		{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }
	]);
});

test.describe('looks fit the rows the composer reserved', () => {
	test('every look prints inside its own billed rows', async ({ page }) => {
		await page.setViewportSize({ width: 1680, height: 1000 });
		await page.goto('/papers/looks/editions/1');
		await expect(page.locator('article[data-page]').first()).toBeVisible();
		// Placement re-runs after the web fonts land; measure only once it has.
		await page.evaluate(() => document.fonts.ready);
		await page.waitForTimeout(400);

		// A tile owns one cell; a stacked look owns one cell for the whole block,
		// because the composer charges its entries as a running total.
		const measured = await page
			.locator('[data-look]:not([data-look=""])')
			.evaluateAll((boxes) =>
				boxes.map((box) => {
					const rect = box.getBoundingClientRect();
					const children = [...box.children].map((child) => child.getBoundingClientRect());
					const drawnBottom = children.reduce(
						(bottom, child) => Math.max(bottom, child.bottom),
						rect.top
					);
					return {
						item: box.getAttribute('data-block') ?? box.getAttribute('data-item') ?? '',
						look: box.getAttribute('data-look') ?? '',
						// `clientHeight` is the grid track the composer's rows set;
						// `scrollHeight` is what the text actually used.
						reserved: box.clientHeight,
						used: Math.max(box.scrollHeight, drawnBottom - rect.top)
					};
				})
			);

		expect(measured.length).toBe(4 + 3);
		const looks = [...new Set(measured.map((one) => one.look))].sort();
		// The fixture carries one block of each; a look that stopped printing
		// fails here rather than passing an empty loop.
		expect(looks).toEqual(['agenda', 'line', 'row', 'tile']);

		for (const one of measured) {
			// One pixel of rounding between the composer's leading and the
			// browser's line box is not a page that overflows.
			expect(one.used, `${one.item} (${one.look}) drew ${one.used} in ${one.reserved}`)
				.toBeLessThanOrEqual(one.reserved + 1);
		}
	});

	test('a tile keeps the block aspect the composer froze', async ({ page }) => {
		await page.setViewportSize({ width: 1680, height: 1000 });
		await page.goto('/papers/looks/editions/1');
		await expect(page.locator('article[data-page]').first()).toBeVisible();
		await page.evaluate(() => document.fonts.ready);

		const ratios = await page
			.locator('[data-look="tile"] .look-tile > div')
			.evaluateAll((boxes) =>
				boxes.map((box) => {
					const rect = box.getBoundingClientRect();
					return rect.width / rect.height;
				})
			);
		expect(ratios.length).toBe(4);
		for (const ratio of ratios) expect(Math.abs(ratio - 16 / 9)).toBeLessThan(0.05);
	});

	test('an agenda prints its day headers once, where the composer charged them', async ({
		page
	}) => {
		await page.setViewportSize({ width: 1680, height: 1000 });
		await page.goto('/papers/looks/editions/1');
		await expect(page.locator('article[data-page]').first()).toBeVisible();

		const headers = await page
			.locator('[data-look="agenda"] .look-agenda > p:first-child')
			.allTextContents();
		const drawn = headers.filter((text) => text.trim().length > 0);
		expect(drawn).toEqual(['Sat 14 Nov', 'Sun 15 Nov']);
	});
});

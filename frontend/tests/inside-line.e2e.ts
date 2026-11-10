import { expect, test } from '@playwright/test';

/**
 * The index line is one row the composer charged (`INSIDE_ROWS`); the lead token
 * is the part it did not charge (T5c). When the section list plus the token does
 * not fit, the token yields — an entry clipped off the line is a section the
 * reader can no longer find (production-t5d, fourth defect).
 *
 * `wideline` (`lib/server/fixtures.ts`) is the columns edition with longer
 * section names: its entries alone fit the row, its entries plus the token do
 * not.
 */
test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4175' }]);
});

test('the index row never hides a section entry', async ({ page }) => {
	await page.goto('/papers/wideline/editions/8');
	const line = page.locator('.inside-line').first();
	await expect(line).toBeVisible();
	// The row fits the row it charged, whatever it decided to print.
	expect(await line.evaluate((element) => element.scrollHeight <= element.clientHeight)).toBe(true);
	// Every entry the edition holds is still on the line, by name.
	for (const name of ['Metropolitan Desk and the Morning Report', 'Culture, Books and the Long Read']) {
		await expect(line.getByText(name, { exact: false })).toBeVisible();
	}
	// The token is the part that gave way, and it gave way entirely.
	await expect(line.locator('[data-lead-token]')).toHaveCount(0);
});

test('the columns edition, which has room, still names the lead', async ({ page }) => {
	await page.goto('/papers/columns/editions/1');
	const line = page.locator('.inside-line').first();
	await expect(line.locator('[data-lead-token]')).toHaveCount(1);
	expect(await line.evaluate((element) => element.scrollHeight <= element.clientHeight)).toBe(true);
});

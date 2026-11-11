import { expect, test } from '@playwright/test';

/**
 * The index line is one row the composer charged (`INSIDE_ROWS`), and the reader
 * adds nothing to it and clips nothing off it. The lead token that T5c rendered
 * here is gone until the page-1 overhaul designs that fact properly
 * (production-t5e): a row the reader cannot measure must not hide a section
 * entry, because the entry is what the reader navigates by.
 *
 * `wideline` (`lib/server/fixtures.ts`) is the columns edition with the longer
 * section names — the row that used to need the rescue.
 */
test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4175' }]);
});

test('the index row never hides a section entry', async ({ page }) => {
	await page.goto('/papers/wideline/editions/8');
	const line = page.locator('.inside-line').first();
	await expect(line).toBeVisible();
	// Every entry the edition holds is on the line, by name.
	for (const name of ['Metropolitan Desk and the Morning Report', 'Culture, Books and the Long Read']) {
		await expect(line.getByText(name, { exact: false })).toBeVisible();
	}
	// The row clips nothing: a row that does not fit grows and the composer
	// hears about it, rather than hiding a section in silence.
	expect(await line.evaluate((element) => getComputedStyle(element).overflowY)).not.toBe('hidden');
	// And the reader draws no token the composer did not charge for.
	await expect(line.locator('[data-lead-token]')).toHaveCount(0);
});

test('the columns edition draws the same line, with no token', async ({ page }) => {
	await page.goto('/papers/columns/editions/1');
	const line = page.locator('.inside-line').first();
	await expect(line).toBeVisible();
	await expect(line.locator('[data-lead-token]')).toHaveCount(0);
});

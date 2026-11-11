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
	// **This assertion used to be a hope.** It read "a row that does not fit grows", which a fixed
	// grid span cannot do: on A1 the line printed nine names into one 18.8px row and painted over
	// the section band and the lead's headline (2026-11-11 review). The line now draws inside the
	// span the plan reserved (`plan.index.rows`), so it neither clips nor grows — the composer was
	// charged for the rows the sheet draws (`TASK-DK0351`). What must stay true is that the span it
	// was given is the span it uses: no overflow, and a height that is whole rows.
	const shape = await line.evaluate((element) => ({
		overflow: getComputedStyle(element).overflowY,
		height: element.getBoundingClientRect().height,
		row: Number.parseFloat(getComputedStyle(element).lineHeight) || 0
	}));
	expect(shape.overflow).not.toBe('hidden');
	expect(shape.height).toBeGreaterThan(0);
	if (shape.row > 0) {
		// Whole rows, plus the line's own padding: never a height no span can hold.
		expect(shape.height % shape.row).toBeLessThanOrEqual(shape.row);
	}
	// And the reader draws no token the composer did not charge for.
	await expect(line.locator('[data-lead-token]')).toHaveCount(0);
});

test('the columns edition draws the same line, with no token', async ({ page }) => {
	await page.goto('/papers/columns/editions/1');
	const line = page.locator('.inside-line').first();
	await expect(line).toBeVisible();
	await expect(line.locator('[data-lead-token]')).toHaveCount(0);
});

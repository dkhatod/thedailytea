import { expect, test } from '@playwright/test';

/**
 * The sign-in / sign-up tabs swap the form in place on the same page.
 * The DOM must survive the toggle (no navigation, no remount) and the URL
 * stays in sync for refresh and deep links.
 */
test('sign-up tab swaps the form in place on /login', async ({ page }) => {
	await page.goto('/login');
	await expect(page.getByText('Log In')).toBeVisible();

	// Mark a live node: a remount would replace it and lose the mark.
	await page.evaluate(() => {
		const el = document.querySelector<HTMLElement>('.auth-sheet');
		if (el) el.dataset.marked = '1';
	});

	await page.click('a[href="/register"]');

	await expect(page).toHaveURL(/\/register$/);
	await expect(page.getByText('New Reader')).toBeVisible();
	await expect(page.locator('select[name="timezone"]')).toBeVisible();
	expect(await page.evaluate(() => document.querySelector<HTMLElement>('.auth-sheet')?.dataset.marked)).toBe('1');
});

test('sign-in tab swaps the form back on /register', async ({ page }) => {
	await page.goto('/register');
	await expect(page.getByText('New Reader')).toBeVisible();

	await page.click('a[href="/login"]');

	await expect(page).toHaveURL(/\/login$/);
	await expect(page.getByText('Log In')).toBeVisible();
	await expect(page.locator('select[name="timezone"]')).toHaveCount(0);
});

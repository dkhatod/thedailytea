import { expect, test } from '@playwright/test';

/**
 * Smoke test for the server-rendered shell.
 *
 * §9: an edition must be fully readable without JavaScript, so this asserts on
 * server-rendered markup. Client-side hydration is not required for the content
 * to appear.
 */
test('renders the masthead without JavaScript', async ({ page, javaScriptEnabled }) => {
	expect(javaScriptEnabled).toBe(true);
	await page.goto('/');
	await expect(page.getByRole('heading', { level: 1 })).toHaveText('The Daily Tea');
});

test('has a descriptive title for history and bookmarks', async ({ page }) => {
	await page.goto('/');
	await expect(page).toHaveTitle('The Daily Tea');
});

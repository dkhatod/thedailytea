import { expect, test } from '@playwright/test';

/**
 * The root route only routes. The redirect is a server-side 303, so it does
 * not depend on JavaScript (§9).
 */
test('redirects to /login without a session cookie', async ({ page }) => {
	await page.goto('/');
	await expect(page).toHaveURL(/\/login$/);
});

test('redirects to /home with a session cookie @smoke', async ({ page, context, baseURL }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/');
	await expect(page).toHaveURL(/\/home$/);
});

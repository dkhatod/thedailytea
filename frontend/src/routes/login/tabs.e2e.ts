import { expect, test } from '@playwright/test';

for (const route of ['/login', '/register']) {
	for (const viewport of [{ width: 1280, height: 900 }, { width: 390, height: 844 }]) {
		test(`${route} keeps the card centered and light overlays out of flow at ${viewport.width}px`, async ({ page }) => {
			await page.setViewportSize(viewport);
			await page.goto(route);

			const card = page.locator('.auth-sheet[data-slot="0"] .card');
			await expect(card).toBeInViewport({ ratio: 1 });
			const box = await card.boundingBox();
			if (!box) throw new Error('Auth card has no layout box');
			expect(Math.abs(box.x + box.width / 2 - viewport.width / 2)).toBeLessThan(1);
			expect(Math.abs(box.y + box.height / 2 - viewport.height / 2)).toBeLessThan(1);
			await expect(page.getByRole('button', { name: /Settle in|Bind my copy/ })).toBeInViewport({ ratio: 1 });
			await page.getByRole('textbox', { name: 'Username', exact: true }).fill('ada');

			for (const [selector, blend] of [['.shade', 'multiply'], ['.glow', 'screen']]) {
				const canvas = page.locator(selector);
				await expect(canvas).toHaveCSS('position', 'fixed');
				await expect(canvas).toHaveCSS('pointer-events', 'none');
				await expect(canvas).toHaveCSS('mix-blend-mode', blend);
				expect(await canvas.boundingBox()).toEqual({ x: 0, y: 0, ...viewport });
			}
		});
	}
}

/**
 * The sign-in / sign-up tabs swap the form in place on the same page.
 * The DOM must survive the toggle (no navigation, no remount) and the URL
 * stays in sync for refresh and deep links.
 */
test('sign-up tab swaps the form in place on /login @smoke', async ({ page }) => {
	await page.goto('/login');
	await expect(page.getByText('Log In')).toBeVisible();

	// Mark a live node: a remount would replace it and lose the mark.
	await page.evaluate(() => {
		const el = document.querySelector<HTMLElement>('.auth-sheet');
		if (el) el.dataset.marked = '1';
	});

	await page.click('a[href="/register"]');

	await expect(page).toHaveURL(/\/register$/);
	await expect(page).toHaveTitle('Register · The Daily Tea');
	await expect(page.getByText('New Reader')).toBeVisible();
	await expect(page.locator('select[name="timezone"]')).toBeVisible();
	expect(await page.evaluate(() => document.querySelector<HTMLElement>('.auth-sheet')?.dataset.marked)).toBe('1');
});

test('sign-in tab swaps the form back on /register', async ({ page }) => {
	await page.goto('/register');
	await expect(page.getByText('New Reader')).toBeVisible();

	await page.click('a[href="/login"]');

	await expect(page).toHaveURL(/\/login$/);
	await expect(page).toHaveTitle('Sign in · The Daily Tea');
	await expect(page.getByText('Log In')).toBeVisible();
	await expect(page.locator('select[name="timezone"]')).toHaveCount(0);
});

import { expect, test } from '@playwright/test';

const SETTINGS = '/papers/00000000-0000-4000-8000-000000000007/settings';

test.beforeEach(async ({ context }) => {
	const port = process.env.WORKSPACE_TEST_PORT ?? '4173';
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${port}` }]);
});

test('disclosure content opens with a deliberate motion and responds to interruption', async ({ page }) => {
	await page.goto(SETTINGS);
	const group = page.getByTestId('section-folio').first().locator('details.folio-group').first();
	const summary = group.locator(':scope > summary');
	await expect(group).not.toHaveAttribute('open');
	await summary.click();
	await expect(group).toHaveAttribute('open');
	if (await page.evaluate(() => CSS.supports('interpolate-size: allow-keywords') && CSS.supports('selector(details::details-content)'))) {
		const transition = await group.evaluate((el) => getComputedStyle(el, '::details-content').transitionProperty);
		expect(transition).toContain('opacity');
		expect(transition).toContain('translate');
	}
	await summary.click();
	await expect(group).not.toHaveAttribute('open');
	await summary.click();
	await expect(group).toHaveAttribute('open');
});

test('delivery cyclist moves only while the panel is open', async ({ page }) => {
	await page.goto(SETTINGS);
	await page.getByRole('button', { name: 'Delivery' }).click();
	const panel = page.getByRole('dialog', { name: 'Delivery' });
	const wheel = panel.locator('.delivery-wheel').first();
	await expect(wheel).toHaveCSS('animation-name', 'delivery-wheel');
	await expect(wheel).toHaveCSS('animation-play-state', 'running');
	await panel.getByRole('button', { name: 'All set' }).click();
	await expect(panel).not.toBeVisible();
	await expect(page.locator('.delivery-wheel').first()).toHaveCSS('animation-name', 'none');
});

test('delivery illustration stays still with reduced motion', async ({ page }) => {
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await page.goto(SETTINGS);
	await page.getByRole('button', { name: 'Delivery' }).click();
	await expect(page.getByRole('dialog', { name: 'Delivery' })).toHaveCSS('animation-name', 'none');
	await expect(page.locator('.delivery-wheel').first()).toHaveCSS('animation-name', 'none');
	await expect(page.locator('.delivery-wind').first()).toHaveCSS('animation-name', 'none');
});

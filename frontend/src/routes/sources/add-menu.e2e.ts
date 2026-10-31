import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page }) => {
	await page
		.context()
		.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
	await page.goto('/sources');
	await page.getByText('Add a source', { exact: true }).click();
});

test('the add menu opens on the platforms, and a platform opens its sources', async ({ page }) => {
	const menu = page.locator('.panel');
	await expect(menu.getByRole('button', { name: 'Substack' })).toBeVisible();
	await expect(menu.getByText('YouTube', { exact: true })).toBeVisible();
	await expect(menu.getByText('Spotify', { exact: true })).toBeVisible();
	// A platform with no plugin yet cannot be opened, and no source is listed yet.
	await expect(menu.locator('.platform.soon', { hasText: 'YouTube' })).toHaveAttribute(
		'aria-disabled',
		'true'
	);
	await expect(menu.locator('.card')).toHaveCount(0);
	// No count is shown on a platform: the real catalog is far bigger than a number here.
	await expect(menu.locator('.platforms')).not.toContainText(/\d+ sources?/);

	await menu.getByRole('button', { name: 'Substack' }).click();
	await expect(menu.locator('.card')).toHaveCount(2);
	await expect(menu.getByText('Platformer', { exact: true })).toBeVisible();

	await menu.getByRole('button', { name: 'All platforms' }).click();
	await expect(menu.locator('.card')).toHaveCount(0);
	await expect(menu.getByRole('button', { name: 'Substack' })).toBeVisible();
});

test('a link for a platform with no plugin says so and keeps what was typed', async ({ page }) => {
	const field = page.getByLabel('Paste a link');
	await field.fill('https://www.youtube.com/@someone');
	await field.press('Enter');
	await expect(
		page.getByRole('alert').filter({ hasText: 'No plugin found for youtube.com.' })
	).toBeVisible();
	await expect(field).toHaveValue('https://www.youtube.com/@someone');
});

test('the add field keeps its line the same height whether or not it has focus', async ({
	page
}) => {
	const field = page.getByLabel('Paste a link');
	const resting = (await field.boundingBox())!.height;
	await field.focus();
	expect((await field.boundingBox())!.height).toBe(resting);
});

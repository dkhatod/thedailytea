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

test('the local events platform opens the AllEvents card with a city field', async ({
	page
}) => {
	const menu = page.locator('.panel');
	await menu.getByRole('button', { name: 'Local events' }).click();
	const card = menu.locator('.card', { hasText: 'AllEvents' });
	await expect(card.getByText('What is on in a city', { exact: false })).toBeVisible();
	await expect(card.getByLabel('City')).toBeVisible();
	// Without a stored weather city the field starts empty and editable.
	await expect(card.getByLabel('City')).toHaveValue('');
});

test('the AllEvents city field stays empty even with a stored weather city', async ({ page }) => {
	// Deliberate: the weather city is not a default — allevents.in slugs
	// differ from state names, and a wrong guess fails the verify fetch.
	// The seed lands after the beforeEach navigation, so reload: the panel then
	// opens from a page that starts with the stored city.
	await page.evaluate(() =>
		window.localStorage.setItem(
			'dailytea.weather.location.v1',
			JSON.stringify({ version: 1, label: 'Blacksburg, Virginia, United States', latitude: 37.23, longitude: -80.42 })
		)
	);
	await page.reload();
	await page.getByText('Add a source', { exact: true }).click();
	const menu = page.locator('.panel');
	await menu.getByRole('button', { name: 'Local events' }).click();
	const card = menu.locator('.card', { hasText: 'AllEvents' });
	await card.getByLabel('City').waitFor();
	await expect(card.getByLabel('City')).toHaveValue('');
});

test('an allevents.in link without a city is refused before anything is fetched', async ({
	page
}) => {
	const field = page.getByLabel('Paste a link');
	await field.fill('https://allevents.in/');
	await field.press('Enter');
	await expect(
		page.getByRole('alert').filter({ hasText: 'That needs a city' })
	).toBeVisible();
});

test('the add field keeps its line the same height whether or not it has focus', async ({
	page
}) => {
	const field = page.getByLabel('Paste a link');
	const resting = (await field.boundingBox())!.height;
	await field.focus();
	expect((await field.boundingBox())!.height).toBe(resting);
});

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

test('the local events platform shows the AllEvents card with an add button', async ({
	page
}) => {
	const menu = page.locator('.panel');
	await menu.getByRole('button', { name: 'Local events' }).click();
	const card = menu.locator('.card', { hasText: 'AllEvents' });
	await expect(card.getByText('What is on in a city', { exact: false })).toBeVisible();
	// One card, one button: the setup happens in the card, not in the menu.
	const add = card.getByRole('link', { name: 'Add', exact: true });
	await expect(add).toBeVisible();
	await expect(add).toHaveAttribute('href', /\?setup=all_events$/);
	// No city field lives in the menu any more.
	await expect(card.getByLabel('City')).toHaveCount(0);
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

test('an allevents.in link opens the setup card with the city filled in', async ({
	page
}) => {
	const field = page.getByLabel('Paste a link');
	await field.fill('https://allevents.in/blacksburg');
	await field.press('Enter');
	// The setup card takes over the panel, with the city from the link.
	await page.waitForURL(/\?setup=all_events/);
	const city = page.getByLabel('City', { exact: true }).first();
	await expect(city).toBeVisible();
	await expect(city).toHaveValue('https://allevents.in/blacksburg');
	// The schema's own options ride along as their own fields.
	await expect(page.getByLabel('Events window', { exact: true })).toBeVisible();
	await expect(page.getByLabel('Item limit', { exact: true })).toBeVisible();
});

test('the add field keeps its line the same height whether or not it has focus', async ({
	page
}) => {
	const field = page.getByLabel('Paste a link');
	const resting = (await field.boundingBox())!.height;
	await field.focus();
	expect((await field.boundingBox())!.height).toBe(resting);
});

test('a tag typed with the link names the channel, and blank shows the default', async ({
	page
}) => {
	const tags = page.getByLabel('Tags');
	// The field says what leaving it blank will do, and it follows what was typed.
	await expect(tags).toHaveAttribute('placeholder', 'feed');
	await expect(page.locator('#sm-tags-hint')).toHaveText('Comma separated. Blank uses feed.');

	await page.getByLabel('Paste a link').fill('platformer');
	await expect(tags).toHaveAttribute('placeholder', 'substack');

	// A typed value is kept, so it goes with the add.
	await tags.fill('tech, design');
	await expect(tags).toHaveValue('tech, design');
});

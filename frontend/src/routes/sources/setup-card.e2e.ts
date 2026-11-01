import { expect, test, type Page } from '@playwright/test';

const path = (link?: string) =>
	`/sources?setup=all_events${link ? `&link=${encodeURIComponent(link)}` : ''}`;
const city = (page: Page) => page.getByLabel('City', { exact: true }).first();
const add = (page: Page) => page.getByRole('button', { name: 'Add source', exact: true });

async function open(page: Page, link?: string) {
	await page
		.context()
		.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
	await page.goto(path(link));
	// The card renders server-side; wait for it to be live before typing.
	await expect
		.poll(() => page.locator('dialog.popup').evaluate((node) => node.matches(':modal')))
		.toBe(true);
}

test('opens from the card with an empty link field and the schema options', async ({ page }) => {
	await open(page);
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	await expect(dialog).toBeVisible();
	await expect(dialog.getByText('Set up AllEvents', { exact: true })).toBeVisible();
	await expect(city(page)).toBeVisible();
	await expect(city(page)).toHaveValue('');
	// The schema's own properties render through the same row the settings card uses.
	await expect(page.getByLabel('Window', { exact: true })).toBeVisible();
	await expect(page.getByLabel('Max events', { exact: true })).toBeVisible();
	await expect(add(page)).toBeEnabled();
});

test('a pasted link prefills the link field and a bare city types one in', async ({ page }) => {
	await open(page, 'https://allevents.in/blacksburg/all?ref=cityhome_tab');
	await expect(city(page)).toHaveValue('https://allevents.in/blacksburg/all?ref=cityhome_tab');
	// The link is an editable draft, not a fixed value.
	await city(page).fill('blacksburg');
	await expect(city(page)).toHaveValue('blacksburg');
});

test('an unreadable link is refused and the drafts are kept', async ({ page }) => {
	await open(page);
	await city(page).fill('https://example.com/blacksburg');
	await Promise.all([
		page.waitForResponse(
			(response) =>
				response.request().method() === 'POST' && response.url().includes('/setupSource')
		),
		add(page).click()
	]);
	await expect(page.getByRole('alert')).toContainText('not an allevents.in city page');
	// The card stays open with what was typed, like the settings card keeps a draft.
	await expect(city(page)).toHaveValue('https://example.com/blacksburg');
	await expect(add(page)).toBeEnabled();
});

test('cancel leaves no source and the url', async ({ page }) => {
	await open(page);
	await city(page).fill('blacksburg');
	await page.getByRole('link', { name: 'Cancel', exact: true }).click();
	await expect(page).toHaveURL('/sources');
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

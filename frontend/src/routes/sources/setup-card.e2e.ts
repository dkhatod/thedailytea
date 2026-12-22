import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test, type Page } from '@playwright/test';

const PAPER_SOURCES = '/papers/00000000-0000-4000-8000-000000000001/sources';
const path = (link?: string) =>
	`/sources?setup=all_events${link ? `&link=${encodeURIComponent(link)}` : ''}`;
const city = (page: Page) => page.getByLabel('City', { exact: true }).first();
const add = (page: Page) => page.getByRole('button', { name: 'Add source', exact: true });

async function open(page: Page, link?: string) {
	await page
		.context()
		.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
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
	await expect(dialog.getByText('Set up AllEvents city', { exact: true })).toBeVisible();
	await expect(city(page)).toBeVisible();
	await expect(city(page)).toHaveValue('');
	// The schema's own properties render through the same row the settings card uses.
	await expect(page.getByLabel('Events window', { exact: true })).toBeVisible();
	await expect(page.getByLabel('Item limit', { exact: true })).toBeVisible();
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
	await expect(page).toHaveURL(PAPER_SOURCES);
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('a valid city creates the source, closes the card and returns to the list', async ({
	page
}) => {
	await open(page);
	await city(page).fill('https://allevents.in/blacksburg/all?ref=cityhome_tab');
	await page.getByLabel('Events window', { exact: true }).selectOption('today');
	await page.getByLabel('Item limit', { exact: true }).fill('12');
	await page.getByLabel('City time zone', { exact: true }).fill('America/New_York');
	await Promise.all([
		page.waitForResponse(
			(response) =>
				response.request().method() === 'POST' && response.url().includes('/setupSource')
		),
		add(page).click()
	]);
	// The action redirects: the card is gone and the list is back.
	await expect(page).toHaveURL(PAPER_SOURCES);
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('a create the worker cannot verify keeps the card and its drafts', async ({ page }) => {
	await open(page);
	// The fake API answers like the real one when the verify fetch fails: the
	// source is not kept and the reason is typed.
	await city(page).fill('unreadable');
	await page.getByLabel('Item limit', { exact: true }).fill('12');
	await Promise.all([
		page.waitForResponse(
			(response) =>
				response.request().method() === 'POST' && response.url().includes('/setupSource')
		),
		add(page).click()
	]);
	await expect(page.getByRole('alert')).toBeVisible();
	await expect(city(page)).toHaveValue('unreadable');
	await expect(page.getByLabel('Item limit', { exact: true })).toHaveValue('12');
	await expect(add(page)).toBeEnabled();
});

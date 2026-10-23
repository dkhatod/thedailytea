import { expect, test, type Page } from '@playwright/test';

const JS_SOURCE = '30000000-0000-4000-8000-000000000001';
const NATIVE_SOURCE = '30000000-0000-4000-8000-000000000002';
const path = (id: string) => `/sources/${id}/settings`;
const feedUrl = 'https://example.com/feed.xml';

async function openSettings(page: Page, id = JS_SOURCE) {
	await page.context().addCookies([
		{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }
	]);
	await page.goto(path(id));
}

const jsonEditor = (page: Page) => page.getByRole('textbox', { name: 'These settings as JSON' });
async function readConfig(page: Page) {
	return JSON.parse(await jsonEditor(page).inputValue());
}

// Ordered tests share only the fake API's source, never a browser context.
// Defaults are checked before any test writes; the no-JS source is independent.
test('opens a source settings dialog with a read-only URL band and schema defaults', async ({ page }) => {
	await openSettings(page);
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	await expect(dialog).toBeVisible();
	await expect(dialog.getByText('Settings test source', { exact: true })).toBeVisible();
	await expect(dialog.getByText(feedUrl, { exact: true })).toBeVisible();
	await expect(dialog.getByRole('textbox', { name: 'Feed URL' })).toHaveCount(0);
	await expect(dialog.getByRole('checkbox', { name: 'Full article text' })).toBeChecked();
	await expect(dialog.getByRole('checkbox', { name: 'Include images' })).not.toBeChecked();
	await expect(dialog.getByRole('spinbutton', { name: 'Max items' })).toHaveValue('20');
	await expect(dialog.getByRole('combobox', { name: 'Refresh' })).toHaveValue('auto');
	await page.getByRole('button', { name: 'Edit as JSON' }).click();
	expect(await readConfig(page)).toMatchObject({
		url: feedUrl, full_text: true, include_images: false, max_items: 20, refresh: 'auto'
	});
});

test('keeps properties and JSON in sync and blocks invalid JSON', async ({ page }) => {
	await openSettings(page);
	await page.getByRole('textbox', { name: 'Display label' }).fill('Morning feed');
	await page.getByRole('spinbutton', { name: 'Max items' }).fill('37');
	await page.getByRole('button', { name: 'Edit as JSON' }).click();
	const config = await readConfig(page);
	expect(config).toMatchObject({ display_label: 'Morning feed', max_items: 37 });
	await jsonEditor(page).fill('{');
	await expect(page.getByRole('button', { name: 'Save settings', exact: true })).toBeDisabled();
	await jsonEditor(page).fill(JSON.stringify({ ...config, display_label: 'Evening feed', max_items: 42, filters: { category: 'science' } }));
	await expect(page.getByRole('button', { name: 'Save settings', exact: true })).toBeEnabled();
	await page.getByRole('button', { name: 'Show as properties' }).click();
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Evening feed');
	await expect(page.getByRole('spinbutton', { name: 'Max items' })).toHaveValue('42');
});

test('native checkbox controls work by label and keyboard', async ({ page }) => {
	await openSettings(page);
	const checkbox = page.getByRole('checkbox', { name: 'Full article text' });
	await expect(checkbox).toHaveAttribute('type', 'checkbox');
	const before = await checkbox.isChecked();
	await page.getByText('Full article text', { exact: true }).click();
	await expect(checkbox).toBeChecked({ checked: !before });
	await checkbox.focus();
	await page.keyboard.press('Space');
	await expect(checkbox).toBeChecked({ checked: before });
});

test('saves typed values and keeps secret replacements out of JSON and reloads', async ({ page }) => {
	await openSettings(page);
	await page.getByRole('textbox', { name: 'Display label' }).fill('Saved label');
	await page.getByRole('spinbutton', { name: 'Max items' }).fill('73');
	await page.getByRole('combobox', { name: 'Refresh' }).selectOption('daily');
	// Synthetic test token only. Never inspect or print request bodies.
	await page.getByLabel('API key', { exact: true }).fill('synthetic-test-replacement');
	await page.getByRole('button', { name: 'Edit as JSON' }).click();
	expect(Object.hasOwn(await readConfig(page), 'api_key')).toBe(false);
	await expect(jsonEditor(page)).not.toHaveValue(/synthetic-test-replacement/);
	await Promise.all([
		page.waitForResponse((response) => response.request().method() === 'POST' && response.url().includes(path(JS_SOURCE))),
		page.getByRole('button', { name: 'Save settings', exact: true }).click()
	]);
	await expect(page.getByRole('button', { name: 'Save settings', exact: true })).toBeEnabled();
	await page.reload();
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Saved label');
	await expect(page.getByRole('spinbutton', { name: 'Max items' })).toHaveValue('73');
	await expect(page.getByLabel('API key', { exact: true })).toHaveValue('');
	await page.getByRole('button', { name: 'Edit as JSON' }).click();
	expect(await readConfig(page)).toMatchObject({ display_label: 'Saved label', max_items: 73, refresh: 'daily' });
	expect(Object.hasOwn(await readConfig(page), 'api_key')).toBe(false);
});

test('fits a narrow viewport without horizontal page or dialog overflow', async ({ page }) => {
	await page.setViewportSize({ width: 320, height: 640 });
	await openSettings(page);
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	await expect(dialog).toBeVisible();
	expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
	expect(await dialog.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true);
	await page.getByRole('button', { name: 'Edit as JSON' }).click();
	expect(await dialog.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true);
	await expect(page.getByRole('button', { name: 'Save settings', exact: true })).toBeVisible();
});

test.describe('native form fallback', () => {
	test.use({ javaScriptEnabled: false });
	test('saves settings without JavaScript', async ({ page }) => {
		await openSettings(page, NATIVE_SOURCE);
		await page.getByRole('textbox', { name: 'Display label' }).fill('Native form label');
		await page.getByRole('spinbutton', { name: 'Max items' }).fill('19');
		await page.getByRole('checkbox', { name: 'Include images' }).check();
		await page.getByRole('combobox', { name: 'Refresh' }).selectOption('hourly');
		await Promise.all([
			page.waitForNavigation(),
			page.getByRole('button', { name: 'Save settings', exact: true }).click()
		]);
		await page.reload();
		await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Native form label');
		await expect(page.getByRole('spinbutton', { name: 'Max items' })).toHaveValue('19');
		await expect(page.getByRole('checkbox', { name: 'Include images' })).toBeChecked();
		await expect(page.getByRole('combobox', { name: 'Refresh' })).toHaveValue('hourly');
	});
});

/**
 * The source settings card (TASK-DK0061): a compact paper-esque popup card
 * with editable "rest" fields, a read-only identity band, and a JSON view
 * that stays in sync with the form.
 *
 * Engine: Chromium only. The layout assertions (no overflow at 320px) were
 * also checked in the HTML study; verify Firefox by hand before shipping a
 * motion claim — this file asserts no motion.
 */
import { expect, test } from '@playwright/test';

const SOURCE = '/sources/30000000-0000-4000-8000-000000000001/settings';

async function openCard(page: import('@playwright/test').Page, baseURL: string | undefined) {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto(SOURCE, { waitUntil: 'networkidle' });
	await expect(page.locator('dialog.source-pop, dialog[aria-label="Source settings"]')).toBeVisible();
}

test('opens as a popup card with a read-only identity band', async ({ page, baseURL }) => {
	await openCard(page, baseURL);

	// The popup shell is separate from the reusable card form.
	await expect(page.locator('dialog[aria-label="Source settings"] .source-settings-card')).toBeVisible();
	// The identity band shows the feed URL; nothing editable named cfg.url exists.
	await expect(page.locator('.identity-band')).toContainText('Feed URL');
	await expect(page.locator('.identity-band')).toContainText('https://example.com/feed.xml');
	await expect(page.locator('input[name="cfg.url"]')).toHaveCount(0);
	// The read-only dot says where the source stands, with words, not colour alone.
	await expect(page.locator('.health[aria-label="Healthy"]')).toBeVisible();
});

test('editing a rest field updates the JSON view with defaults included', async ({ page, baseURL }) => {
	await openCard(page, baseURL);

	const maxItems = page.locator('input[name="cfg.max_items"]');
	await maxItems.click();
	await maxItems.fill('42');

	const json = page.locator('textarea[name="config_json"]');
	await expect(json).toContainText('"max_items": 42');
	await expect(json).toContainText('"full_text": true');
	await expect(json).toContainText('"include_images": false');
	await expect(json).toContainText('"refresh": "auto"');
	// The stored secret never appears in the JSON.
	await expect(json).not.toContainText('api_key');

	await maxItems.fill('501');
	await expect(page.locator('button[type="submit"]')).toBeDisabled();
	await maxItems.fill('42');
	await expect(page.locator('button[type="submit"]')).toBeEnabled();
});

test('editing the JSON view updates the form', async ({ page, baseURL }) => {
	await openCard(page, baseURL);

	const json = page.locator('textarea[name="config_json"]');
	await json.fill(
		'{\n  "url": "https://example.com/feed.xml",\n  "include_images": true,\n  "max_items": 42,\n  "refresh": "hourly"\n}'
	);
	await expect(page.locator('input[name="cfg.max_items"]')).toHaveValue('42');
	await expect(page.locator('select[name="cfg.refresh"]')).toHaveValue('hourly');
	await expect(page.locator('input[name="cfg.include_images"]')).toBeChecked();
});

test('saves through the form and shows the confirmation', async ({ page, baseURL }) => {
	await openCard(page, baseURL);

	await page.locator('input[name="cfg.max_items"]').fill('33');
	await page.locator('button[type="submit"]').click();

	await expect(page.getByRole('status')).toContainText('Saved. Takes effect on the next generate.');
	await expect(page.locator('input[name="cfg.max_items"]')).toHaveValue('33');
});

test('does not overflow at phone width', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 320, height: 640 });
	await openCard(page, baseURL);
	await expect(page.locator('dialog[aria-label="Source settings"]')).not.toHaveCSS('overflow-x', 'visible');
	const card = page.locator('.source-settings-card');
	await expect(card).toBeInViewport();
	const width = await card.evaluate((el) => el.getBoundingClientRect().width);
	expect(width).toBeLessThanOrEqual(320);
});

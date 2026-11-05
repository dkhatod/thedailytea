import { expect, test } from '@playwright/test';
import { EDITION, FAKE_API, libraryPanel, librarySpine, openLibrary, openReader, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

for (const width of [390, 1024, 1440]) {
	test(`paper settings and reading scale are reachable at ${width}px`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await openReader(page, baseURL);
		const settings = page.getByRole('button', { name: 'Reader settings', exact: true });
		const box = await settings.boundingBox();
		expect(box).not.toBeNull();
		expect(box!.x).toBeGreaterThanOrEqual(0);
		expect(box!.x + box!.width).toBeLessThanOrEqual(width);
		await settings.click();
		const preferences = page.getByRole('dialog', { name: 'Reading preferences' });
		await preferences.getByRole('button', { name: 'Newsprint', exact: true }).click();
		await expect(preferences.getByRole('button', { name: 'Newsprint', exact: true })).toHaveAttribute('aria-pressed', 'true');
		await preferences.getByRole('button', { name: 'Bright', exact: true }).click();
		await preferences.getByRole('button', { name: 'Close settings', exact: true }).click();
		const scale = page.getByLabel('Current reading scale');
		await expect(scale).toBeVisible();
		await expect(scale).toHaveText('Fit');
		await page.getByRole('button', { name: 'Zoom in', exact: true }).click();
		await expect(scale).toHaveText(/^\d+%$/);
		await page.getByRole('button', { name: 'Zoom out', exact: true }).click();
		await expect(scale).toHaveText('Fit');
		expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
		await page.locator('.reader-bar').screenshot({ path: `test-results/reader-fit-${width}.png`, animations: 'disabled' });
	});

	test(`notebook settings and panes remain usable at ${width}px`, async ({ page, baseURL, request }) => {
		await page.setViewportSize({ width, height: 900 });
		await request.post(`${FAKE_API}/v1/notes`, {
			headers: { cookie: `tdt_session=${session()}` },
			data: { title: 'A desk that fits', body: '**Keep writing.**' }
		});
		await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
		await page.goto(EDITION, { waitUntil: 'networkidle' });
		await page.getByRole('link', { name: 'Notebook' }).click();
		await expect(page.getByRole('link', { name: '← Return to paper' })).toBeVisible();

		const margin = page.getByRole('button', { name: 'Reference margin', exact: true });
		await expect(libraryPanel(page)).toHaveCount(width >= 1280 ? 1 : 0);
		await expect(librarySpine(page)).toHaveCount(width >= 1280 ? 0 : 1);
		await expect(margin).toHaveAttribute('aria-pressed', String(width > 900));
		if (width < 1280) {
			await openLibrary(page);
			const search = page.getByPlaceholder('Search notes…');
			await search.focus();
			await page.keyboard.press('Control+Shift+p');
			await expect(page.getByRole('dialog', { name: 'Command palette' })).toBeVisible();
			await page.keyboard.press('Escape');
			await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
			await expect(libraryPanel(page)).toBeVisible();
			await expect(search).toBeFocused();
		}
		await page.getByRole('button', { name: 'Open A desk that fits' }).click();
		if (width < 1280) {
			// Opening a note from the overlay library closes it, and the writing takes focus.
			await expect(libraryPanel(page)).toHaveCount(0);
			await expect(page.getByLabel('Note title')).toBeFocused();
		}
		await expect(page.getByLabel('Note title')).toBeVisible();
		if (width > 900) await margin.click();
		await margin.click();
		await expect(page.getByRole('region', { name: 'Reference margin' })).toBeVisible();
		await page.getByRole('button', { name: 'Close reference margin' }).click();
		await expect(margin).toBeFocused();
		await expect(page.getByRole('region', { name: 'Reference margin' })).toHaveCount(0);

		const settings = page.getByLabel('Settings', { exact: true });
		await settings.click();
		const menu = page.locator('.view-menu');
		await menu.getByRole('button', { name: 'Slate', exact: true }).click();
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
		await menu.getByRole('button', { name: 'Compact', exact: true }).click();
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-density', 'compact');
		await expect(menu).toHaveAttribute('open', '');
		await page.keyboard.press('Escape');
		await expect(menu).not.toHaveAttribute('open', '');
		await expect(settings).toBeFocused();
		await settings.click();
		await page.locator('.writing-footer').click();
		await expect(menu).not.toHaveAttribute('open', '');

		await page.getByRole('button', { name: 'Markdown source', exact: true }).click();
		await expect(page.getByRole('button', { name: 'Markdown source', exact: true })).toHaveAttribute('aria-pressed', 'true');
		await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
		await page.reload({ waitUntil: 'networkidle' });
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-density', 'compact');
		await expect(page.getByRole('button', { name: 'Markdown source', exact: true })).toHaveAttribute('aria-pressed', 'true');
		expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
		await settings.click();
		await page.screenshot({ path: `test-results/notebook-settings-${width}.png`, animations: 'disabled' });
	});
}

import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
import { expect, test } from '@playwright/test';

/**
 * "Generate my paper" uses the same preparing scene as setup: the pour follows
 * the worker's source runs, then the sheet lands and opens the edition it built.
 *
 * The fake API answers the compose POST with a fresh job id (500+), and its tick
 * fixture answers `running` twice, then `succeeded`.
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';
const READER = new RegExp(`/papers/${PROFILE}/editions/\\d+`);

test.describe('generate now pours', () => {
	test.beforeEach(async ({ context, request }) => {
		await context.addCookies([{ name: 'tdt_session', value: 'x', url: PREVIEW_URL }]);
		await request.post(`${FAKE_API}/__reset`);
	});

	test('pours over the paper controls, then opens the new edition', async ({ page }) => {
		await page.goto('/sources');
		await expect(page.getByRole('button', { name: 'Generate my paper' })).toBeVisible();
		// The old progress line lived on this page; the scene replaces it.
		await expect(page.locator('.preparing-scene')).toHaveCount(0);

		await page.getByRole('button', { name: 'Generate my paper' }).click();

		// The pour is on the first paint of the build URL, server-rendered.
		await expect(page.locator('.preparing-scene')).toBeVisible({ timeout: 15_000 });
		await expect(page.locator('.done-line')).toHaveText('Steeping your first paper');
		await expect(page.getByRole('progressbar')).toHaveCount(0);

		await expect(page.locator('.done-line')).toHaveText('Your paper is ready.', { timeout: 30_000 });
		await page.waitForURL(READER, { timeout: 30_000 });
		await expect(page.locator('.preparing-scene')).toHaveCount(0, { timeout: 10_000 });
	});

	test('the build URL does not replay the sheet when the reader goes back', async ({ page }) => {
		await page.goto('/sources');
		await page.getByRole('button', { name: 'Generate my paper' }).click();
		await page.waitForURL(READER, { timeout: 30_000 });

		// The pour replaced the build URL instead of pushing it, so back does not
		// land on a ready sheet that would immediately navigate forward again.
		await page.goBack();
		await expect(page.locator('.preparing-scene')).toHaveCount(0, { timeout: 10_000 });
		await expect(page).toHaveURL(/\/sources$/);
	});
});

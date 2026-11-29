import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
import { expect, test } from '@playwright/test';
/**
 * The door into the paper settings workspace (ADR-0043; TASK-DK0126).
 *
 * The newsstand's Settings link opens a full page: the workspace. What is worth
 * proving here is the door and the first thing behind it: the link reaches the
 * right paper, the workspace starts on sections with the other areas reachable,
 * and the reader's way back is always shown.
 */
// The shelf opens the reader's own paper, which the double names PROFILE.
const PROFILE = '00000000-0000-4000-8000-000000000001';
const reset = (request: import('@playwright/test').APIRequestContext) =>
	request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
test.beforeEach(async ({ context, request }) => {
	await reset(request);
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});
test.afterEach(async ({ request }) => {
	// Leave the paper as it was found: other files read it.
	await reset(request);
});
test('the cover footer has separate reading and settings controls', async ({ page }) => {
	await page.goto('/home');
	const cover = page.locator('.cover');
	await expect(cover.locator('.c-foot').getByRole('link', { name: 'Settings' })).toHaveAttribute(
		'href',
		`/papers/${PROFILE}/settings`
	);
	await expect(cover.getByRole('link', { name: /read/i })).toBeVisible();
	await expect(cover.locator('.c-foot span')).toHaveText(/\b\w{3} \d{1,2}, \d{4}$/);
});
test.describe('edition date in the reader’s timezone', () => {
	test.use({ timezoneId: 'Pacific/Kiritimati' });
	test('shows the local date of the latest edition', async ({ page }) => {
		await page.goto('/home');
		await expect(page.locator('.cover .c-foot span')).toHaveText('Oct 14, 2026');
	});
});
test('settings open on sections with delivery and page controls available', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByTestId('outline')).toBeVisible();
	await page.getByRole('button', { name: 'Delivery' }).click();
	await expect(page.getByLabel('Days this paper prints')).toBeVisible();
	await expect(page.getByTestId('page-open')).toBeVisible();
});
test('settings remain available in list view', async ({ page }) => {
	await page.goto('/home');
	await page.getByRole('button', { name: 'List', exact: true }).click();
	await page.getByRole('link', { name: 'Settings', exact: true }).click();
	await expect(page).toHaveURL(`/papers/${PROFILE}/settings`);
	await expect(page.getByRole('link', { name: /home/i })).toBeVisible();
});
test('the workspace hides the masthead and protects a draft on return', async ({ page }) => {
	await page.goto('/home');
	await page.locator('.cover').getByRole('link', { name: 'Settings' }).click();
	await expect(page.locator('.mastbar')).toHaveCount(0);
	await page.getByTestId('outline-open').first().click();
	await page.getByTestId('section-folio').first().getByText('Length and look-back', { exact: true }).click();
	await page.getByLabel('Section 1 title').fill('Unsaved workspace draft');
	page.once('dialog', (confirmation) => confirmation.dismiss());
	await page.getByRole('link', { name: /home/i }).click();
	await expect(page).toHaveURL(`/papers/${PROFILE}/settings?section=front`);
	await expect(page.getByLabel('Section 1 title')).toHaveValue('Unsaved workspace draft');
});
test('the workspace puts the outline beside the paper, and names both areas', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const preview = await page.getByTestId('drawn-preview').boundingBox();
	const outline = await page.getByTestId('outline').boundingBox();
	expect(outline!.x).toBeLessThan(preview!.x);
	// The drawing and the outline are both there; the page says what it is.
	await expect(page.getByRole('heading', { name: 'Paper settings' })).toBeVisible();
	await expect(page.getByTestId('drawn-preview')).toBeVisible();
	await expect(page.getByTestId('outline')).toBeVisible();
});

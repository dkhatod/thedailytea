import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
import { expect, test } from '@playwright/test';
import { visibleEdition } from '../../../tests/support/visible-edition';

/**
 * Paper settings: the schedule (TASK-U0003). The API is `tests/fake-api.mjs`;
 * it stores what is saved and answers a fixed next slot, so these tests check
 * the page, not the slot arithmetic (the backend tests own that).
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';
const SETTINGS_PROFILE = '00000000-0000-4000-8000-000000000002';

test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('shows the schedule without redundant summaries @smoke', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/settings`);
		await expect(page.getByTestId('next-edition')).toHaveCount(0);
		await expect(page.getByText('Weekdays · 07:00 · America/New_York')).toHaveCount(0);
		for (const day of ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']) {
			await expect(page.getByRole('checkbox', { name: day })).toBeChecked();
		}
		await expect(page.getByRole('checkbox', { name: 'Sat' })).not.toBeChecked();
	});

	test('saves new days and a new time', async ({ page, request }) => {
		const reset = await request.post(`${FAKE_API}/__layout-reset?profile=${SETTINGS_PROFILE}`, {
			headers: { cookie: 'tdt_session=e2e' }
		});
		expect(reset.ok()).toBe(true);
		await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
		for (const day of ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']) {
			await page.locator('label.day-pick', { hasText: day }).click();
		}
		await page.locator('label.day-pick', { hasText: 'Sat' }).click();
		await page.getByLabel('Press runs at').fill('09:30');
		await page.getByRole('button', { name: 'Save' }).click();

		await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');
		await expect(page.getByLabel('Press runs at')).toHaveValue('09:30');
		await expect(page.getByRole('checkbox', { name: 'Sat' })).toBeChecked();
	});

	test('asks for at least one day', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/settings`);
		for (const day of ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']) {
			await page.locator('label.day-pick', { hasText: day }).click();
		}
		await page.getByRole('button', { name: 'Save' }).click();
		await expect(page.getByRole('alert')).toHaveText('Pick at least one day.');
	});

	test("another paper's settings are not found", async ({ page }) => {
		const response = await page.goto('/papers/00000000-0000-4000-8000-00000000ffff/settings');
		expect(response?.status()).toBe(404);
	});
});

test('the edition page says when the next edition comes', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/editions/2`);
	const edition = await visibleEdition(page);
	await expect(edition.getByTestId('next-edition')).toContainText(
		'Your next edition: Tuesday, October 13 at 7:00 AM.'
	);
	await page.getByRole('link', { name: 'Change schedule' }).click();
	await expect(page).toHaveURL(`/papers/${PROFILE}/settings`);
});

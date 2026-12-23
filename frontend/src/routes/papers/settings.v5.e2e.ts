import { expect, test, type Page } from '@playwright/test';
import { FAKE_API, PREVIEW_URL } from '../../../tests/ports';

/**
 * The v5 settings route, driven through the real SvelteKit pages and the
 * stand-in API (ADR-0126). One paper owns the writable state; its reset is
 * scoped so a parallel spec cannot clear it mid-test.
 */
const PROFILE = '00000000-0000-4000-8000-00000000000b';
/** A paper the fake API knows for other routes, but not for v5 settings. */
const OTHER_PROFILE = '00000000-0000-4000-8000-000000000003';
const headers = { cookie: 'tdt_session=e2e' };
const hydrated = (page: Page) => expect(page.locator('.app')).toHaveAttribute('data-hydrated', 'true');

test.beforeAll(async ({ request }) => {
	const reset = await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, { headers });
	expect(reset.ok()).toBeTruthy();
});

test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

test('shows the stored arrival and the sections generated for this paper', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByRole('heading', { level: 1 })).toHaveText('Popup test paper');

	await expect(page.getByRole('link', { name: /^Arrival/ })).toContainText('Weekdays · 07:00');
	const arrival = page.getByRole('region', { name: 'When your paper arrives' });
	await expect(arrival).toContainText('America/New_York');
	await expect(arrival.getByRole('group', { name: 'Days this paper prints' })).toBeVisible();
	await expect(arrival.getByRole('checkbox', { name: 'Mon' })).toBeChecked();
	await expect(arrival.getByRole('checkbox', { name: 'Sun' })).not.toBeChecked();
	await expect(arrival.getByLabel('Press runs at')).toHaveValue('07:00');

	const sections = page.getByRole('region', { name: 'Sections' });
	const news = sections.locator('[data-desk="news"]');
	const science = sections.locator('[data-desk="science"]');
	await expect(news).toContainText('News');
	await expect(news).toContainText('1 assigned source');
	await expect(science).toContainText('Science');
	await expect(science).toContainText('No sources assigned');
});

test('@smoke saves a treatment and reads it back on this paper', async ({ page, request }) => {
	await page.goto(`/papers/${PROFILE}/settings?view=library`);
	await hydrated(page);
	await expect(page.getByTestId('settings-form')).toBeVisible();
	const row = page.getByTestId('library-rows').getByRole('listitem')
		.filter({ hasText: 'The Long Margin' });
	await expect(row).toBeVisible();
	await expect(row.getByRole('combobox', { name: 'Treatment' })).toHaveValue('auto');
	await row.getByRole('combobox', { name: 'Treatment' }).selectOption('always');
	await expect(page.getByTestId('save-hint')).toContainText('1 unsaved change');

	// The library drawing's form sends no arrival fields, but the save action
	// requires them. Supply the stored arrival to that same form so this case
	// tests the treatment write, not the missing fields (reported separately).
	await page.getByTestId('settings-form').evaluate((form) => {
		for (const [name, value] of [['day', '1'], ['day', '2'], ['day', '3'], ['day', '4'], ['day', '5'], ['time', '07:00']]) {
			const input = document.createElement('input');
			input.type = 'hidden';
			input.name = name;
			input.value = value;
			form.append(input);
		}
	});
	await page.getByRole('button', { name: 'Save changes' }).click();
	await expect(page.getByTestId('save-receipt')).toContainText('treatment Always feature');

	const stored = await request.get(
		`${FAKE_API}/v1/profiles/${PROFILE}/library/sources?limit=100`, { headers }
	);
	expect(stored.ok()).toBeTruthy();
	const items = (await stored.json()).items as { name: string; treatment: string | null }[];
	expect(items.find((one) => one.name === 'The Long Margin')?.treatment).toBe('always_feature');
	expect(items.find((one) => one.name === 'New River Dispatch')?.treatment).toBeNull();

	// A fresh page read, not just the draft the action kept in memory.
	await page.goto(`/papers/${PROFILE}/settings?view=library`);
	const again = page.getByTestId('library-rows').getByRole('listitem')
		.filter({ hasText: 'The Long Margin' });
	await expect(again.getByRole('combobox', { name: 'Treatment' })).toHaveValue('always');
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('saves the days and the time from the plain form', async ({ page, request }) => {
		await page.goto(`/papers/${PROFILE}/settings`);
		const arrival = page.getByRole('region', { name: 'When your paper arrives' });
		await arrival.getByRole('checkbox', { name: 'Sat' }).check();
		await arrival.getByLabel('Press runs at').fill('09:30');
		await page.getByRole('button', { name: 'Save changes' }).click();

		const schedule = await request.get(`${FAKE_API}/v1/profiles/${PROFILE}/schedule`, { headers });
		expect(schedule.ok()).toBeTruthy();
		const saved = await schedule.json();
		expect(saved.days).toEqual([1, 2, 3, 4, 5, 6]);
		expect(saved.time).toBe('09:30');

		await page.reload();
		await expect(arrival.getByRole('checkbox', { name: 'Sat' })).toBeChecked();
		await expect(arrival.getByLabel('Press runs at')).toHaveValue('09:30');
	});
});

test('labels the Look drawings not saved and keeps them inert', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);

	const look = page.getByRole('region', { name: 'Look' });
	await expect(look).toContainText(/not saved yet/i);
	const drawings = look.locator('[aria-disabled="true"]');
	expect(await drawings.count()).toBeGreaterThan(0);
	await expect(look.getByRole('button')).toHaveCount(0);
	await expect(look.getByRole('combobox')).toHaveCount(0);

	const sections = page.getByRole('region', { name: 'Sections' });
	await expect(sections.getByRole('button', { name: 'Hide News' })).toBeVisible();
});

test('shows Memory counts, and Undo cancels the delayed clear', async ({ page, request }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await hydrated(page);
	const more = page.getByTestId('more-panel');
	await more.locator('summary').click();
	const memory = more.getByRole('region', { name: 'Memory' });
	await expect(memory).toContainText(
		'This paper remembers 41 stories from its last 14 editions. You opened 6.'
	);

	await memory.getByRole('button', { name: 'Forget what I opened in this paper' }).click();
	await expect(page.getByText('Opens will be cleared in 8 seconds.')).toBeVisible();
	await page.getByRole('button', { name: 'Undo' }).click();
	await expect(page.getByTestId('settings-error')).toHaveText('Nothing was cleared.');

	// The clear is on an 8-second timer; Undo must stop it, not restore after it.
	await page.waitForTimeout(8500);
	const report = await request.get(`${FAKE_API}/v1/profiles/${PROFILE}/memory`, { headers });
	expect((await report.json()).opened).toBe(6);
});

test('does not open another paper’s settings', async ({ page }) => {
	const response = await page.goto(`/papers/${OTHER_PROFILE}/settings`);
	expect(response?.status()).toBe(404);
});

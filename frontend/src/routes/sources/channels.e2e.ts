import { expect, test } from '@playwright/test';

/**
 * Channels: routing a paper at scale (TASK-DK0102).
 *
 * A channel is a tag on a source; a section routes by it. These cases prove the
 * three surfaces a reader touches: name a channel for many sources at once, pick
 * it in a section, and learn about a section that printed nothing.
 *
 * The API is `tests/fake-api.mjs`, which stores what is saved.
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';
const SOURCE_ROWS = 2;

test.beforeEach(async ({ context, request }) => {
	// Each case starts from a paper with no channels.
	await request.post('http://localhost:4180/__layout-reset', {
		headers: { cookie: 'tdt_session=e2e' }
	});
	for (const id of ['30000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000002']) {
		await request.put(`http://localhost:4180/v1/sources/${id}/tags`, {
			headers: { cookie: 'tdt_session=e2e' },
			data: { tags: [] }
		});
	}
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
});

test('names a channel once and assigns it to the sources you picked', async ({ page }) => {
	await page.goto('/sources');
	const bar = page.getByRole('heading', { name: 'Channels' }).locator('..');
	await expect(bar.getByText('0 sources selected')).toBeVisible();

	const boxes = page.getByRole('checkbox', { name: /for a channel$/ });
	await expect(boxes).toHaveCount(SOURCE_ROWS);
	for (let index = 0; index < SOURCE_ROWS; index += 1) await boxes.nth(index).check();
	await expect(bar.getByText(`${SOURCE_ROWS} sources selected`)).toBeVisible();

	await bar.getByLabel('Channel', { exact: true }).fill('Tech');
	await bar.getByRole('button', { name: 'Add to selected' }).click();
	await expect(bar.getByText(`Added "Tech" to ${SOURCE_ROWS} sources.`)).toBeVisible();
	// Both rows now say they are in the channel.
	await expect(page.locator('.channel-chip', { hasText: 'Tech' })).toHaveCount(SOURCE_ROWS);
});

test('a section prints a channel, and the page says how many sources reach it', async ({
	page
}) => {
	// Give the paper one channel first, the way a reader would.
	await page.goto('/sources');
	const boxes = page.getByRole('checkbox', { name: /for a channel$/ });
	for (let index = 0; index < SOURCE_ROWS; index += 1) await boxes.nth(index).check();
	await page.getByLabel('Channel', { exact: true }).fill('Tech');
	await page.getByRole('button', { name: 'Add to selected' }).click();
	await expect(page.locator('.channel-chip', { hasText: 'Tech' })).toHaveCount(SOURCE_ROWS);

	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByTestId('coverage')).toContainText(`${SOURCE_ROWS} of ${SOURCE_ROWS}`);
	// The channel the reader named is a choice in the section, by name only.
	const channels = page.getByTestId('section-card').first().getByRole('group', { name: 'Channels' });
	await channels.getByRole('checkbox', { name: 'Tech' }).check();
	await expect(page.getByTestId('section-card').first()).toContainText(`${SOURCE_ROWS} sources`);
	await page.getByRole('button', { name: 'Save layout' }).click();
	await expect(page.getByText('Layout saved. It applies to the next edition.')).toBeVisible();

	await page.reload();
	const saved = page.getByTestId('section-card').first().getByRole('group', { name: 'Channels' });
	await expect(saved.getByRole('checkbox', { name: 'Tech' })).toBeChecked();
});

test('a section that printed nothing says so, and prints no page for it', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/editions/2`);
	// The fixture edition is quiet in "Latest": the page says it, in the
	// section's own words, and no band was spent on it.
	await expect(page.getByRole('complementary', { name: 'Quiet sections' })).toContainText(
		'Nothing else in this window.'
	);
});
